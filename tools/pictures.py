#!/usr/bin/env python3
"""Changed pictures: all labels in English (words from pictures.tsv, letters from lettering.py), the keyboard of the name screen, the yen sign.

  python tools/pictures.py preview.png      the keyboard; the labels: pictures.tsv

Keyboard = sprites 2 (capitals) and 3 (small letters) of gui_cell_panel01; 0 and 1 are the kana pages, which can no longer be opened, so
the tiles that only sprite 1 uses are free. The keys あ / A/1 become ABC / abc (the active one white, the other orange like BACK), 大 / 小 go.
The functions of the keys are changed in engine.py.
"""
import csv, os, struct, sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, HERE)
import ftx, lettering, nitro2d

DATA = os.path.join(HERE, "..", "Dump", "files", "data")
CLEAR, WHITE, LINE, INK = 0, 5, 7, 11        # colour numbers
FREE = 300                                   # 16 tiles of the kana page


def piece(cells, n, x, y):
    return next(s for s in cells.cells[n] if (s["x"], s["y"]) == (x, y))


def key_letter(cells, n, column):
    """ink of the key in this column of the second row, cut to its width"""
    p = cells.pixels(piece(cells, n, -64, -16))[:16, column * 16:column * 16 + 16] == INK
    used = np.flatnonzero(p.any(0))
    return p[:, used[0]:used[-1] + 1]


def label(cells, n):
    """the letters ABC / abc as they stand on the keys, 2 pixels apart; 16 rows"""
    parts = [key_letter(cells, n, c) for c in range(3)]
    gap = np.zeros((16, 2), bool)
    return np.hstack([parts[0], gap, parts[1], gap, parts[2]])


def key(cells, n, active):
    """a key two fields wide: 16 x 32 colour numbers"""
    out = cells.pixels(piece(cells, 2, 80, 16))[:16].copy()            # BACK
    face = np.bincount(out[2:12, 2:30].ravel(), minlength=16)
    face[WHITE] = 0
    orange = int(face.argmax())
    out[out == WHITE] = orange                                         # without its text
    if active:
        out = cells.pixels(piece(cells, 2, -112, -32))[:16].copy()     # the old white key
        out[out == INK] = WHITE
    text = label(cells, n)
    x = (31 - text.shape[1]) // 2
    out[:, x:x + text.shape[1]][text] = INK if active else WHITE
    return out


def keyboard():
    """{file name: new content}"""
    tiles = nitro2d.Tiles(os.path.join(DATA, "gui_cell_panel01.NCGR"))
    cells = nitro2d.Cells(os.path.join(DATA, "gui_cell_panel01.NCER"), tiles)
    used = {s["tile"] + i for n, c in enumerate(cells.cells) if n != 1 for s in c for i in range(s["w"] * s["h"] // 64)}
    if used & set(range(FREE, FREE + 16)):
        raise ValueError("tiles are not free")
    new = {n: np.vstack([key(cells, 2, n == 2), key(cells, 3, n == 3)]) for n in (2, 3)}
    for n in (2, 3):
        s = piece(cells, n, -112, -32)
        if n == 3:
            s["tile"] = FREE
            at = s["at"] + 4
            old = int.from_bytes(cells.data[at:at + 2], "little")
            cells.data[at:at + 2] = (old & 0xFC00 | FREE // (cells.step)).to_bytes(2, "little")
        cells.set_pixels(s, new[n])
        cells.set_pixels(piece(cells, n, -80, -32), np.full((32, 16), CLEAR, np.uint8))
    return {"gui_cell_panel01.NCGR": tiles.build(), "gui_cell_panel01.NCER": bytes(cells.data)}


YEN = """
.1....1.
.51..15.
..1..1..
..5115..
.111111.
...11...
.111111.
...11..."""


def texts():
    """{number: English} of pictures.tsv"""
    with open(os.path.join(HERE, "..", "pictures.tsv"), encoding="utf-8-sig", newline="") as f:
        return {int(r["No"]): r["English"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def far(rgb, back):
    """the colour of this list that differs most from the ground = the ink"""
    return max(rgb, key=lambda c: abs(np.asarray(c, float) - back).sum())


def best_gap(text, room, gap=3, **style):
    """widest letter spacing (at most gap) that fits"""
    for g in range(gap, 0, -1):
        if lettering.width(text, gap=g, **style) + 2 <= room:
            return g
    raise ValueError(f"{text!r} is wider than {room} pixels")


def line(text, room, rgb, allowed, back, clear=0, rows=16, base=12, gap=3, ink=None, left=None, **style):
    """a label: rows x room colour numbers, centred (or from the left)"""
    size = {k: v for k, v in style.items() if k in ("size", "sx")}
    g = best_gap(text, room, gap, **size)
    x = (room - lettering.width(text, gap=g, **size)) // 2 if left is None else left
    cover = lettering.draw(text, (rows, room), x, base, gap=g, **style)
    return lettering.shades(cover, rgb, far([rgb[i] for i in allowed], back) if ink is None else rgb[ink], back, allowed, clear)


class Sheet:
    """one sprite file being changed"""

    def __init__(self, name, colours="gui_cell01a"):
        self.name, self.tiles = name, nitro2d.Tiles(os.path.join(DATA, name + ".NCGR"))
        self.cells = nitro2d.Cells(os.path.join(DATA, name + ".NCER"), self.tiles)
        self.rgb = nitro2d.Palette(os.path.join(DATA, colours + ".NCLR")).rgb.astype(int)
        self.new = [[dict(s) for s in c] for c in self.cells.cells]
        self.free = []

    def colours(self, palette):
        return self.rgb[palette * 16:palette * 16 + 16]

    def used(self, sprites):
        """colour numbers of the original letters (without rare ones)"""
        n = sum(np.bincount(self.cells.pixels(s).ravel(), minlength=16) for s in sprites)
        return [i for i in range(1, 16) if n[i] >= 3]

    def paint(self, parts, picture):
        """picture over several sprites side by side (left to right)"""
        x = 0
        for s in parts:
            self.cells.set_pixels(s, picture[:, x:x + s["w"]])
            x += s["w"]

    def release(self, sprites):
        for s in sprites:
            self.free += [s["tile"] + i for i in range(0, s["w"] * s["h"] // 64, 4)]
        self.free = sorted(set(self.free))

    def fields(self, picture, x, y, like):
        """new sprites of 16 x 16 for this picture (width = multiple of 16), tiles from the released ones"""
        out = []
        for i in range(0, picture.shape[1], 16):
            s = {**like, "x": x + i, "y": y, "w": 16, "h": 16, "tile": self.free.pop(0)}
            self.cells.set_pixels(s, picture[:, i:i + 16])
            out.append(s)
        return out

    def files(self):
        return {self.name + ".NCGR": self.tiles.build(), self.name + ".NCER": self.cells.build(self.new)}


CREAM = np.array([255, 247, 206.])                                      # ground of buttons and fields


def fields_for(text, limit, least=1):
    """room in pixels, in steps of 16"""
    for n in range(least, limit + 1):
        if lettering.width(text) + 2 <= n * 16:
            return n * 16
    raise ValueError(f"{text!r} is too long")


def parts01():
    """buttons, banners, tags, status words, headings"""
    t, sh = texts(), Sheet("gui_cell_parts01")
    cells, new = sh.cells.cells, sh.new
    cells_of = {no: range(135 + 9 * (no - 1), 144 + 9 * (no - 1)) for no in range(1, 28)}
    banners = {no: range(22 + 5 * (no - 28), 27 + 5 * (no - 28)) for no in range(28, 38)}
    words = {no: no + 36 for no in range(53, 72)}                       # status words: cells 89-107
    used = {s["tile"] + i for c in cells for s in c for i in range(s["w"] * s["h"] // 64)}
    sh.free = [i for i in range(0, sh.tiles.count, 4) if not used & set(range(i, i + 4))] + [376]    # 376 = K of OKEIKO
    letters = lambda k: [s for s in cells[k] if s["palette"] == 1]
    ramp = {"button": sh.used(s for r in cells_of.values() for s in letters(r[5])),
            "banner": sh.used(s for r in banners.values() for s in cells[r[4]] if s["w"] == 32 and s["h"] == 16),
            "word": sh.used(s for k in words.values() for s in cells[k])}
    titles = {73: (5, 208, 216), 74: (5, 196, 204), 75: (5, 184, 192), 76: (7, 356), 77: (7, 348), 78: (7, 336, 344), 79: (7, 328), 80: (7, 316, 324)}
    old_titles = {no: [s for s in cells[k] if s["tile"] in tiles] for no, (k, *tiles) in titles.items()}
    centre = {no: (min(s["x"] for s in v) + max(s["x"] + s["w"] for s in v)) // 2 for no, v in old_titles.items()}
    # all tiles of the old words go into one pool
    for r in cells_of.values():
        sh.release(letters(r[5]))
    for r in banners.values():
        for k in r:
            sh.release(s for s in cells[k] if s["h"] == 16 and s["tile"] != 580)          # 580 = paw
    for k in words.values():
        sh.release(cells[k])
    for v in old_titles.values():
        sh.release(v)
    for no, r in cells_of.items():
        like = letters(r[5])[0]
        room = fields_for(t[no], 5)
        made = sh.fields(line(t[no], room, sh.colours(1), ramp["button"], CREAM), 48 - room // 2, 4, like)
        for k in r:
            frame = [s for s in cells[k] if s["palette"] == 0]
            lo, hi = min(s["x"] for s in frame), max(s["x"] + s["w"] for s in frame)
            lo += 8 * (room > 48 and hi - lo < 64)                          # small frame of the opening button
            new[k] = [s for s in made if k > r[0] and s["x"] >= lo and s["x"] + 16 <= hi] + [dict(s) for s in frame]
    for no, r in banners.items():
        room = fields_for(t[no], 4)
        like = next(s for s in cells[r[4]] if s["w"] == 32 and s["h"] == 16)
        made = sh.fields(line(t[no], room, sh.colours(0), ramp["banner"], sh.colours(0)[6]), 64 - room // 2, 8, like)
        for k in r:
            frame = [s for s in cells[k] if s["h"] == 32]
            lo, hi = min(s["x"] for s in frame), max(s["x"] + s["w"] for s in frame)
            new[k] = [s for s in made if s["x"] >= lo and s["x"] + 16 <= hi] + [dict(s) for s in cells[k] if s["h"] == 32 or s["tile"] == 580]
    for no, k in words.items():
        room = fields_for(t[no], 4)
        new[k] = sh.fields(line(t[no], room, sh.colours(1), ramp["word"], CREAM), 24 - room // 2, cells[k][0]["y"], cells[k][0])
    for no, (k, *_) in titles.items():
        room = fields_for(t[no], 4)
        old = old_titles[no]
        made = sh.fields(line(t[no], room, sh.colours(1), ramp["word"], CREAM), centre[no] - room // 2, old[0]["y"], old[0])
        new[k] = made + [s for s in new[k] if s["at"] not in {o["at"] for o in old}]
    # tags: frame and ground stay, only the letters change
    for no, k in zip(range(39, 53), (74, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88)):
        parts = sorted(cells[k], key=lambda s: s["x"])
        p, rgb = np.hstack([sh.cells.pixels(s) for s in parts]), sh.colours(parts[0]["palette"])
        inner = p[2:14, 6:58]
        count = np.bincount(inner.ravel(), minlength=16)
        ground = int(count.argmax())
        allowed = [i for i in range(16) if count[i] >= 3 and i != ground]
        q = line(t[no], 54, rgb, allowed, rgb[ground], ground, rows=16, base=12, gap=3)
        q = np.pad(q, ((0, 0), (5, 5)), constant_values=ground)
        for y in range(1, 15):                                             # clear between the round ends
            a = {1: 6, 2: 4, 3: 3, 4: 3, 11: 3, 12: 3, 13: 4, 14: 6}.get(y, 2)
            p[y, a:64 - a] = ground
        p[q != ground] = q[q != ground]
        sh.paint(parts, p)
    # stamp
    s = cells[72][0]
    p, rgb = sh.cells.pixels(s), sh.colours(1)
    ground = int(np.bincount(p.ravel(), minlength=16)[1:].argmax()) + 1
    yy, xx = np.mgrid[:32, :64]
    top = np.array([np.flatnonzero(p[:, x])[0] if p[:, x].any() else 99 for x in range(64)])
    bottom = np.array([np.flatnonzero(p[:, x])[-1] if p[:, x].any() else -1 for x in range(64)])
    inside = (yy >= top + 4) & (yy <= bottom - 4) & (xx >= 4) & (xx < 60)
    allowed = [i for i in range(1, 16) if (p[inside] == i).sum() >= 5 and i != ground]
    p[inside] = ground
    g = best_gap(t[38], 54)
    w = lettering.width(t[38], gap=g)
    x = 32 - w // 2
    cover = lettering.draw(t[38], (32, 64), x, 22, gap=g, slope=-1 / 16)
    q = lettering.shades(cover, rgb, far([rgb[i] for i in allowed], rgb[ground]), rgb[ground], allowed, ground)
    p[q != ground] = q[q != ground]
    sh.cells.set_pixels(s, p)
    # OKEIKO -> LESSONS out of the letters of the other headings, laid out like PROFILE
    letter = {"L": 364, "E": 308, "S": 144, "O": 136, "N": 120}
    row = [s for s in cells[7] if s["y"] == -96]
    under = [s for s in cells[9] if s["y"] != -96]
    word = iter(t[145])
    new[9] = [{**s, "tile": letter[next(word)]} if s["w"] == 16 and s["tile"] != 168 else dict(s) for s in sorted(row, key=lambda s: s["x"])]
    new[9] += [dict(s) for s in under]
    # tiny words under the icons
    for no, k in ((146, 14), (147, 13)):
        s = cells[k][0]
        p = sh.cells.pixels(s)
        p[24:28 + 1, slice(1, 32) if k == 13 else slice(3, 31)] = 6
        w = tiny(t[no])
        x = (3 + 31 - w.shape[1]) // 2 if k == 14 else 16 - w.shape[1] // 2
        p[24:29, x:x + w.shape[1]][w] = 5
        sh.cells.set_pixels(s, p)
    s = cells[119][0]
    sh.cells.set_pixels(s, np.array([[int(v, 16) if v != "." else 0 for v in r] for r in YEN.split()], np.uint8))
    return sh.files()


TINY = {"R": "110 101 110 101 101", "E": "111 100 110 100 111", "M": "1001 1111 1111 1001 1001", "O": "111 101 101 101 111", "D": "110 101 101 101 110",
        "L": "100 100 100 100 111", "P": "111 101 111 100 100", "A": "111 101 111 101 101", "Y": "101 101 111 010 010"}


def tiny(text):
    parts = []
    for c in text:
        parts += [np.array([[v == "1" for v in r] for r in TINY[c].split()]), np.zeros((5, 1), bool)]
    return np.hstack(parts[:-1])


def home():
    """white words with a blue rim on the round buttons"""
    t, sh = texts(), Sheet("gui_cell_mainmenu01")
    rgb = sh.colours(2)
    for no, k in zip(range(88, 93), (2, 8, 14, 20, 26)):
        parts = [s for s in sh.cells.cells[k] if s["palette"] == 2]
        parts.sort(key=lambda s: s["x"])
        text = t[no]
        g = best_gap(text, 44)
        cover = lettering.draw(text, (16, 48), (48 - lettering.width(text, gap=g)) // 2, 11, gap=g, pen=.8, wobble=.2)
        yy, xx = np.mgrid[-2:3, -2:3]
        rim = np.zeros((20, 52), bool)
        for y, x in np.argwhere(cover > .45):
            rim[y:y + 5, x:x + 5] |= yy ** 2 + xx ** 2 <= 5
        p = np.where(rim[2:18, 2:50], 6, 0).astype(np.uint8)
        q = lettering.shades(cover, rgb, rgb[10], rgb[6], (7, 8, 9, 10), 6)
        p[q != 6] = q[q != 6]
        sh.paint(parts, p)
    # the same word on the cover of the book, slanted
    cover, page = sh.cells.cells[12][3], sh.cells.cells[12][2]          # 8 and 32 pixels wide
    p = np.hstack([sh.cells.pixels(cover), sh.cells.pixels(page)])
    old = p.copy()
    for y, a, b in ((2, 9, 26), (3, 10, 28), (4, 10, 28), (5, 10, 28), (6, 9, 27), (7, 9, 28), (8, 8, 27), (9, 7, 27), (10, 7, 27), (11, 13, 26)):
        p[y, a:b][np.isin(old[y, a:b], (2, 4))] = 5
    ink = lettering.draw(t[89], (32, 40), 9, 8.6, size=.72, sx=.83, gap=2, pen=.5, slope=.12, wobble=0)
    q = lettering.shades(ink, rgb, rgb[2], rgb[5], (2, 4), 0)
    p[q > 0] = q[q > 0]
    sh.cells.set_pixels(cover, p[:, :8])
    sh.cells.set_pixels(page, p[:, 8:])
    return sh.files()


def headings():
    """names above the scenes: bigger letters in the colours of the characters"""
    t, sh = texts(), Sheet("gui_cell_drama01")
    c, rgb = sh.cells.cells, sh.colours(3)
    paper = np.array([250, 240, 225.])
    big = dict(size=1.15, pen=.95, base=12, gap=3)

    def put(cell, tiles, text, room=None, **more):
        parts = sorted((s for s in c[cell] if s["tile"] in tiles), key=lambda s: s["x"])
        pal = sh.colours(parts[0]["palette"])
        allowed = sh.used(parts)
        full = sum(s["w"] for s in parts)
        sh_ = {**big, **more}
        ink = more.pop("ink", None) if "ink" in more else None
        sh_.pop("ink", None)
        sh.paint(parts, line(text, full, pal, allowed, paper, ink=ink, **sh_))

    ampersand = "&"
    pairs = {no: t[no].split(" & ", 1) for no in (95, 96, 97, 98, 99)}
    both = t[100].split(" & ", 1)
    put(3, (120, 128), pairs[95][0])
    put(3, (116,), ampersand)
    put(3, (100, 108), pairs[95][1])
    put(4, (136, 144), pairs[96][1])
    put(5, (152, 160, 168), pairs[97][1])
    put(6, (176, 184, 192), pairs[98][1])
    put(7, (200, 208), pairs[99][1])
    put(8, (216, 224, 232), both[1])
    # Maguro's Video Letter: over all pieces, the owner in his colour, the rest in the other
    parts = sorted((s for s in c[9] if s["palette"] == 3), key=lambda s: s["x"])
    old = [sh.used(parts[:2]), sh.used(parts[3:])]
    first, rest = t[101].split(" ", 1)
    w = lettering.width(first, size=1.15, gap=2)
    a = line(first, 80, rgb, old[0], paper, left=80 - w - 3, **{**big, "gap": 2})
    b = line(rest, 80, rgb, old[1], paper, left=4, **{**big, "gap": 2})
    sh.paint(parts, np.hstack([a, b]))
    where = {s["at"]: -86 + 32 * i - 16 * (i > 2) for i, s in enumerate(parts)}          # close the gaps around the old "no"
    for s in sh.new[9]:
        s["x"] = where.get(s["at"], s["x"])
    # Prologue and Epilogue share their last five letters
    logue = t[93][3:]
    assert t[94][3:] == logue
    end = [s for s in c[1] if s["tile"] in (84, 72)]
    end.sort(key=lambda s: s["x"])
    allowed = sh.used(s for k in (1, 2) for s in c[k] if s["palette"] == 3)
    for k, no in ((1, 93), (2, 94)):
        s = next(s for s in c[k] if s["tile"] in (76, 92))
        w = lettering.width(t[no][:3], size=1.15, gap=3)
        sh.paint([s], line(t[no][:3], 32, rgb, allowed, paper, left=32 - w - 2, **big))
    sh.paint(end, line(logue, 48, rgb, allowed, paper, left=1, **big))
    # Sumomo = Su, mo, mo: the last piece is used twice
    su, mo = (next(s for s in c[11] if s["tile"] == n) for n in (284, 280))
    allowed, pal = sh.used([su, mo]), sh.colours(1)
    for s, text in ((su, "Su"), (mo, "mo")):
        sh.paint([s], line(text, 16, pal, allowed, paper, **{**big, "size": 1.0, "gap": 2}, left=1))
    for s in sh.new[11]:
        if s["palette"] == 1:
            s["x"] = {-28: -21, -8: -8, 12: 6}[s["x"]]
    return sh.files()


def title_screen():
    t, sh = texts(), Sheet("gui_cell_title01", "gui_cell_title01")
    parts = sh.cells.cells[1][:3]
    rgb = sh.colours(8)
    style = dict(size=1.6, pen=1.15)
    text, W = t[104], 192
    g = best_gap(text, W - 8, 5, size=1.6)
    cover = lettering.draw(text, (32, W), (W - lettering.width(text, size=1.6, gap=g)) // 2, 20, gap=g, **style)
    yy, xx = np.mgrid[-2:3, -2:3]
    rim = np.zeros((36, W + 4), bool)
    for y, x in np.argwhere(cover > .4):
        rim[y:y + 5, x:x + 5] |= yy ** 2 + xx ** 2 <= 5
    p = np.where(rim[2:34, 2:W + 2], 14, 0).astype(np.uint8)
    q = lettering.shades(cover, rgb, rgb[2], rgb[14], range(1, 14), 14)
    p[q != 14] = q[q != 14]
    sh.paint(parts, p)
    return title_logo(sh)


LOGO = os.path.join(HERE, "..", "assets", "illusia_logo.png")       # 128 x 64, transparent
LOGO_AT, LOGO_SIZE, COPYRIGHT_X = (0, 143), (96, 48), 109                 # places on the bottom screen; the line stood at x 61


def title_logo(sh):
    """the translator's logo, bottom left on the title screen, during the movie (cell 0) and with "Touch the screen!" (cell 1).
    It is painted into the map: the two pieces of 64 x 64 behind it, each two layers = two palettes (10-13, free in this file).
    No new tiles and sprites: a longer tile file runs into the video memory of the screen wipe, and a cell shows at most 32 sprites."""
    from PIL import Image
    X, Y = LOGO_AT
    W, H = LOGO_SIZE
    rgb, cells = sh_title_rgb(), sh.cells.cells
    base = np.zeros((192, 256, 3), float)
    for s in reversed(cells[0][5:]):                                       # the map; the first five are the copyright line
        q = sh.cells.pixels(s)
        base[s["y"] + 96:s["y"] + 96 + s["h"], s["x"] + 128:s["x"] + 128 + s["w"]][q > 0] = rgb[s["palette"] * 16 + q.astype(int)][q > 0]
    im = np.asarray(Image.open(LOGO).convert("RGBa").resize((W, H), Image.LANCZOS)).astype(float)
    base[Y:Y + H, X:X + W] = np.clip(im[..., :3] + base[Y:Y + H, X:X + W] * (1 - im[..., 3:] / 255), 0, 255)
    colours = bytearray(open(os.path.join(DATA, "gui_cell_title01.NCLR"), "rb").read())
    start = len(colours) - 512
    for n, x in enumerate((0, 64)):
        layers = [s for s in cells[0] if (s["x"], s["y"], s["w"]) == (x - 128, 32, 64)]
        small = Image.fromarray(base[128:192, x:x + 64].astype(np.uint8)).quantize(30, Image.Quantize.MEDIANCUT, kmeans=12, dither=Image.Dither.NONE)
        pal, q = np.array(small.getpalette()[:90], int).reshape(-1, 3), np.asarray(small).astype(int)
        for k, s in enumerate(layers):
            palette = 10 + 2 * n + k
            sh.cells.set_pixels(s, np.where((q >= 15 * k) & (q < 15 * k + 15), q - 15 * k + 1, 0).astype(np.uint8))
            for i, c in enumerate(np.minimum((pal[15 * k:15 * k + 15] + 4) // 8, 31)):
                struct.pack_into("<H", colours, start + 2 * (16 * palette + i + 1), int(c[0] | c[1] << 5 | c[2] << 10))
            for cell in sh.new[:2]:
                for t in cell:
                    if t["tile"] == s["tile"]:
                        t["palette"] = palette
    for cell in sh.new[:2]:
        for s in cell:
            if s["y"] == 80 and s["palette"] == 8:
                s["x"] += COPYRIGHT_X - 61
    return {**sh.files(), "gui_cell_title01.NCLR": bytes(colours)}


def sh_title_rgb():
    return nitro2d.Palette(os.path.join(DATA, "gui_cell_title01.NCLR")).rgb.astype(int)


# photo mode: texture gui_01, (left, top, right, bottom) of every piece
PHOTO = {106: (173, 76, 201, 90), 107: (187, 0, 216, 14), 108: (185, 29, 214, 43), 109: (172, 64, 216, 76), 110: (139, 29, 184, 42)}


def photo():
    t, tex = texts(), ftx.Textures(os.path.join(DATA, "gui_01.ftx"))
    rgb, p = tex.pictures[0]
    rgb, old = rgb.astype(int), p.copy()
    ground = np.array([110, 85, 70.])

    def put(text, box, dark=False, **style):
        x0, y0, x1, y1 = box
        n = np.bincount(old[y0:y1, x0:x1].ravel(), minlength=16)
        allowed = [i for i in range(1, 16) if n[i] >= 3]
        p[y0:y1, x0:x1] = 0
        if not text:
            return
        # dark letters have a light edge, light ones a brown edge
        if dark:
            style = {"pen": .5, "wobble": 0, **style}
        style = {"base": min(y1 - y0 - 3, 11), "gap": 2, "pen": .62, **style}
        base = style.pop("base")
        p[y0:y1, x0:x1] = line(text, x1 - x0, rgb, allowed, np.array([255, 231, 173.]) if dark else ground, rows=y1 - y0, base=base, ink=1 if dark else 12, **style)

    for no, box in PHOTO.items():
        w = lettering.width(t[no])                                         # next to their button: L, cross, Y left; R, X right
        put(t[no], box, left=box[2] - box[0] - w - 2 if no in (108, 110) else 1)
    left = t[111].replace("...", "").strip().capitalize()
    put(left, (168, 106, 186, 117), base=9, size=.84, sx=.8, gap=1, wobble=0)
    put("", (205, 16, 216, 27))
    put(t[112], (146, 0, 186, 15), True)
    put(t[112], (139, 42, 174, 53), True, base=8, size=.84, left=1)
    put(t[113], (104, 118, 145, 128), True, base=8, size=.84, left=39 - lettering.width(t[113], size=.84))
    half = lambda s, k: (s[:k], s[k:])
    a, b = half(t[114], 4)
    put(a, (146, 16, 187, 25), True, base=7.4, size=.84, slope=.05, left=41 - lettering.width(a, size=.84))
    put(b, (107, 74, 148, 87), True, base=8, size=.84, slope=.05, left=0)
    if " " in t[115]:
        a, b = t[115].split(" ")
        put(a, (0, 107, 48, 120), True, base=10, slope=.07)
        put(b, (129, 92, 167, 105), True, base=9.7, slope=.07)
    else:                                                                  # one word across the joint of the two pieces
        a, b = half(t[115], 3)
        put(a, (0, 107, 48, 120), True, base=8.4, size=.84, slope=.05, left=45 - lettering.width(a, size=.84))      # the pieces overlap by 3 pixels
        put(b, (129, 92, 167, 105), True, base=7, size=.84, slope=.05, left=0)
    return {"gui_01.ftx": tex.build()}


# plain letters one pixel thick, 7 rows and 2 below the line, as small as the Japanese field titles
SMALL = {
    "G": ".###. #...# #.... #..## #...# #...# .###.", "B": "####. #...# #...# ####. #...# #...# ####.", "D": "####. #...# #...# #...# #...# #...# ####.",
    "S": ".###. #...# #.... .###. ....# #...# .###.", "A": "..#.. .#.#. .#.#. #...# ##### #...# #...#",
    "a": ".... .... .##. ...# .### #..# .###", "c": ".... .... .##. #..# #... #..# .##.", "d": "...# ...# .### #..# #..# #..# .###", "e": ".... .... .##. #..# #### #... .###",
    "h": "#... #... ###. #..# #..# #..# #..#", "i": "# . # # # # #", "m": "..... ..... ####. #.#.# #.#.# #.#.# #.#.#", "n": ".... .... ###. #..# #..# #..# #..#",
    "o": ".... .... .##. #..# #..# #..# .##.", "r": "... ... #.# ##. #.. #.. #..", "t": ".#. .#. ### .#. .#. .#. ..#", "u": ".... .... #..# #..# #..# #..# .###",
    "y": ".... .... #..# #..# #..# #..# .### ...# .##.", " ": ".. .. .. .. .. .. ..",
}


def small(text, colour):
    """9 rows of colour numbers"""
    parts = []
    for c in text:
        g = np.array([[v == "#" for v in r] for r in SMALL[c].split()])
        parts += [np.vstack([g, np.zeros((9 - len(g), g.shape[1]), bool)]), np.zeros((9, 1), bool)]
    return np.where(np.hstack(parts[:-1]), colour, 0).astype(np.uint8)


FIELD = {82: -65, 83: 61, 86: -65, 87: 61}                                  # middle of the four fields


def profile(files):
    """gui_cell_panel01 (already changed by keyboard()): titles under the fields"""
    t, sh = texts(), Sheet("gui_cell_panel01")
    sh.tiles.data[:] = files["gui_cell_panel01.NCGR"]
    sh.cells.data[:] = files["gui_cell_panel01.NCER"]
    sh.free = list(range(FREE + 16, FREE + 160, 4))                    # kana page
    c, rgb = sh.cells.cells, sh.colours(0)
    ground = np.array([255, 247, 206.])
    for no, k, tiles in ((82, 4, (768,)), (83, 4, (760, 752)), (86, 5, (788, 796)), (87, 5, (776, 784))):
        old = [s for s in c[k] if s["tile"] in tiles and s["y"] == -3]
        word = small(t[no], 6)
        room = -(-word.shape[1] // 16) * 16
        p = np.zeros((16, room), np.uint8)
        p[:9, :word.shape[1]] = word
        made = sh.fields(p, FIELD[no] - word.shape[1] // 2, -3, old[0])
        gone = {s["at"] for s in old}
        sh.new[k] = made + [s for s in sh.new[k] if s["at"] not in gone]
    month, day = (next(s for s in c[4] if s["y"] == -17 and s["x"] == x) for x in (49, 96))
    sh.new[4] = [s for s in sh.new[4] if s["at"] not in (month["at"], day["at"])]
    slash = np.zeros((16, 16), np.uint8)
    for y, x in enumerate((5, 5, 4, 4, 3, 3, 2, 2, 1)):                  # as tall as the numbers
        slash[2 + y, x] = 6
    sh.new[4] += sh.fields(slash, 49, -22, month)                       # level with the numbers
    return sh.files()


def changed():
    """{file name: new content} of all changed pictures"""
    keys = keyboard()
    return {**profile(keys), **parts01(), **home(), **headings(), **title_screen(), **photo()}


if __name__ == "__main__":
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp:                         # draw from the finished files
        for name, d in keyboard().items():
            open(os.path.join(tmp, name), "wb").write(d)
        t = nitro2d.Tiles(os.path.join(tmp, "gui_cell_panel01.NCGR"))
        c = nitro2d.Cells(os.path.join(tmp, "gui_cell_panel01.NCER"), t)
        p = nitro2d.Palette(os.path.join(DATA, "gui_cell01a.NCLR"))
        im = np.vstack([c.draw(2, p, (250, 240, 225)), np.full((6, 224, 3), 255, np.uint8), c.draw(3, p, (250, 240, 225))])
        Image.fromarray(im).resize((im.shape[1] * 4, im.shape[0] * 4), 0).save(sys.argv[1])
