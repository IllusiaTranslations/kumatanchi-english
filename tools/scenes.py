#!/usr/bin/env python3
"""Story scenes (.kds) and their translation, translation/scenes.tsv.

  python tools/scenes.py dump out.tsv        Key (file:line), Kind, Speaker, Japanese, English, Note; refuses to overwrite
  python tools/scenes.py problems in.tsv     lines that do not fit

English: no line breaks needed, the build wraps ("\\n" forces one). [next] = go on in a further balloon of the same speaker.
Titles also stand in the scene list of the extras menu, which is narrower: at most 130 pixels.
"""
import csv, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import engine, font, kds

CAST = {0: "Kuma-tan", 1: "Rabi-tan", 2: "Neko-kun", 3: "Tora-oneesan", 4: "Ushi-oneesan", 5: "Saru-jii", 6: "Maguro", 7: "Chibi & Chobi",
        8: "Director", 9: "Sumomo", 17: "Kuma-tan"}
NEXT = "[next]"


def name(path):
    return os.path.basename(path)[4:-4]                    # eve_prol_a01.kds -> prol_a01


def rows():
    """[(key, kind, speaker, box, Japanese)] of all scenes"""
    out = []
    for f in kds.files():
        commands, texts = kds.parse(open(f, "rb").read())
        for i, (kind, who, jp) in enumerate(kds.lines(commands, texts)):
            box = "list" if kind == "title" else "shop" if name(f).startswith("sumo") else "drama"
            out.append((f"{name(f)}:{i}", kind.split(" (")[0], CAST.get(who, "" if who is None else f"? {who}"), box, jp))
    return out


def wrap(text, box, widths):
    """rows of about equal length; texts with their own line breaks stay as they are"""
    room, _ = engine.BOXES[box]
    size = lambda t: sum(widths.get(c, engine.CELL) for c in t.replace("¥", "\\").replace("%1", "")) + t.count("%1") * engine.NAME_PIXELS
    if "\n" in text or size(text) <= room:
        return text
    words, best = text.split(" "), None

    def fill(limit):
        lines = [words[0]]
        for w in words[1:]:
            if size(lines[-1] + " " + w) <= limit:
                lines[-1] += " " + w
            else:
                lines.append(w)
        return lines
    count = len(fill(room))
    for limit in range(room, 20, -4):                       # smallest width that needs no further row
        lines = fill(limit)
        if len(lines) > count or max(map(size, lines)) > room:
            break
        best = lines
    return "\n".join(best or fill(room))


def load(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["Key"]: r["English"].replace("\\n", "\n") for r in csv.DictReader(f, delimiter="\t") if r["English"]}


def parts(text, box, widths):
    return [wrap(p.strip(" "), box, widths) for p in text.split(NEXT)]


def problems(english):
    w, out = font.widths(), []
    for key, kind, _, box, _ in rows():
        if key in english:
            p = parts(english[key], box, w)
            if len(p) > 1 and kind != "say":
                out.append((key, f"a {kind} cannot have several balloons"))
            out += [(key, x) for t in p for x in engine.problems(t, box, w)]
    return out


def titles(english):
    """{Japanese title: English} for the scene list in the program"""
    return {jp.strip(): english[key] for key, kind, _, _, jp in rows() if kind == "title" and key in english}


def build(english):
    """{file name: content} of the scenes with English lines"""
    w, out, boxes = font.widths(), {}, {k: b for k, _, _, b, _ in rows()}
    unknown = set(english) - set(boxes)
    if unknown:
        raise ValueError(f"unknown keys: {sorted(unknown)[:5]}")
    for f in kds.files():
        mine = sorted((int(k.split(":")[1]), t) for k, t in english.items() if k.split(":")[0] == name(f))
        if not mine:
            continue
        commands, texts = kds.parse(open(f, "rb").read())
        for i, t in reversed(mine):                         # from the end, so the numbers of the others stay right
            p = [engine.encode(x) for x in parts(t, boxes[f"{name(f)}:{i}"], w)]
            if len(p) > 1:
                commands, texts = kds.split_line(commands, texts, i, p)
            else:
                texts[i] = p[0]
        out[os.path.basename(f)] = kds.build(commands, texts)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if sys.argv[1] == "dump":
        if os.path.exists(sys.argv[2]):
            sys.exit(f"{sys.argv[2]} exists: not overwritten")
        with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\r\n")
            w.writerow(("Key", "Kind", "Speaker", "Japanese", "English", "Note"))
            r = rows()
            w.writerows((k, kind, who, jp.replace("\n", "\\n"), "", "") for k, kind, who, _, jp in r)
        print(len(r), "lines")
    elif sys.argv[1] == "problems":
        for p in problems(load(sys.argv[2])):
            print(*p)
