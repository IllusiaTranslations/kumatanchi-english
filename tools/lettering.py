"""Hand-drawn English letters in the style of the game's buttons: every letter is a few pen strokes, drawn with a thin round pen and the game's own shades.

  python tools/lettering.py preview.png

Strokes: numbers are pixels at the size of a button label (capitals 10 rows: 0..9, small letters 0..6, below the line to -3), 0 = middle of a pixel.
A stroke starting with "~" is a curve through its points, others are straight.
"""
import random, sys

import numpy as np

GLYPHS = {
    " ": (1, ""),
    "A": (6, "0,0 3,9 6,0|1,3 5,3"),
    "B": (5, "0,0 0,9|~-1,9 3,9 4.5,7.4 3,5 0,5|~0,5 3.4,5 5,2.6 3.4,0 -1,0"),
    "C": (5, "~5,7.6 3.4,9 1.2,8.4 0,4.5 1.2,.6 3.4,0 5,1.4"),
    "D": (5, "0,0 0,9|~-1,9 2.4,9 5,7 5,2.4 2.4,0 -1,0"),
    "E": (5, "0,0 0,9|-1,9 5,9|0,5 4,5|-1,0 5,0"),
    "F": (5, "0,0 0,9|-1,9 5,9|0,5 4,5"),
    "G": (5, "~5,7.6 3.4,9 1.2,8.4 0,4.5 1.2,.6 3.2,0 5,1.6|3,4 5,4 5,0"),
    "H": (5, "0,0 0,9|5,-1 4.6,9|-.4,5 5,4.6"),
    "I": (2, "1,0 1,9|0,9 2,9|0,0 2,0"),
    "J": (4, "~4,9 4,2.4 2.4,0 .6,.4 0,2"),
    "K": (5, "0,0 0,9|5,9 0,4 5,0"),
    "L": (4, "0,9 0,0 4,0"),
    "M": (6, "0,0 .4,9 3,3.6 5.6,9 6,-1"),
    "N": (5, "0,0 0,9 5,0 5,9"),
    "O": (6, "~3,9 .8,7.8 0,4.5 .8,1.2 3,0 5.2,1.2 6,4.5 5.2,7.8 3,9"),
    "P": (5, "0,0 0,9|~-1,9 3,9 5,6.8 3,4 0,4"),
    "R": (5, "0,0 0,9|~-1,9 3,9 5,6.8 3,4.4 0,4.4|2,4.4 5,0"),
    "S": (5, "~5,7.8 3.6,9 1.2,8.8 .2,7 1.4,5.2 3.8,4.2 5,2.4 3.6,.2 1.2,0 0,1.4"),
    "T": (6, "3,0 3,9|0,9 6,9"),
    "U": (5, "~0,9 0,2.4 2.5,0 5,2.4 5,9"),
    "V": (6, "0,9 3,0 6,9"),
    "W": (8, "0,9 2,0 4,7 6,0 8,9"),
    "Y": (6, "0,9 3,4.4 6,9|3,4.4 3,0"),
    "a": (4, "~4,5 2.4,6 .4,4.8 .2,1.2 1.8,0 4,1.6|4,6 4,0"),
    "b": (4, "0,9 0,0|~0,4.4 2.2,6 4,4.4 4,1.6 2.2,0 0,1.4"),
    "c": (4, "~4,5 2.2,6 .2,4.6 .2,1.4 2.2,0 4,1"),
    "d": (4, "4,9 4,0|~4,4.6 2,6 .2,4.6 .2,1.4 2,0 4,1.6"),
    "e": (4, "~0,3 4,3 3.8,5 2.2,6 .4,5 0,3 .4,1 2.2,0 4,.8"),
    "f": (3, "~3,9 1.6,8.8 1,7 1,0|0,6 3,6"),
    "g": (4, "~4,4.8 2,6 .2,4.6 .2,1.8 2,.6 4,2|~4,6 4,-1 3,-3 .4,-2.6"),
    "h": (4, "0,9 0,0|~0,4 2.2,6 4,4.6 4,0"),
    "i": (0, "0,6 0,0|0,8.6 0,9"),
    "j": (1, "~1,6 1,-1 .4,-3 -1,-2.8|1,8.6 1,9"),
    "k": (4, "0,9 0,0|3.6,6 0,2.4|1.2,3.4 4,0"),
    "l": (0, "0,9 0,0"),
    "m": (6, "0,6 0,0|~0,4.6 1.6,6 3,4.6 3,0|~3,4.6 4.6,6 6,4.6 6,0"),
    "n": (4, "0,6 0,0|~0,4.4 2.2,6 4,4.6 4,0"),
    "o": (4, "~2,6 .2,4.8 .2,1.2 2,0 3.8,1.2 3.8,4.8 2,6"),
    "p": (4, "0,6 0,-3|~0,4.6 2.2,6 4,4.4 4,1.6 2.2,0 0,1.4"),
    "r": (2, "0,6 0,0|~0,4 1,5.8 2.4,5.9"),
    "s": (4, "~3.8,5.4 2,6 .3,4.9 2,3.2 3.8,1.5 2.2,0 0,.6"),
    "t": (3, "~1,9 1,1.4 2,0 3,.4|0,6 3,6"),
    "u": (4, "~0,6 0,1.4 1.8,0 4,1.8|4,6 4,0"),
    "v": (4, "0,6 2,0 4,6"),
    "w": (6, "0,6 1.5,0 3,5 4.5,0 6,6"),
    "x": (4, "0,6 4,0|4,6 0,0"),
    "y": (4, "0,6 2,.6|4,6 1,-3"),
    "z": (4, "0,6 4,6 0,0 4,0"),
    "!": (0, "0,9 0,3|0,.3 0,0"),
    "-": (3, "0,3.4 3,3.4"),
    "'": (0, "0,9 0,7"),
    "/": (4, "0,-1 4,9"),
    "&": (6, "~6,0 1.6,6.4 2,8.8 3.8,8.4 3.4,6 .2,3 .6,.4 3,0 6,3.6"),
}


def curve(p, steps=10):
    """points on a smooth line through p"""
    q, out = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]), []
    if np.allclose(p[0], p[-1]):
        q[0], q[-1] = p[-2], p[1]
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-1]])


def strokes(ch):
    for s in filter(None, GLYPHS[ch][1].split("|")):
        p = np.array([[float(v) for v in q.split(",")] for q in s.lstrip("~").split()])
        yield curve(p) if s[0] == "~" else p


def width(text, size=1, gap=2, sx=1):
    """pixels from the first to the last stroke"""
    return int(sum(round(GLYPHS[c][0] * size * sx) + gap for c in text) - gap + 1)


def draw(text, shape, x, base, size=1, gap=2, pen=.58, sx=1, slope=0, wobble=.28):
    """how much of every pixel the ink covers (0..1); base = row the letters stand on, slope = rows down per pixel to the right,
    wobble = unsteadiness of the hand in pixels (the same text always looks the same)"""
    h, w = shape
    yy, xx = np.mgrid[:h, :w].astype(float)
    best, x0, hand = np.full(shape, 99.), x, random.Random(text)
    for c in text:
        up, lean = hand.uniform(-wobble, wobble), hand.uniform(-wobble, wobble) / 6
        for p in strokes(c):
            p = p + [hand.uniform(-wobble, wobble) / 2, up] + np.outer(p[:, 1] - 4, [lean, 0])
            q = np.stack([x + p[:, 0] * size * sx, base - p[:, 1] * size], 1)
            q[:, 1] += (q[:, 0] - x0) * slope
            for a, b in zip(q, q[1:]):
                d = b - a
                t = np.clip(((xx - a[0]) * d[0] + (yy - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
                best = np.minimum(best, np.hypot(xx - a[0] - t * d[0], yy - a[1] - t * d[1]))
        x += round(GLYPHS[c][0] * size * sx) + gap
    return np.clip(pen + .5 - best, 0, 1)


def shades(cover, rgb, ink, back, allowed, clear=0):
    """colour numbers: the allowed shade nearest to the mixture of ink and back (both colours); pixels without ink = clear"""
    ink, back = np.asarray(ink, float), np.asarray(back, float)
    table = np.array([rgb[i] for i in allowed] + [back], float)
    want = back + (ink - back) * cover[..., None]
    k = np.abs(table - want[..., None, :]).sum(-1).argmin(-1)
    out = np.array(list(allowed) + [clear], np.uint8)[k]
    out[cover < .12] = clear
    return out


if __name__ == "__main__":
    from PIL import Image
    rows = ["ABCDEFGHIJKLMN", "OPRSTUVWY &-/'!", "abcdefghiklmnop", "rstuvwxyz", "Kuma-tan Show", "Sell Photos", "Furniture Register"]
    im = np.vstack([draw(r, (18, 130), 3, 12) for r in rows])
    im = (np.array([255, 247, 206]) + (np.array([99, 33, 8]) - np.array([255, 247, 206])) * im[..., None]).astype(np.uint8)
    Image.fromarray(im).resize((im.shape[1] * 7, im.shape[0] * 7), 0).save(sys.argv[1])
