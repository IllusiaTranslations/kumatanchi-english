#!/usr/bin/env python3
"""Nintendo DS ROMs (.nds): extract to a folder, build back bit-perfect, files may grow.

  python nds_rom.py info    "game.nds"
  python nds_rom.py extract "game.nds" dump_folder         (folder must be new or empty)
  python nds_rom.py verify  dump_folder                    (builds in memory, compares SHA-1)
  python nds_rom.py build   dump_folder out.nds [--edits folder] [--force]

Dump folder:
  files/     the ROM's file system
  system/    header.bin, arm9.bin, arm9_footer.bin, arm7.bin, fnt.bin (file names), banner.bin,
             overlay tables and overlays (overlay9_0000.bin = file id 0), odd gaps, trailer
  rom.json   order of everything in the ROM, and SHA-1s of the original

build lays everything out again in the original order (512-byte steps, filled with the original's fill
byte; "offset" in rom.json is only the original place), so files may have any length; it regenerates the file table (FAT), offsets and sizes in the
header, and the header and banner checksums. An untouched dump gives the original image.
--edits: a folder laid out like the dump (files/data/x.bin, system/arm9.bin) whose files replace those
of the dump, so the dump itself can stay pristine.

Refused, because not written yet: DSi ROMs, adding or renaming files, overlays that change length, an image bigger
than the original chip. The secure area checksum (first 16 KB of arm9.bin) covers the *encrypted* data; it is kept
as it is, and build warns when that part was edited. ARM9 code and files are dumped as stored: still compressed if
the game compresses them ("info" shows it for the ARM9).
"""
import argparse, hashlib, json, os, re, struct, sys

ALIGN = 0x200
HEADER = 0x4000
FOOTER = b"\x21\x06\xC0\xDE"
BANNER = {1: 0x840, 2: 0x940, 3: 0xA40}
# piece -> (header field with its offset, header field with its size)
FIELDS = {"arm9": (0x20, 0x2C), "arm7": (0x30, 0x3C), "fnt": (0x40, 0x44), "fat": (0x48, 0x4C),
          "ovt9": (0x50, 0x54), "ovt7": (0x58, 0x5C), "banner": (0x68, None)}


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def crc16(data):
    c = 0xFFFF
    for x in data:
        c ^= x
        for _ in range(8):
            c = c >> 1 ^ (0xA001 if c & 1 else 0)
    return c


def up(n):
    return (n + ALIGN - 1) // ALIGN * ALIGN


# ---- read ------------------------------------------------------------------------------------

def file_names(fnt):
    """{file id: path} from the file name table"""
    names, seen = {}, set()

    def walk(d, path):
        if d in seen:
            raise ValueError("file name table: directory loop")
        seen.add(d)
        sub, fid = struct.unpack_from("<IH", fnt, 8 * (d & 0xFFF))
        while fnt[sub]:
            t = fnt[sub]
            n = t & 0x7F
            name = fnt[sub + 1:sub + 1 + n].decode("cp932")
            sub += 1 + n
            if name in (".", "..") or re.search(r'[\x00-\x1f\\/:*?"<>|]|[. ]$', name):
                raise ValueError(f"file name not possible on this computer: {name!r}")
            if t & 0x80:
                walk(u16(fnt, sub), path + name + "/")
                sub += 2
            else:
                names[fid] = path + name
                fid += 1

    walk(0xF000, "")
    if len({n.lower() for n in names.values()}) != len(names):
        raise ValueError("file names that differ only in upper / lower case")
    return names


def pieces(d):
    """[(kind, path, start, end, file id)] in ROM order, without the header"""
    if d[0x12] & 2:
        raise ValueError("DSi ROM (extra hashes and areas): not supported")
    if u16(d, 0x15E) != crc16(d[:0x15E]):
        raise ValueError("header checksum is wrong: not an NDS ROM, or a damaged one")
    if u32(d, 0x84) != HEADER:
        raise ValueError(f"header size {u32(d, 0x84):#x}, expected {HEADER:#x}")
    out = []
    for kind, (at, size_at) in FIELDS.items():
        start = u32(d, at)
        if not start:
            continue
        if kind == "banner":
            ver = u16(d, start)
            if ver not in BANNER:
                raise ValueError(f"banner version {ver:#x}: not supported")
            size = BANNER[ver]
        else:
            size = u32(d, size_at)
        if size:
            out.append((kind, f"system/{kind}.bin", start, start + size, None))
            if kind == "arm9" and d[start + size:start + size + 4] == FOOTER:
                out.append(("arm9_footer", "system/arm9_footer.bin", start + size, start + size + 12, None))
    names = file_names(d[u32(d, 0x40):u32(d, 0x40) + u32(d, 0x44)])
    fat, count = u32(d, 0x48), u32(d, 0x4C) // 8
    if set(names) - set(range(count)):
        raise ValueError("file name table names files that the file table does not have")
    over = {}
    for cpu, at in ((9, 0x50), (7, 0x58)):
        for o in range(u32(d, at), u32(d, at) + u32(d, at + 4), 32):
            over[u32(d, o + 0x18)] = f"system/overlay{cpu}_{u32(d, o):04d}.bin"
    for i in range(count):
        s, e = struct.unpack_from("<II", d, fat + 8 * i)
        if i in names:
            kind, path = "file", "files/" + names[i]
        elif i in over:
            kind, path = "overlay", over[i]
        else:
            kind, path = "file", f"system/unnamed_{i:04d}.bin"
        out.append((kind, path, s, e, i))
    out.sort(key=lambda p: (p[2], p[3]))
    pos = HEADER
    for kind, path, s, e, _ in out:
        if s < pos or e < s or e > len(d):
            raise ValueError(f"{path}: {s:#x}-{e:#x} overlaps another piece or lies outside the ROM")
        pos = e
    return out


def extract(rom, out, log=print):
    with open(rom, "rb") as f:
        d = f.read()
    if len(d) < HEADER:
        raise ValueError(f"{rom}: too small for an NDS ROM")
    if os.path.isdir(out) and os.listdir(out):
        raise ValueError(f"{out}: not empty")
    parts = pieces(d)
    gaps = b"".join(d[e:s] for (_, _, _, e, _), (_, _, s, _, _) in zip(parts, parts[1:]))
    fill = max(set(gaps), key=gaps.count) if gaps else 0xFF

    def save(path, data):
        dst = os.path.join(out, *path.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(data)
        return {"path": path, "size": len(data), "sha1": sha1(data)}

    rows, pos = [dict(save("system/header.bin", d[:HEADER]), kind="header")], HEADER
    for kind, path, s, e, fid in parts:
        if s > pos and (s != up(pos) or d[pos:s].strip(bytes([fill]))):
            rows.append(dict(save(f"system/gap_{pos:08x}.bin", d[pos:s]), kind="gap"))
        row = {"path": path, "size": e - s, "kind": kind, "offset": s}
        if kind != "fat":                    # the file table is made new by build
            row.update(save(path, d[s:e]))
        if fid is not None:
            row["id"] = fid
        rows.append(row)
        pos = e
    tail = d[pos:].rstrip(bytes([fill]))     # e.g. the download play signature
    if tail:
        rows.append(dict(save("system/trailer.bin", tail), kind="trailer"))
    info = {"format": "nds_rom 1", "name": os.path.basename(rom), "size": len(d), "sha1": sha1(d), "fill": fill,
            "used_extra": u32(d, 0x80) - pos, "pieces": rows}
    with open(os.path.join(out, "rom.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    n = sum(r["path"].startswith("files/") for r in rows)
    log(f"{n} files, {len(rows) - n} system pieces, {len(d)} bytes")
    return verify(out, log)


# ---- build -----------------------------------------------------------------------------------

def make(dump, edits=None, log=print):
    """(info, image, [changed paths])"""
    with open(os.path.join(dump, "rom.json"), encoding="utf-8") as f:
        info = json.load(f)
    rows, fill = info["pieces"], bytes([info["fill"]])
    over = {}
    for dp, _, names in os.walk(edits) if edits else []:
        for n in names:
            full = os.path.join(dp, n)
            over[os.path.relpath(full, edits).replace(os.sep, "/")] = full
    unknown = set(over) - {r["path"] for r in rows if r["kind"] != "fat"}
    if unknown or edits and not over:
        raise ValueError(f"{edits}: " + (f"not in the ROM: {sorted(unknown)[:10]}" if unknown else "no files"))
    count = sum("id" in r for r in rows)
    img, at, table, changed, end = bytearray(), {}, [None] * count, [], 0
    for r in rows:
        kind = r["kind"]
        if kind == "fat":
            data = bytes(8 * count)
        else:
            with open(over.get(r["path"]) or os.path.join(dump, *r["path"].split("/")), "rb") as f:
                data = f.read()
            if sha1(data) != r["sha1"]:
                changed.append(r["path"])
                if len(data) != r["size"] and kind in ("header", "overlay", "banner", "arm9_footer", "ovt9", "ovt7"):
                    raise ValueError(f"{r['path']}: must stay {r['size']} bytes, is {len(data)}")
                if kind == "fnt":
                    raise ValueError("fnt.bin: renaming files is not supported")
        if kind not in ("header", "gap", "trailer", "arm9_footer") and len(img) != r["offset"]:
            img += fill * (up(len(img)) - len(img))
        if kind in FIELDS:
            at[kind] = (len(img), len(data))
        if "id" in r:
            table[r["id"]] = (len(img), len(img) + len(data))
        img += data
        if kind != "trailer":
            end = len(img)
    struct.pack_into(f"<{2 * count}I", img, at["fat"][0], *(v for t in table for v in t))
    for kind, (off, size) in at.items():
        off_at, size_at = FIELDS[kind]
        struct.pack_into("<I", img, off_at, off)
        if size_at:
            struct.pack_into("<I", img, size_at, size)
    if "banner" in at and "system/banner.bin" in changed:
        b = at["banner"][0]
        for v, o in ((1, 2), (2, 4), (3, 6)):
            if u16(img, b) >= v:
                struct.pack_into("<H", img, b + o, crc16(img[b + 0x20:b + BANNER[v]]))
    struct.pack_into("<I", img, 0x80, end + info["used_extra"])
    struct.pack_into("<H", img, 0x15E, crc16(img[:0x15E]))
    chip = max(0x20000 << img[0x14], info["size"])
    if len(img) > chip:
        raise ValueError(f"image is {len(img)} bytes, the original chip has {chip}")
    img += fill * (info["size"] - len(img))
    if "system/arm9.bin" in changed:
        with open(os.path.join(dump, "system", "arm9.bin"), "rb") as f:
            if f.read(HEADER) != img[at["arm9"][0]:at["arm9"][0] + HEADER]:
                log("WARNING: the first 16 KB of arm9.bin (secure area) differ from the dump; its checksum is not renewed")
    return info, bytes(img), changed


def report(info, img, changed, log):
    for p in changed:
        log(f"changed: {p}")
    digest = sha1(img)
    same = digest == info["sha1"]
    log(f"SHA-1 {digest}: " + ("IDENTICAL to the original" if same else "differs from the original"))
    if not same and not changed:
        raise ValueError("nothing was changed, yet the image differs: do not use this dump")
    return same


def verify(dump, log=print):
    return report(*make(dump, log=log), log)


def build(dump, out, edits=None, force=False, log=print):
    if os.path.exists(out) and not force:
        raise ValueError(f"{out} exists; use --force to overwrite")
    info, img, changed = make(dump, edits, log)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "wb") as f:
        f.write(img)
    log(f"{out}: {len(img)} bytes, {u32(img, 0x80)} used")
    return report(info, img, changed, log)


def info(rom, log=print):
    with open(rom, "rb") as f:
        d = f.read()
    log(f"{d[:12].rstrip(bytes(1)).decode('ascii', 'replace')}  code {d[12:16].decode('ascii', 'replace')}"
        f"  SHA-1 {sha1(d)}")
    parts = pieces(d)
    log(f"size {len(d):#x}, chip {0x20000 << d[0x14]:#x}, used {u32(d, 0x80):#x}")
    for cpu, o in ((9, 0x20), (7, 0x30)):
        log(f"ARM{cpu}: ROM {u32(d, o):#x}, loads at {u32(d, o + 8):#010x}, entry {u32(d, o + 4):#010x}, size {u32(d, o + 12):#x}")
    for kind, path, s, e, _ in parts:
        if kind == "arm9_footer":            # word 1 = offset of the module parameters in the ARM9
            end = u32(d, u32(d, 0x20) + u32(d, s + 4) + 0x14)
            log("ARM9 is " + (f"compressed, ends at {end:#010x}" if end else "not compressed"))
    log(f"{sum(p[0] == 'overlay' for p in parts)} overlays, {sum(p[1].startswith('files/') for p in parts)} files:")
    kinds = {}
    for _, path, s, e, _ in parts:
        if path.startswith("files/"):
            k = kinds.setdefault(os.path.splitext(path)[1], [0, 0, d[s:s + 4]])
            k[0] += 1
            k[1] += e - s
    for ext, (n, size, magic) in sorted(kinds.items(), key=lambda k: -k[1][1]):
        log(f"  {ext or '(none)':8} {n:5} files {size:10} bytes  starts with {magic!r}")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info").add_argument("rom")
    p = sub.add_parser("extract")
    p.add_argument("rom")
    p.add_argument("dump")
    sub.add_parser("verify").add_argument("dump")
    p = sub.add_parser("build")
    p.add_argument("dump")
    p.add_argument("out")
    p.add_argument("--edits", help="folder with replacement files, laid out like the dump")
    p.add_argument("--force", action="store_true", help="overwrite existing output")
    a = ap.parse_args()
    ok = True
    try:
        if a.cmd == "info":
            info(a.rom)
        elif a.cmd == "extract":
            ok = extract(a.rom, a.dump)
        elif a.cmd == "verify":
            ok = verify(a.dump)
        else:
            build(a.dump, a.out, a.edits, a.force)
    except (ValueError, OSError, struct.error, IndexError) as e:
        sys.exit(f"ERROR: {e}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
