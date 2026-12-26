#!/usr/bin/env python3
"""Nintendo DS 2D graphics (Nitro): backgrounds made of NSCR (map) + NCGR (tiles) + NCLR (palette).

  python nitro2d.py info   FILE...
  python nitro2d.py screen map.NSCR tiles.NCGR palette.NCLR out.png     draw a background
  python nitro2d.py cells  sprites.NCER tiles.NCGR palette.NCLR out.png    all sprites with their numbers
  python nitro2d.py tiles  tiles.NCGR palette.NCLR out.png [palette number]     sheet of all tiles, 32 per row

For import: Palette, Tiles, Screen. Screen.entries can be changed and written back (Screen.build), Tiles.pixels likewise
(Tiles.set, Tiles.build); without changes both give the original bytes. Cells (NCER) = sprites made of pieces of an NCGR: draw, change pixels with set_pixels,
add / move / drop sprites with build(cells); animations() lists NANR.
"""
import struct, sys

import numpy as np


def blocks(d, magic):
    """{tag: (offset of the content, size of the content)}"""
    if d[:4] != magic:
        raise ValueError(f"expected {magic[::-1].decode()}, found {d[:4]!r}")
    at, n = struct.unpack_from("<HH", d, 12)
    out = {}
    for _ in range(n):
        tag, size = struct.unpack_from("<4sI", d, at)
        out[tag[::-1].decode("latin1")] = (at + 8, size - 8)
        at += size
    return out


class Palette:
    def __init__(self, path):
        d = open(path, "rb").read()
        at, _ = blocks(d, b"RLCN")["PLTT"]
        _, _, size, start = struct.unpack_from("<4I", d, at)
        c = np.frombuffer(d, "<u2", min(size, len(d) - at - start) // 2, at + start).astype(np.uint32)
        rgb = np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], 1)
        self.rgb = (rgb << 3 | rgb >> 2).astype(np.uint8)


class Tiles:
    def __init__(self, path):
        self.data = bytearray(open(path, "rb").read())
        at, _ = blocks(self.data, b"RGCN")["CHAR"]
        self.height, self.width, fmt, self.mapping, self.linear, self.size, start = struct.unpack_from("<HHIIIII", self.data, at)
        self.bpp, self.start = {3: 4, 4: 8}[fmt], at + start
        self.count = self.size // (8 * self.bpp)
        if self.linear & 1:
            raise ValueError("bitmap (not tiled) NCGR: not supported")

    def tile(self, n):
        """8 x 8 colour numbers"""
        size = 8 * self.bpp
        b = np.frombuffer(bytes(self.data[self.start + n * size:self.start + (n + 1) * size]), np.uint8)
        if self.bpp == 4:
            b = np.stack([b & 15, b >> 4], 1).ravel()
        return b.reshape(8, 8)

    def set(self, n, pixels):
        p = np.asarray(pixels, np.uint8).reshape(-1)
        if p.max() >= 1 << self.bpp:
            raise ValueError("colour number too big")
        if self.bpp == 4:
            p = p[::2] | p[1::2] << 4
        size = 8 * self.bpp
        self.data[self.start + n * size:self.start + (n + 1) * size] = p.tobytes()

    def build(self):
        return bytes(self.data)


class Screen:
    """entries[row, column]: tile number | 0x400 flip x | 0x800 flip y | palette << 12"""

    def __init__(self, path):
        self.data = bytearray(open(path, "rb").read())
        at, _ = blocks(self.data, b"RCSN")["SCRN"]
        w, h, self.kind, size = struct.unpack_from("<HHII", self.data, at)
        self.start, self.cols, self.rows = at + 12, w // 8, h // 8
        if size != self.cols * self.rows * 2:
            raise ValueError("affine map (one byte per tile): not supported")
        raw = np.frombuffer(bytes(self.data[self.start:self.start + size]), "<u2")
        self.order = self._order()
        self.entries = np.zeros((self.rows, self.cols), np.uint16)
        self.entries.reshape(-1)[self.order] = raw

    def _order(self):
        """position in the picture of every stored entry: big maps are stored as blocks of 32 x 32"""
        cell = np.arange(self.rows * self.cols).reshape(self.rows, self.cols)
        if self.cols <= 32 and self.rows <= 32:
            return cell.ravel()
        return np.concatenate([cell[y:y + 32, x:x + 32].ravel() for y in range(0, self.rows, 32) for x in range(0, self.cols, 32)])

    def build(self):
        d = bytearray(self.data)
        raw = self.entries.reshape(-1)[self.order].astype("<u2").tobytes()
        d[self.start:self.start + len(raw)] = raw
        return bytes(d)

    def draw(self, tiles, palette, first=0):
        """(rows * 8, columns * 8, 3) colours. first = tile that number 0 means (big pictures use several maps for 1024 tiles each)"""
        out = np.zeros((self.rows * 8, self.cols * 8), np.int32)
        for (y, x), e in np.ndenumerate(self.entries):
            e = int(e)
            if first + (e & 0x3FF) >= tiles.count:
                continue
            t = tiles.tile(first + (e & 0x3FF))
            t = t[:, ::-1] if e & 0x400 else t
            t = t[::-1] if e & 0x800 else t
            out[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = t + (e >> 12) * 16 if tiles.bpp == 4 else t
        return palette.rgb[np.minimum(out, len(palette.rgb) - 1)]


OBJ_SIZE = [[(8, 8), (16, 16), (32, 32), (64, 64)], [(16, 8), (32, 8), (32, 16), (64, 32)], [(8, 16), (8, 32), (16, 32), (32, 64)]]


class Cells:
    """NCER: cells[n] = list of sprites (dicts: x, y, w, h, tile, palette, flip_x, flip_y, at = place of its 6 bytes in the file).
    The first sprite of a cell is in front."""

    def __init__(self, path, tiles):
        self.data = bytearray(open(path, "rb").read())
        at, _ = blocks(self.data, b"RECN")["CEBK"]
        n, attr, cells, self.mapping = struct.unpack_from("<HHII", self.data, at)
        self.step = {0: 1, 1: 2, 2: 4, 3: 8, 4: 1}[self.mapping]         # tiles of 32 bytes per number (1D 32K, 64K, 128K, 256K; 2D)
        if self.mapping == 4:
            raise ValueError("2D mapping: not supported")
        size = 16 if attr & 1 else 8
        self.tiles, self.cells = tiles, []
        for i in range(n):
            count, _, first = struct.unpack_from("<HHI", self.data, at + cells + i * size)
            out = []
            for k in range(count):
                o = at + cells + n * size + first + 6 * k
                a, b, c = struct.unpack_from("<3H", self.data, o)
                w, h = OBJ_SIZE[a >> 14][b >> 14]
                rot = a >> 8 & 1
                out.append({"x": (b & 511 ^ 256) - 256, "y": (a & 255 ^ 128) - 128, "w": w, "h": h, "tile": (c & 1023) * self.step * 32 // (8 * tiles.bpp),
                            "palette": c >> 12, "flip_x": bool(b & 0x1000 and not rot), "flip_y": bool(b & 0x2000 and not rot), "at": o})
            self.cells.append(out)

    def pixels(self, s):
        """colour numbers of a sprite as stored (not flipped)"""
        t = [self.tiles.tile(s["tile"] + i) for i in range(s["w"] * s["h"] // 64)]
        return np.vstack([np.hstack(t[i:i + s["w"] // 8]) for i in range(0, len(t), s["w"] // 8)])

    def set_pixels(self, s, p):
        i = 0
        for y in range(0, s["h"], 8):
            for x in range(0, s["w"], 8):
                self.tiles.set(s["tile"] + i, p[y:y + 8, x:x + 8])
                i += 1

    def build(self, cells):
        """NCER file with other sprites: cells = list like self.cells (x, y, w, h, tile, palette, flip_x, flip_y, optional at).
        A sprite with "at" keeps its other bits (priority ...). Unchanged cells give the original file."""
        d = bytes(self.data)
        at, size = blocks(d, b"RECN")["CEBK"]
        n, attr, first_cell, _ = struct.unpack_from("<HHII", d, at)
        step = 16 if attr & 1 else 8
        if len(cells) != n:
            raise ValueError("number of cells must stay the same")
        head, body = bytearray(d[at:at + first_cell + n * step]), bytearray()
        for i, cell in enumerate(cells):
            o = first_cell + i * step
            struct.pack_into("<H", head, o, len(cell))
            struct.pack_into("<I", head, o + 4, len(body))
            for s in cell:
                a, b, c = struct.unpack_from("<3H", d, s["at"]) if "at" in s else (0, 0, 0)
                shape = next((k, m) for k, r in enumerate(OBJ_SIZE) for m, v in enumerate(r) if v == (s["w"], s["h"]))
                number, rest = divmod(s["tile"] * 8 * self.tiles.bpp, self.step * 32)
                if rest or number > 1023:
                    raise ValueError("tile number not possible")
                a = a & 0x3F00 | s["y"] & 255 | shape[0] << 14
                b = b & 0x0E00 | s["x"] & 511 | shape[1] << 14 | (b & 0x3000 if a & 0x100 else s["flip_x"] << 12 | s["flip_y"] << 13)
                body += struct.pack("<3H", a, b, c & 0x0C00 | number | s["palette"] << 12)
        old_end = first_cell + n * step + max((struct.unpack_from("<I", d, at + first_cell + i * step + 4)[0]
                                               + 6 * struct.unpack_from("<H", d, at + first_cell + i * step)[0]) for i in range(n))
        tail = d[at + old_end:at + size]                              # padding, or tables that would have to move
        if any(tail):
            raise ValueError("unknown data after the sprites")
        new = bytes(head + body)
        new += bytes(-len(new) % 4) if (body and cells != self.cells) else tail
        out = bytearray(d[:at - 8] + d[at - 8:at - 4] + struct.pack("<I", len(new) + 8) + new + d[at + size:])
        struct.pack_into("<I", out, 8, len(out))
        return bytes(out)

    def box(self, n):
        c = self.cells[n]
        if not c:
            return 0, 0, 0, 0                      # empty sprites exist
        return (min(s["x"] for s in c), min(s["y"] for s in c), max(s["x"] + s["w"] for s in c), max(s["y"] + s["h"] for s in c))

    def draw(self, n, palette, back=(90, 90, 120)):
        """picture of a cell; its left upper corner is box(n)[:2]"""
        x0, y0, x1, y1 = self.box(n)
        out = np.full((y1 - y0, x1 - x0, 3), back, np.uint8)
        for s in reversed(self.cells[n]):
            p = self.pixels(s)
            p = p[:, ::-1] if s["flip_x"] else p
            p = p[::-1] if s["flip_y"] else p
            part = out[s["y"] - y0:s["y"] - y0 + s["h"], s["x"] - x0:s["x"] - x0 + s["w"]]
            colour = p.astype(int) + (s["palette"] * 16 if self.tiles.bpp == 4 else 0)
            part[p > 0] = palette.rgb[np.minimum(colour, len(palette.rgb) - 1)][p > 0]
        return out


def animations(path):
    """NANR: for every animation the list of (cell, duration) of its frames"""
    d = open(path, "rb").read()
    at, _ = blocks(d, b"RNAN")["ABNK"]
    n, _, seqs, frames, data = struct.unpack_from("<HHIII", d, at)
    out = []
    for i in range(n):
        count, _, kind, _, first = struct.unpack_from("<HHIII", d, at + seqs + 16 * i)
        row = []
        for k in range(count):
            o, time = struct.unpack_from("<IH", d, at + frames + first + 8 * k)
            row.append((struct.unpack_from("<H", d, at + data + o)[0], time))
        out.append(row)
    return out


def main():
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    if a[0] == "info":
        for p in a[1:]:
            m = open(p, "rb").read(4)
            if m == b"RCSN":
                s = Screen(p)
                print(f"{p}: map {s.cols * 8}x{s.rows * 8}, tiles up to {int((s.entries & 0x3FF).max())}, palettes {sorted(set((s.entries >> 12).ravel().tolist()))}")
            elif m == b"RGCN":
                t = Tiles(p)
                print(f"{p}: {t.count} tiles, {t.bpp} bits per pixel")
            elif m == b"RLCN":
                print(f"{p}: {len(Palette(p).rgb)} colours")
            else:
                print(f"{p}: {m!r}")
        return
    from PIL import Image
    if a[0] == "screen":
        Image.fromarray(Screen(a[1]).draw(Tiles(a[2]), Palette(a[3]))).save(a[4])
    elif a[0] == "cells":
        from PIL import ImageDraw
        c, p = Cells(a[1], Tiles(a[2])), Palette(a[3])
        pics = [(n, c.draw(n, p)) for n in range(len(c.cells)) if c.cells[n]]
        sheet, x, y, tall = Image.new("RGB", (1200, 8000)), 0, 0, 0
        for n, im in pics:
            h, w = im.shape[:2]
            if x + max(w, 24) > sheet.width:
                x, y, tall = 0, y + tall + 4, 0
            ImageDraw.Draw(sheet).text((x + 1, y), str(n), fill="white")
            sheet.paste(Image.fromarray(im), (x, y + 11))
            x, tall = x + max(w, 24) + 4, max(tall, h + 11)
        sheet.crop((0, 0, sheet.width, y + tall)).save(a[4])
    elif a[0] == "tiles":
        t, p, base = Tiles(a[1]), Palette(a[2]), (int(a[4]) if len(a) > 4 else 0) * 16
        rows = (t.count + 31) // 32
        im = np.zeros((rows * 8, 256), np.int32)
        for n in range(t.count):
            im[n // 32 * 8:n // 32 * 8 + 8, n % 32 * 8:n % 32 * 8 + 8] = t.tile(n) + (base if t.bpp == 4 else 0)
        Image.fromarray(p.rgb[np.minimum(im, len(p.rgb) - 1)]).save(a[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
