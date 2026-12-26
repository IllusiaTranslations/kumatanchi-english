#!/usr/bin/env python3
"""First step: unpack your own copy of the game and put the Japanese next to the English.

  python setup.py "Kumatanchi (Japan).nds"

Makes Dump/ (the unpacked game) and reference/scenes.tsv, reference/program.tsv (Japanese and English side by side, for reading;
the build uses the files in translation/). Both folders stay on your computer: git ignores them.
Run it again after editing to renew the reference files.
"""
import csv, hashlib, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SHA1 = "755403d52a04f7cc41f01d48c3be3a8bec7ce0ad"
DUMP = os.path.join(HERE, "Dump")


def reference(name, japanese):
    with open(os.path.join(HERE, "translation", name), encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    fields = list(rows[0])
    fields.insert(fields.index("English"), "Japanese")
    os.makedirs(os.path.join(HERE, "reference"), exist_ok=True)
    with open(os.path.join(HERE, "reference", name), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fields, delimiter="\t", lineterminator="\r\n")
        w.writeheader()
        w.writerows({**r, "Japanese": japanese[r["Key"]].replace("\n", "\\n")} for r in rows)
    print(f"reference/{name}: {len(rows)} lines")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    if not os.path.exists(os.path.join(DUMP, "rom.json")):
        with open(sys.argv[1], "rb") as f:
            if hashlib.sha1(f.read()).hexdigest() != SHA1:
                sys.exit(f"This is not the original Japanese ROM (its SHA-1 must be {SHA1}).")
        subprocess.run([sys.executable, os.path.join(HERE, "tools", "nds_rom.py"), "extract", sys.argv[1], DUMP], check=True)
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import engine, program, scenes
    reference("scenes.tsv", {key: jp for key, _, _, _, jp in scenes.rows()})
    with open(engine.ARM9, "rb") as f:
        reference("program.tsv", {key: jp for key, _, _, _, jp, _ in program.rows(f.read())})
    print("Ready. Next: python tools/build.py english.nds")


if __name__ == "__main__":
    main()
