#!/usr/bin/env python3
"""English letters for the main font: ASCII codes get the shapes of the font's own full-width letters.

  python tools/font.py preview.png

Signs the main font lacks are drawn below. The game adds 1 pixel after every letter.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from nftr import Font

FONT = os.path.join(HERE, "..", "Dump", "files", "data", "kumafont.nftr")
SPACE = 3                       # + 1
DRAWN = {                       # first row = row 1 of the cell; capitals stand on row 9, small letters begin at row 3
    "'": ["#", "#", "#"],
    '"': ["#.#", "#.#", "#.#"],
    "-": [""] * 5 + ["####"],
    "~": [""] * 4 + [".##..#", "#..##."],
    "*": ["", "#.#", ".#.", "#.#"],
    "=": [""] * 3 + ["#####", "", "#####"],
    "#": ["", ".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#."],
    "$": ["..#..", ".####", "#.#..", "#.#..", ".###.", "..#.#", "..#.#", "####.", "..#.."],
    "<": ["", "", "...#", "..#.", ".#..", "#...", ".#..", "..#.", "...#"],
    ">": ["", "", "#...", ".#..", "..#.", "...#", "..#.", ".#..", "#..."],
    "\\": ["#.....#", ".#...#.", "..#.#..", "...#...", ".#####.", "...#...", ".#####.", "...#...", "...#..."],     # \u00a5
    "[": ["##"] + ["#."] * 8 + ["##"],
    "]": ["##"] + [".#"] * 8 + ["##"],
}

NUMBERS = {                     # 6 pixels wide, all take 8 (2 free between them), so numbers stand below each other
    "0": [".####.", "#....#", "#....#", "#....#", "#....#", "#....#", "#....#", "#....#", ".####."],
    "1": ["...#..", "..##..", ".#.#..", "...#..", "...#..", "...#..", "...#..", "...#..", "...#.."],
    "2": [".####.", "#....#", ".....#", ".....#", "...##.", "..#...", ".#....", "#.....", "######"],
    "3": [".####.", "#....#", ".....#", ".....#", "..###.", ".....#", ".....#", "#....#", ".####."],
    "4": ["....#.", "...##.", "..#.#.", ".#..#.", "#...#.", "#...#.", "######", "....#.", "....#."],
    "5": ["######", "#.....", "#.....", "#####.", ".....#", ".....#", ".....#", "#....#", ".####."],
    "6": [".####.", "#....#", "#.....", "#.###.", "##...#", "#....#", "#....#", "#....#", ".####."],
    "7": ["######", ".....#", "....#.", "....#.", "...#..", "...#..", "..#...", "..#...", "..#..."],
    "8": [".####.", "#....#", "#....#", "#....#", ".####.", "#....#", "#....#", "#....#", ".####."],
    "9": [".####.", "#....#", "#....#", "#....#", "#...##", ".###.#", ".....#", "#....#", ".####."],
}


def ink(rows):
    x = [i for r in rows for i, v in enumerate(r) if v]
    return (min(x), max(x)) if x else (0, -1)


def letters(f):
    """[(code, rows, (left, width, advance))], every letter moved to the left edge and as wide as its ink"""
    out = [(0x20, [], (0, 0, SPACE)), (0x60, [], (0, 0, 0))]        # ` = invisible, 1 pixel: for exact centring (program.centre)
    for c in range(0x21, 0x7F):
        ch = chr(c)
        wide = int.from_bytes(chr(c + 0xFEE0).encode("cp932", "replace"), "big")
        if ch in NUMBERS:
            out.append((c, [[0] * f.w] + [[int(x == "#") for x in r.ljust(f.w, ".")] for r in NUMBERS[ch]], (0, 7, 7)))
            continue
        if ch in DRAWN:
            rows = [[0] * f.w] + [[int(x == "#") for x in r.ljust(f.w, ".")] for r in DRAWN[ch]]
        elif wide in f.map:
            rows = f.pixels(f.map[wide])
        else:
            continue
        a, b = ink(rows)
        rows = [r[a:] + [0] * a for r in rows]
        out.append((c, rows, (0, b - a + 1, b - a + 1)))
    return out


def build():
    f = Font(FONT)
    return f.build(letters(f))


def widths():
    """{character: pixels it takes in the patched game}, two-byte characters not included"""
    f = Font(FONT)
    return {chr(c): w[2] + 1 for c, _, w in letters(f)}


if __name__ == "__main__":
    from PIL import Image
    f = Font(FONT)
    table = {chr(c): (rows, w[2]) for c, rows, w in letters(f)}
    print("no letter for:", " ".join(chr(c) for c in range(0x21, 0x7F) if chr(c) not in table))
    text = ["The quick brown fox jumps over the lazy dog.", "PACK MY BOX WITH FIVE DOZEN LIQUOR JUGS!", "\"What's that?\" - 0123456789 (50%) 1+1=2 ~",
            "Hello, Kumatan! It's a [sunny] day; isn't it: #1 $5 *a* <b> x/y &", "minimum illness will fill WAVY Type Today jiggly quay"]
    im = Image.new("L", (360, 16 * len(text) + 4), 255)
    for n, line in enumerate(text):
        x = 3
        for ch in line:
            rows, w = table[ch]
            for y, r in enumerate(rows):
                for i, v in enumerate(r):
                    if v:
                        im.putpixel((x + i, 3 + 16 * n + y), 0)
            x += w + 1
    im.resize((im.width * 3, im.height * 3), 0).save(sys.argv[1])
