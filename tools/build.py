#!/usr/bin/env python3
"""Build the changed ROM: dump + program patches + English font + changed pictures [+ edited files].

  python tools/build.py out.nds [--edits folder] [--texts file.tsv] [--all-scenes]     folder laid out like Dump (files/data/x.kds, ...); system/arm9.bin
                                                                in it is patched as well
"""
import argparse, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import engine, font, nds_rom, pictures, program, scenes

DUMP = os.path.join(HERE, "..", "Dump")


PROGRAM = os.path.join(HERE, "..", "translation", "program.tsv")
SCENES = os.path.join(HERE, "..", "translation", "scenes.tsv")


def build(out, edits=None, texts=PROGRAM, story=SCENES, all_scenes=False, swap=None):
    """swap = {scene: scene to put in its place}, only for test ROMs"""
    with tempfile.TemporaryDirectory() as tmp:
        lines = scenes.load(story) if story and os.path.exists(story) else {}
        for p in scenes.problems(lines):
            print("DOES NOT FIT:", *p)
        def put(path, data):
            full = os.path.join(tmp, *path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as f:
                f.write(data)
        made = scenes.build(lines)
        for name, data in made.items():
            put("files/data/" + name, data)
        for name, other in (swap or {}).items():
            put(f"files/data/eve_{name}.kds", made[f"eve_{other}.kds"])
        for dp, _, names in os.walk(edits) if edits else []:
            for n in names:
                full = os.path.join(dp, n)
                put(os.path.relpath(full, edits).replace(os.sep, "/"), open(full, "rb").read())
        arm9 = os.path.join(tmp, "system", "arm9.bin")
        d = open(arm9 if os.path.exists(arm9) else engine.ARM9, "rb").read()
        if not os.path.exists(arm9) and texts and os.path.exists(texts):
            english = program.same_titles(d, program.load(texts), scenes.titles(lines))
            for p in program.problems(d, english):
                print("DOES NOT FIT:", *p)
            d, free = program.translate(d, english)
            print(f"{len(lines)} scene lines, {len(english)} program texts" + (f", {free} bytes free" if free else ", all in their old places"))
        put("system/arm9.bin", engine.patch(d, all_scenes))
        put("files/data/kumafont.nftr", font.build())
        for name, data in pictures.changed().items():
            put("files/data/" + name, data)
        nds_rom.build(DUMP, out, tmp, True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--edits")
    ap.add_argument("--texts", default=PROGRAM, help="program texts (default translation/program.tsv)")
    ap.add_argument("--all-scenes", action="store_true", help="for testing: the extras menu lists every scene, seen or not")
    a = ap.parse_args()
    build(a.out, a.edits, a.texts, all_scenes=a.all_scenes)
