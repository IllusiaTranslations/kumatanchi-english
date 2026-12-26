<div align="center">

<img src="images/logo.png" alt="Kumatanchi" width="520">

# Kumatanchi – English Translation

**A complete English fan translation of Vanillaware's bear-raising game for the Nintendo DS**

by **Illusia Translations**

[**⬇ Download the patch**](https://github.com/IllusiaTranslations/kumatanchi-english/releases/latest) · [How to apply it](#how-to-apply-the-patch) · [Edit the translation](EDITING.md)

<img src="images/title.png" alt="Title screen" width="256">

</div>

> [!IMPORTANT]
> **This is a machine translation, made with extensive use of AI.** AI was used for the text, the redrawn graphics and the tools. There may be mistranslations, awkward lines or bugs that nobody has noticed yet. **We would appreciate any corrections or bug reports:** please [open an issue](https://github.com/IllusiaTranslations/kumatanchi-english/issues), with a screenshot if you can.

## About the game

Rundown Zoo has to close for two weeks of renovation, so its bear **Kuma-tan** moves in at Lively Zoo, and you are her new keeper. Feed her, decorate her room, teach her acts for the Kuma-tan Show, take photos and sell them at the gift shop. The game follows the clock of your DS, so there is always something going on.

くまたんち (*Kumatanchi*, "Kuma-tan's place") was developed by Vanillaware and published by dimple entertainment in Japan in 2008.

<div align="center">

| | | |
|:---:|:---:|:---:|
| <img src="images/home.png" alt="Home screen" width="230"> | <img src="images/lesson.png" alt="A lesson with Tora-oneesan" width="230"> | <img src="images/show.png" alt="The Kuma-tan Show" width="230"> |
| Life at Lively Zoo | Lessons with a helping paw | The Kuma-tan Show |

</div>

## Meet the neighbors

<div align="center">

| | | |
|:---:|:---:|:---:|
| <img src="images/rabi-tan.png" alt="Rabi-tan" width="230"> | <img src="images/tora-oneesan.png" alt="Tora-oneesan" width="230"> | <img src="images/ushi-oneesan.png" alt="Ushi-oneesan" width="230"> |
| **Rabi-tan**<br>a very refined rabbit | **Tora-oneesan**<br>a tiger who loves comedy | **Ushi-oneesan**<br>a cow from Planet Moo-Moo |

</div>

There are also Neko-kun, a stray cat and hopeless poet; Saru-jii, an old monkey who can't be trusted near the laundry; Sumomo from the gift shop; and Kuma-tan's old keeper Maguro, who sends video letters.

## What is translated

- ✅ All story scenes, video letters, tutorials and endings
- ✅ Kuma-tan's thoughts, the lessons and the Kuma-tan Show
- ✅ Menus, items, messages and signs
- ✅ Buttons and labels, redrawn in the style of the originals
- ✅ New English font, with speech balloons that fit it
- ✅ Name screen with English letters

Left in Japanese on purpose: the title logo, the opening movie, signs and posters in the artwork, and the credits.

<div align="center">
<img src="images/shop.png" alt="The gift shop" width="256">
</div>

## How to apply the patch

You need your own copy of the original Japanese game. No game files are included here.

1. Download the zip from the [**Releases**](https://github.com/IllusiaTranslations/kumatanchi-english/releases/latest) page and unpack it.
2. Open an xdelta patcher, such as Delta Patcher (Windows) or Rom Patcher JS (in the browser).
3. Choose your original ROM and `Kumatanchi (English v1.0).xdelta`, apply, and save the result as a new file.

| | Original ROM | After patching (v1.0) |
|---|---|---|
| **Size** | 67,108,864 bytes | 67,108,864 bytes |
| **CRC32** | `08678139` | `B3475D28` |
| **SHA-1** | `755403d52a04f7cc41f01d48c3be3a8bec7ce0ad` | `427862c36a46c7a579a5d28fa6a99344abb692ee` |

> [!NOTE]
> The patch was tested in emulators (BizHawk and melonDS), not yet on a real Nintendo DS, and it has not been played from start to finish.

## Edit the translation yourself

All the English text is in this repository as plain tables, and the tools build a finished ROM from your own copy of the game:

```
pip install -r requirements.txt
python setup.py "Kumatanchi (Japan).nds"
python tools/build.py english.nds
```

[EDITING.md](EDITING.md) explains where everything is and how long a line may be.

## License

The tools (`setup.py` and the scripts in `tools/`) are free to use, change and share under the [MIT License](LICENSE). It does not cover the game, its story, characters, logo and artwork, or the Illusia Translations logo.

## Legal

This is an unofficial fan project, not affiliated with or endorsed by Vanillaware or dimple entertainment. The game, its characters, its logo and the artwork in the screenshots belong to their owners. Please don't sell the patch, and don't share patched ROMs.
