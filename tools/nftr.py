#!/usr/bin/env python3
"""Read a Nintendo DS NFTR font: python nftr.py font.nftr [sheet.png]     (class Font for import)"""
import struct, sys


class Font:
    def __init__(self, path):
        d = self.data = open(path, "rb").read()
        if d[:4] != b"RTFN":
            raise ValueError(f"{path}: not an NFTR font")
        self.version, size, head, blocks = struct.unpack_from("<HIHH", d, 6)
        at = head
        self.blocks = []
        for _ in range(blocks):
            tag, n = d[at:at + 4][::-1].decode(), struct.unpack_from("<I", d, at + 4)[0]
            self.blocks.append((tag, at, n))
            at += n
        f = next(a for t, a, _ in self.blocks if t == "FINF")
        self.line, self.default = d[f + 9], struct.unpack_from("<H", d, f + 10)[0]
        self.default_width = struct.unpack_from("<bBb", d, f + 12)
        self.encoding = d[f + 15]               # 0 UTF-8, 1 UTF-16, 2 Shift-JIS, 3 CP1252
        glyph, width, cmap = struct.unpack_from("<3I", d, f + 16)
        self.w, self.h, self.cell, self.baseline, self.maxw, self.bpp, self.flags = struct.unpack_from("<BBHbBBB", d, glyph)
        self.glyphs = glyph + 8
        self.count = (struct.unpack_from("<I", d, glyph - 4)[0] - 16) // self.cell
        self.widths, self.map, self.cmaps = {}, {}, []
        while width:
            a, b, width_next = struct.unpack_from("<HHI", d, width)
            for i in range(a, b + 1):
                self.widths[i] = struct.unpack_from("<bBb", d, width + 8 + 3 * (i - a))     # left, glyph width, advance
            width = width_next
        while cmap:
            a, b, kind, nxt = struct.unpack_from("<HHII", d, cmap)
            self.cmaps.append((a, b, kind))
            p = cmap + 12
            if kind == 0:
                g = struct.unpack_from("<H", d, p)[0]
                pairs = [(c, g + c - a) for c in range(a, b + 1)]
            elif kind == 1:
                pairs = list(zip(range(a, b + 1), struct.unpack_from(f"<{b - a + 1}H", d, p)))
            else:
                n = struct.unpack_from("<H", d, p)[0]
                pairs = [struct.unpack_from("<HH", d, p + 2 + 4 * i) for i in range(n)]
            self.map.update((c, g) for c, g in pairs if g != 0xFFFF)
            cmap = nxt

    def pixels(self, g):
        """rows of pixel values"""
        n = int.from_bytes(self.data[self.glyphs + g * self.cell:self.glyphs + (g + 1) * self.cell], "big")
        bits = self.cell * 8
        return [[n >> (bits - self.bpp * (y * self.w + x + 1)) & (1 << self.bpp) - 1 for x in range(self.w)] for y in range(self.h)]

    def build(self, extra=()):
        """the font file again; extra = [(code, rows of pixel values, (left, width, advance))] adds or redraws characters"""
        cells = [self.data[self.glyphs + g * self.cell:self.glyphs + (g + 1) * self.cell] for g in range(self.count)]
        widths = [self.widths.get(g, self.default_width) for g in range(self.count)]
        added = {}
        for code, rows, width in extra:
            bits = 0
            for y in range(self.h):
                for x in range(self.w):
                    bits = bits << self.bpp | (rows[y][x] if y < len(rows) and x < len(rows[y]) else 0)
            cell = (bits << self.cell * 8 - self.bpp * self.w * self.h).to_bytes(self.cell, "big")
            if code in self.map:
                cells[self.map[code]], widths[self.map[code]] = cell, width
            else:
                added[code] = len(cells)
                cells.append(cell)
                widths.append(width)
        out = bytearray(self.data[:self.blocks[0][1] + self.blocks[0][2]])      # header and FINF

        def block(tag, body):
            body += bytes(-len(body) % 4)
            out.extend(tag[::-1].encode() + struct.pack("<I", len(body) + 8) + body)
            return len(out) - len(body)
        finf = self.blocks[0][1]
        old = next(a for t, a, _ in self.blocks if t == "CGLP")
        glyph = block("CGLP", self.data[old + 8:old + 16] + b"".join(cells))
        width = block("CWDH", struct.pack("<HHI", 0, len(cells) - 1, 0) + b"".join(struct.pack("<bBb", *w) for w in widths))
        maps = [(a, self.data[a + 8:a + n]) for t, a, n in self.blocks if t == "CMAP"]
        bodies = [m[:8] + bytes(4) + m[12:] for _, m in maps]
        if added:                               # first match wins in the game's search, and the last original block covers everything
            lo, hi = min(added), max(added)
            bodies.insert(0, struct.pack("<HHII", lo, hi, 1, 0) + b"".join(struct.pack("<H", added.get(c, 0xFFFF)) for c in range(lo, hi + 1)))
        at = [block("CMAP", b) for b in bodies]
        for a, b in zip(at, at[1:]):
            struct.pack_into("<I", out, a + 8, b)
        struct.pack_into("<3I", out, finf + 16, glyph, width, at[0])
        struct.pack_into("<I", out, 8, len(out))
        struct.pack_into("<H", out, 14, 3 + len(at))
        return bytes(out)

    def char(self, code):
        if self.encoding == 2:
            return (code.to_bytes(2, "big") if code > 255 else bytes([code])).decode("cp932", "replace")
        return chr(code)


if __name__ == "__main__":
    f = Font(sys.argv[1])
    print(f"version {f.version:#x}, cell {f.w}x{f.h}, {f.bpp} bpp, {f.count} glyphs, line height {f.line}, encoding {f.encoding}, "
          f"baseline {f.baseline}, blocks {[(t, n) for t, _, n in f.blocks]}")
    print("code ranges", [(hex(a), hex(b), k) for a, b, k in f.cmaps], len(f.map), "characters")
    print("".join(f.char(c) for c in sorted(f.map)))
    print("widths (left, width, advance):", {f.char(c): f.widths.get(g, f.default_width) for c, g in sorted(f.map.items())[:100]})
    if len(sys.argv) > 2:
        from PIL import Image
        cols, z = 32, 2
        im = Image.new("L", (cols * (f.w + 2), (f.count + cols - 1) // cols * (f.h + 2)), 90)
        top = (1 << f.bpp) - 1
        for g in range(f.count):
            for y, row in enumerate(f.pixels(g)):
                for x, v in enumerate(row):
                    im.putpixel((g % cols * (f.w + 2) + x, g // cols * (f.h + 2) + y), 255 - v * 255 // top)
        im.resize((im.width * z, im.height * z), 0).save(sys.argv[2])
