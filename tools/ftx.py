#!/usr/bin/env python3
"""Kumatanchi textures (.ftx, magic FTEX): read, change, write back.

  python tools/ftx.py check                  all files rebuild byte-identical
  python tools/ftx.py export NAME out.png    e.g. gui_01; several textures below each other

Layout: "FTEX", sizes, u32 header size, u32 entries; then blocks "FTX0", u32 size, u32 0x40 = header size, content. First block: "BIT@", u32 count,
"TEXTURES", and for every texture u16 width, u16 height, u32 1, "PALETTES", 16 colours (RGB555, number 0 = transparent). Every further block
is one picture, 4 bits per pixel.
The .mbs file of the same name says how the pieces are put together (not read yet).
"""
import glob, os, struct, sys

import numpy as np

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Dump", "files", "data")


class Textures:
    """pictures: list of (palette (16, 3), colour numbers (height, width)); change the numbers in place"""

    def __init__(self, path):
        self.data = open(path, "rb").read()
        d = self.data
        if d[:4] != b"FTEX":
            raise ValueError(f"{path}: not a texture file")
        at, blocks = struct.unpack_from("<I", d, 8)[0], []
        while d[at:at + 4] == b"FTX0":
            size, head = struct.unpack_from("<2I", d, at + 4)
            blocks.append((at + head, size))
            at += head + size
        info = blocks[0][0]
        count = struct.unpack_from("<I", d, info + 4)[0]
        if d[info:info + 4] != b"BIT@" or d[info + 8:info + 16] != b"TEXTURES" or len(blocks) != count + 1:
            raise ValueError(f"{path}: unknown layout")
        self.pictures, self.places = [], []
        for i, (at, size) in enumerate(blocks[1:]):
            t = info + 16 + 48 * i
            w, h = struct.unpack_from("<HH", d, t)
            if d[t + 8:t + 16] != b"PALETTES" or size != w * h // 2:
                raise ValueError(f"{path}: unknown texture entry")
            c = np.frombuffer(d, "<u2", 16, t + 16).astype(np.uint32)
            rgb = np.stack([c & 31, c >> 5 & 31, c >> 10 & 31], 1)
            b = np.frombuffer(d, np.uint8, size, at)
            self.pictures.append(((rgb << 3 | rgb >> 2).astype(np.uint8), np.stack([b & 15, b >> 4], 1).reshape(h, w).copy()))
            self.places.append(at)

    def build(self):
        d = bytearray(self.data)
        for at, (_, p) in zip(self.places, self.pictures):
            x = p.reshape(-1)
            d[at:at + len(x) // 2] = (x[::2] | x[1::2] << 4).astype(np.uint8).tobytes()
        return bytes(d)

    def draw(self, i, back=(90, 90, 120)):
        pal, p = self.pictures[i]
        out = pal[p]
        out[p == 0] = back
        return out


def files():
    return sorted(glob.glob(os.path.join(DATA, "*.ftx")))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] == "check":
        n = 0
        for f in files():
            t = Textures(f)
            n += len(t.pictures)
            if t.build() != t.data:
                sys.exit(f"{f}: rebuilt file differs")
        print(f"{len(files())} files, {n} textures: rebuilt byte-identical")
    elif sys.argv[1] == "export":
        from PIL import Image
        t = Textures(os.path.join(DATA, sys.argv[2] + ".ftx"))
        pics = [t.draw(i) for i in range(len(t.pictures))]
        w = max(p.shape[1] for p in pics)
        Image.fromarray(np.vstack([np.pad(p, ((0, 2), (0, w - p.shape[1]), (0, 0))) for p in pics])).save(sys.argv[3])
