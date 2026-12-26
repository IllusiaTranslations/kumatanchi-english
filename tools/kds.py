#!/usr/bin/env python3
"""Kumatanchi event scripts (.kds): read, rebuild, dump.

  python tools/kds.py check                 parse and rebuild all 422 files, compare with the originals
  python tools/kds.py dump  out.tsv         every line in order: File, Line, Kind, Speaker, Japanese

Layout: "KDSB", u32 0, u32 commands, u32 texts; commands of 4 bytes; then the texts, Shift-JIS, zero-terminated, 0A = new line.
A command is u8 (low half: 0 = run together with the next, high half: 1/2 = which of two characters), u8 code, s16 value.
Texts are used up strictly in order by the codes in TEXT, one per command; more lines = more commands (split_line). Length is free (the game
builds its pointer table when it loads the file: ARM9 02019358; interpreter 020263F4 and 02026C98).
"""
import csv, glob, os, struct, sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Dump", "files", "data")
TEXT = {0x09: "say", 0x0F: "say (balloon 0F)", 0x10: "say (balloon 10)", 0x15: "title", 0x16: "variant"}
CAST = 0x06                     # value = character that takes the place 1 or 2


def parse(d):
    magic, zero, n, count = struct.unpack_from("<4s3I", d)
    if magic != b"KDSB" or zero:
        raise ValueError("not a KDSB file")
    at = 16 + 4 * n
    texts = d[at:].split(b"\0")
    if texts.pop() or len(texts) != count:
        raise ValueError("number of texts does not match the header")
    commands = [struct.unpack_from("<BBh", d, 16 + 4 * i) for i in range(n)]
    if sum(c in TEXT for _, c, _ in commands) != count:
        raise ValueError("commands use a different number of texts")
    return commands, texts


def build(commands, texts):
    if any(b"\0" in t for t in texts):
        raise ValueError("zero byte inside a text")
    return (struct.pack("<4s3I", b"KDSB", 0, len(commands), len(texts)) + b"".join(struct.pack("<BBh", *c) for c in commands)
            + b"".join(t + b"\0" for t in texts))


def lines(commands, texts):
    """[(kind, character number or None, text)]"""
    cast, out, it = {}, [], iter(texts)
    for a, c, v in commands:
        if c == CAST:
            cast[a >> 4] = v
        if c in TEXT:
            out.append((TEXT[c], None if c == 0x15 else cast.get(a >> 4), next(it).decode("cp932")))
    return out


def split_line(commands, texts, line, parts):
    """show text number `line` as several balloons one after another: repeats its command. -> new commands, texts"""
    uses = [i for i, (_, c, _) in enumerate(commands) if c in TEXT]
    at = uses[line]
    if commands[at][1] not in (0x09, 0x0F, 0x10):
        raise ValueError(f"line {line} is a {TEXT[commands[at][1]]}: only spoken lines can be split")
    return (commands[:at] + [commands[at]] * len(parts) + commands[at + 1:], texts[:line] + list(parts) + texts[line + 1:])


def files():
    return sorted(glob.glob(os.path.join(DATA, "*.kds")))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    total, rows = 0, []
    for f in files():
        d = open(f, "rb").read()
        commands, texts = parse(d)
        again = [t.decode("cp932").encode("cp932") for t in texts]
        if build(commands, again) != d:
            sys.exit(f"{f}: rebuilt file differs")
        total += len(texts)
        rows += [(os.path.basename(f)[:-4], i, k, "" if s is None else s, t.replace("\n", "\\n")) for i, (k, s, t) in enumerate(lines(commands, texts))]
    print(f"{len(files())} files, {total} texts: rebuilt byte-identical")
    if sys.argv[1] == "dump":
        with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter="\t")
            w.writerow(("File", "Line", "Kind", "Speaker", "Japanese"))
            w.writerows(rows)
        print(sys.argv[2])


if __name__ == "__main__":
    main()
