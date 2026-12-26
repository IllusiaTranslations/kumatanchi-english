# Editing the translation

## Setup

You need Python 3.10 or newer and your own copy of the original Japanese ROM (checksums in the [README](README.md)).

```
pip install -r requirements.txt
python setup.py "Kumatanchi (Japan).nds"
```

This unpacks the game to `Dump/` and writes `reference/scenes.tsv` and `reference/program.tsv`, which show the Japanese next to the English. Both folders are made from the game, so git ignores them. Please never upload them.

## Where the text is

| File | What |
|---|---|
| `translation/scenes.tsv` | All dialogue. Key = scene and line, for example `rabi_a01:5` |
| `translation/program.tsv` | Kuma-tan's thoughts, lessons, shows, items, menus, messages |
| `pictures.tsv` | Words drawn as pictures (buttons, labels). Change the *English* column |
| `glossary.tsv` | Names and recurring words |

The tables are tab-separated UTF-8 text. Edit the **English** column only. Be careful with spreadsheet programs: they like to turn keys such as `09E020` into numbers. Import every column as text, or use a text editor.

Then build and play:

```
python tools/build.py english.nds
python tools/build.py test.nds --all-scenes      (for testing: every scene is listed in the Keepsake Chest)
```

Lines that are too long are listed as `DOES NOT FIT`.

## Rules for the text

- `\n` = line break. Dialogue in `scenes.tsv` is wrapped automatically; in `program.tsv` set the breaks yourself.
- `[next]` in `scenes.tsv` = go on in another balloon of the same speaker. Better than cutting a line short. Not possible in titles and in lines of the kind *variant*.
- `%1` = the player's name. Only the first one in a text is replaced.
- `■` is drawn as a paw print. `♪` and `¥` work, too. There is no `@ ^ { | }`.

| Where | Width in pixels | Rows |
|---|---|---|
| Dialogue, thoughts, lessons | 195 | 2 |
| Sumomo's balloon in the shop | 117 | 3 |
| Visitors at the show | 156 | 1 |
| Signs | 195 | 3 |
| Item descriptions | 184 | 3 |
| Names in lists, scene titles | 130, at most 20 letters | 1 |

A letter is about 6 pixels wide on average. No text may be longer than 99 bytes.

## Style of this translation

- American English.
- Honorifics only for the animals: Kuma-tan, Rabi-tan, Neko-kun, Tora-oneesan, Ushi-oneesan, Saru-jii.
- Kuma-tan often ends a sentence with "kuma". It is kept in about two of three lines that have it in Japanese.
- Rabi-tan speaks haughtily and without contractions. Neko-kun is casual and says "nya" when excited. Tora-oneesan says "hon" and "y'know". Ushi-oneesan works "moo" into words. Saru-jii is pompous.

## The tools

| Script | What |
|---|---|
| `tools/build.py` | Builds the ROM from everything below |
| `tools/kds.py`, `tools/scenes.py` | Scene files and their translation |
| `tools/program.py` | Texts inside the program |
| `tools/engine.py` | Small program changes: letter widths, balloon sizes, name screen |
| `tools/font.py` | The English font |
| `tools/pictures.py`, `tools/lettering.py`, `tools/ftx.py` | Redrawn buttons and labels, title logo |
| `tools/nds_rom.py`, `tools/nitro2d.py`, `tools/nftr.py`, `tools/arm_tool.py` | General Nintendo DS formats |

Two traps for anyone changing pictures: the game shows at most 32 sprites of one cell, and a `.NCGR` tile file must not become longer than the original, or it corrupts the screen transitions.
