#!/usr/bin/env python3
"""Texts inside the program (arm9.bin): menus, items, thoughts, comments, messages, credits.

  python tools/program.py check                rebuild without changes = identical; move every text and find it again
  python tools/program.py dump out.tsv         Key, Part, Speaker, Japanese, English, Uses, Note; refuses to overwrite
  python tools/program.py problems in.tsv      English lines that do not fit their box

All texts are zero-terminated Shift-JIS on 4-byte boundaries between 8C000 and B6E80, each with at least one plain 32-bit pointer; no code copies them
with a fixed length. build() leaves a text where it is if it fits; otherwise all texts are stored once each in the space of all of them (many are there several times).
Rows of the .tsv are different texts per part and speaker, in the order of the game's tables. "\\n" = new line. Signs and questions are centred by build,
so write them without leading spaces. "pieces" are glued together with a number by the program: a space at the end or start may be needed.
"""
import bisect, collections, csv, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import engine, font

BASE, LO, HI = engine.BASE, 0x8C000, 0xB6E80
KEEP = {0x941B4, 0x941E0, 0x942D0}                                  # digit tables, see engine.py
TEXT = re.compile("[\u3000-\u30ff\u4e00-\u9fff\uff01-\uff5e■…]")
# place of the pointer -> part, box of engine.BOXES (order of the parts = order of the .tsv)
PARTS = [
    ("thoughts", 0xA7DE0, 0xACCC0, "drama"), ("lessons", 0x8ABEC, 0x8C538, "drama"), ("shows", 0x878C4, 0x87CF0, "drama"),
    ("item names", 0x753C4, 0x7802C, "list"), ("item descriptions", 0x753C4, 0x7802C, "description"),
    ("furniture kinds", 0xB43E0, 0xB442C, "list"), ("photo captions", 0x94D20, 0x94E6C, "list"),
    ("shop", 0x8C610, 0x8C6C8, "shop"), ("tutorial topics", 0x8C5B8, 0x8C610, "list"), ("messages", 0x6455C, 0x64710, "status"),
    ("start menu", 0xB4634, 0xB4644, "list"), ("scene list", 0xAD08C, 0xAD0F0, "list"), ("scene list", 0xAE67C, 0xAEAAC, "list"),
    ("scene groups", 0xAD0F0, 0xAD114, "heading"), ("wallpapers", 0xAE628, 0xAE67C, "list"), ("credits", 0xB6B28, 0xB6C9C, "credits"),
]
CENTRED = {"sign": 195, "question": 195, "heading": 195, "field": 39, "sound": 52}      # box: pixels to centre in
COACHES = ["Rabi-tan", "Tora-oneesan", "Ushi-oneesan", "Neko-kun", "Saru-jii"]


def read(d):
    """({address: Japanese}, {address: [places of its pointers]})"""
    texts, refs = {}, collections.defaultdict(list)
    for i, (w,) in enumerate(struct.iter_unpack("<I", d[:len(d) // 4 * 4])):
        a = w - BASE
        if not LO <= a < HI or a % 4 or a in KEEP:
            continue
        if a not in texts:
            raw = d[a:d.index(b"\0", a)]
            try:
                t = raw.decode("cp932")
            except UnicodeDecodeError:
                continue
            if not TEXT.search(t) or any(ord(c) < 32 and c != "\n" or 0xFF61 <= ord(c) <= 0xFF9F or 0xE000 <= ord(c) < 0xFF01 for c in t):
                continue
            texts[a] = t
        refs[a].append(i * 4)
    return texts, refs


def place(ref, text):
    """(part, speaker, box, order)"""
    if text in ("円です", "円です！", "\n買取価格は", "買取価格は合計で\n", "お客さんが", "人来ました！", "収入は", "■■", "日間のできごと■■", "で"):
        return "pieces", "", "piece", (49, ref)
    small = {"上": "sound", "下": "sound", "男": "field", "女": "field", "所持数": "owned", "ステレオ": "sound", "モノラル": "sound"}
    if text in small and ref < 0x73000:
        return "small fields", "", small[text], (48, ref)
    for i, (part, lo, hi, box) in enumerate(PARTS):
        if not lo <= ref < hi:
            continue
        if part.startswith("item"):
            name = (ref - lo) % 0x28 == 0
            part, box = ("item names", "list") if name else ("item descriptions", "description")
            return part, "", box, (3 if name else 4, ref)
        who = {"thoughts": "Kuma-tan", "item descriptions": "Sumomo", "shop": "Sumomo"}.get(part, "")
        if part == "lessons":
            n = (ref - lo) // 4
            who = "Kuma-tan" if n % 9 in (1, 4) else COACHES[n // 324]
        if part == "shows":
            who, box = ("Kuma-tan", "drama") if ref < 0x87978 else ("visitors", "audience")
        return part, who, box, (i, ref)
    if text.strip("\u3000") == "■まだありません■":                    # stands in an empty scene list, not on a sign
        return "signs", "", "list", (50, ref)
    rows = text.split("\n")
    if "■" in text or len(rows) > 2:
        return "signs", "", "sign", (50, ref)
    if len(rows) == 2 or text != text.strip("\u3000"):
        return "questions", "", "question", (51, ref)
    return "other", "", "list", (52, ref)


def rows(d):
    """[(key, part, speaker, box, Japanese, [addresses])] in table order"""
    texts, refs = read(d)
    found = {}
    for order, a, (part, who, box) in sorted((place(r, texts[a])[3], a, place(r, texts[a])[:3]) for a in texts for r in refs[a][:1]):
        t = texts[a]
        if not t.strip():
            continue
        if box in CENTRED:
            t = "\n".join(r.strip("\u3000") for r in t.split("\n"))
        found.setdefault((part, who, box, t), []).append(a)
    return [(f"{a[0]:06X}", *k[:3], k[3], a) for k, a in found.items()]


def centre(text, widths, room, box=""):
    """leading spaces for every row: 13-pixel ones first (fewer bytes per pixel), then 4-pixel ones"""
    out = []
    for r in text.split("\n"):
        gap = max(0, room - sum(widths.get(c, engine.CELL) for c in r.replace("¥", "\\"))) // 2
        gap += {"sound": 2}.get(box, 0)                  # middle of the green frame, measured on screen
        thin = "`" * (gap % engine.CELL % 4) if box in ("field", "sound") else ""       # exact to the pixel
        out.append("\u3000" * (gap // engine.CELL) + " " * (gap % engine.CELL // 4) + thin + r if r else r)
    return "\n".join(out)


def build(d, new, spread=False):
    """program with {address: bytes} put in. spread=True moves every text (test)"""
    texts, refs = read(d)
    raw = {a: t.encode("cp932") for a, t in texts.items()}
    if set(new) - set(raw):
        raise ValueError("unknown addresses: " + ", ".join(f"{a:06X}" for a in sorted(set(new) - set(raw))[:5]))
    room = {a: (len(b) + 4) // 4 * 4 for a, b in raw.items()}
    data = {**raw, **new}
    if any(b"\0" in b for b in data.values()):
        raise ValueError("zero byte inside a text")
    out = bytearray(d)
    need = lambda b: (len(b) + 4) // 4 * 4
    if not spread and all(need(data[a]) <= room[a] for a in data):
        for a in new:
            out[a:a + room[a]] = data[a].ljust(room[a], b"\0")
        return bytes(out), 0
    free = []                                               # joined spaces of all texts
    for a in sorted(room):
        if free and free[-1][0] + free[-1][1] == a:
            free[-1][1] += room[a]
        else:
            free.append([a, room[a]])
    for a, n in free:
        out[a:a + n] = bytes(n)
    where, total = {}, sum(n for _, n in free)
    for b in sorted(set(data.values()), key=lambda b: (-len(b), b)):
        fits = [f for f in free if f[1] >= need(b)]
        if not fits:
            raise ValueError(f"texts are too long: {sum(need(x) for x in set(data.values()))} bytes, {total} there")
        f = min(fits, key=lambda f: f[1])
        where[b] = f[0]
        out[f[0]:f[0] + len(b)] = b
        f[0], f[1] = f[0] + need(b), f[1] - need(b)
    for a in data:
        for r in refs[a]:
            struct.pack_into("<I", out, r, BASE + where[data[a]])
    return bytes(out), sum(f[1] for f in free)


def translate(d, english):
    """english: {(key): text}, see rows() -> (program, free bytes)"""
    w, new = font.widths(), {}
    for key, part, who, box, jp, addresses in rows(d):
        t = english.get(key)
        if t:
            b = engine.encode(centre(t, w, CENTRED[box], box) if box in CENTRED else t)
            new.update(dict.fromkeys(addresses, b))
    return build(d, new)


def same_titles(d, english, titles):
    """adds the titles of the scenes to the scene list: {Japanese title: English}"""
    return {**{key: titles[jp.strip()] for key, part, _, _, jp, _ in rows(d) if part == "scene list" and jp.strip() in titles}, **english}


def load(path):
    """{key: English} of the filled rows"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["Key"]: r["English"].replace("\\n", "\n") for r in csv.DictReader(f, delimiter="\t") if r["English"]}


def fits(text, box, widths):
    """problems of a text as it will be stored: width without the leading spaces, bytes with them"""
    out = [p for p in engine.problems(text, box, widths) if "bytes" not in p]
    return out + [p for p in engine.problems(centre(text, widths, CENTRED[box], box) if box in CENTRED else text, box, widths) if "bytes" in p]


def problems(d, english):
    w = font.widths()
    return [(key, part, p) for key, part, _, box, _, _ in rows(d) if key in english
            for p in fits(english[key], box, w)]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    d = open(engine.ARM9, "rb").read()
    if sys.argv[1] == "check":
        texts, refs = read(d)
        same, _ = build(d, {})
        again, _ = build(d, {a: t.encode("cp932") for a, t in texts.items()})
        moved, left = build(d, {}, spread=True)
        t2, r2 = read(moved)
        at = {r: t2[a] for a in t2 for r in r2[a]}
        ok = all(at[r] == texts[a] for a in texts for r in refs[a])
        spots = {i for a in texts for i in range(a, a + (len(texts[a].encode("cp932")) + 4) // 4 * 4)} | {i for a in texts for r in refs[a] for i in range(r, r + 4)}
        other = sum(x != y for i, (x, y) in enumerate(zip(d, moved)) if i not in spots)
        print(f"{len(texts)} texts, {sum(map(len, refs.values()))} pointers, {len(rows(d))} different rows")
        print("unchanged:", "IDENTICAL" if same == again == d else "DIFFERENT", "| all moved: every pointer finds its text:", ok, f"| other bytes changed: {other} | free {left} bytes")
        if same != d or again != d or not ok or other:
            sys.exit(1)
    elif sys.argv[1] == "dump":
        if os.path.exists(sys.argv[2]):
            sys.exit(f"{sys.argv[2]} exists: not overwritten")
        r = rows(d)
        with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\r\n")
            w.writerow(("Key", "Part", "Speaker", "Japanese", "English", "Uses", "Note"))
            w.writerows((key, part, who, jp.replace("\n", "\\n"), "", len(a), "") for key, part, who, _, jp, a in r)
        print(len(r), "rows", dict(collections.Counter(x[1] for x in r)))
    elif sys.argv[1] == "problems":
        for p in problems(d, load(sys.argv[2])):
            print(*p)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
