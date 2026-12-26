#!/usr/bin/env python3
"""Changes to the program (ARM9) so that one-byte letters work in balloons, titles and thoughts.

  python tools/engine.py          checks every patch against the original program

All font text goes through one class (02027ED4 - 02029760). It already reads one-byte characters, but gives every character the
same 13 pixels, adds them up in a single byte (a line over 255 pixels starts again at 0) and expects text to fill whole 13-pixel cells.
Every patch replaces the listed old code by new code of the same length; two-byte characters keep their 13 pixels.
Text object: +70 text (100 bytes), +6C flags (2 = balloon, 100 = centre, 200 / 400 = fixed balloon of 9 / 15 cells), +DC side (1 = centred),
+E8 / E9 where the text starts, +EA / EB pen, +EE / EF size of the text, +F2 frames per letter.
"""
import hashlib, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import arm_tool

BASE = 0x02000000
ARM9 = os.path.join(HERE, "..", "Dump", "system", "arm9.bin")
CELL, MAX_BYTES = 13, 99          # bytes of one text, line breaks and the inserted player name included
FRAMES_PER_LETTER = 2           # original 3; English needs about twice as many letters

SCREEN = 0x02184CEC            # the text system: +10 -> +C4 font
DEFAULT_NAME, DEFAULT_AT = "Zookeeper", 0x020AECA2      # 10 bytes of room with the final zero
NAME_LETTERS, NAME_BYTES = 10, 12                       # the save file has 12 bytes: at most 6 kana
NAME_PIXELS = 80                # reserved in a row: 6 kana (78) or 10 ordinary letters; a name like MMMMMMMMMM may be cut off
CONSTANTS = {SCREEN: 0x02057F60, DEFAULT_AT: 0x02058D04}
ORIGINAL = {0xCCCCCCCD: 0x0201C048, 0x02095284: 0x0204D7EC, 0x02184CCC: 0x0204D7E8}                      # constants that stand there already
DIGITS, BLANK = (0x02079344, 0x020941B4, 0x020941E0), 0x020942D0
MONEY = (0x020B45EC, 0x020B5F60, 0x020B5F6C, 0x020B5FB4)  # "%dE": number formats, E = yen sign

# old code: listing, or its SHA-1 (then the new code is filled up with nop)
PATCHES = [
    ("measure: width of the letter + 1 for one-byte characters", 0x02028B44, """
        add r0, r0, #1
        adds r4, r4, r0
        ldrbne r0, [sl, #0xec]
        moveq r0, #0
        cmp r5, #0
        add r4, r4, r0
        addeq r5, r5, r3""", """
        cmp r6, #0x100          ; r6 character, r0 cell width, r3 width of this letter, r4 line width, r5 height
        movlo r0, r3
        add r4, r4, #1
        add r4, r4, r0
        cmp r5, #0
        addeq r5, r5, r3
        nop"""),
    ("draw: the same width, not centred in a cell", 0x02028E38, """
        sub r0, r7, r0
        add r0, r0, r0, lsr #31
        add r1, r2, r1
        add r0, r1, r0, asr #1
        subs r2, r0, #1
        movmi r2, #0
        cmp r4, #0xa
        cmpne r4, #0x20""", """
        cmp r4, #0x100          ; r4 character, r7 cell width, r0 width of this letter
        movlo r7, r0
        sub r0, r7, r0
        add r1, r2, r1
        add r0, r1, r0, asr #1
        mov r2, r0              ; was: 1 less, but not below 0, so that the first two letters of a field touched
        nop
        cmp r4, #0x20"""),
    ("place: round the number of cells up", 0x02028BB4, """
        and r1, r1, #0xff
        add r0, r2, r0
        strb r0, [sp]
        ldrb r0, [r7, #0xee]""", """
        add r0, r2, r0
        strb r0, [sp]
        ldrb r0, [r7, #0xee]
        add r0, r0, #12"""),
    ("place: balloon width in cells, centre text in balloons and titles", 0x02028BC8, """
        ldr r1, [r7, #0x6c]
        mov r5, r0
        mov r6, r5
        tst r1, #2
        beq a
        cmp r5, #5
        bge a
        ldr r0, [r7, #0x6c]
        mov r6, #5
        orr r0, r0, #0x100
        str r0, [r7, #0x6c]
        a: ldr r0, [r7, #0x6c]
        tst r0, #0x200
        beq b
        ldr r0, [r7, #0x6c]
        cmp r6, #9
        orr r0, r0, #0x100
        str r0, [r7, #0x6c]
        movlt r6, #9
        b c
        b: tst r0, #0x400
        beq c
        ldr r0, [r7, #0x6c]
        cmp r6, #0xf
        orr r0, r0, #0x100
        str r0, [r7, #0x6c]
        movlt r6, #0xf
        c:""", """
        mov r6, r0
        ldr r3, [r7, #0x6c]
        tst r3, #2
        bne balloon
        ldr r0, [r7, #0xdc]
        cmp r0, #1
        orreq r3, r3, #0x100
        orreq r6, r6, #1
        b fixed
        balloon: orr r3, r3, #0x100
        orr r6, r6, #1          ; balloons have 5, 7, 9, 11, 13 or 15 cells
        cmp r6, #5
        movlt r6, #5
        fixed: tst r3, #0x200
        beq wide
        cmp r6, #9
        movlt r6, #9
        orr r3, r3, #0x100
        b store
        wide: tst r3, #0x400
        beq store
        cmp r6, #0xf
        movlt r6, #0xf
        orr r3, r3, #0x100
        store: str r3, [r7, #0x6c]
        nop
        nop"""),
    ("place: centre by pixels instead of cells", 0x02028CC0, """
        ldr r3, [r7, #0x6c]
        tst r3, #0x100
        beq a
        ldrb r1, [sp, #1]
        sub r0, r6, r5
        mul r0, r1, r0
        add r0, r0, r0, lsr #31
        add r4, r4, r0, asr #1
        a:""", """
        ldr r3, [r7, #0x6c]
        tst r3, #0x100
        beq a
        ldrb r1, [sp, #1]
        mul r0, r6, r1
        ldrb r1, [r7, #0xee]
        sub r0, r0, r1
        add r4, r4, r0, asr #1
        a:"""),
    ("name screen: letters of one byte in the text of the name", 0x02058E5C, """
        strb r6, [r7, #1]
        strb r6, [r7]
        asr r0, r2, #8
        mov r1, r7
        strb r6, [r7, #2]
        strb r0, [sp]
        strb r2, [sp, #1]""", """
        asrs r0, r2, #8         ; r2 character
        mov r1, r7
        addeq r1, r7, #1        ; one byte: the text starts at the second one
        strb r6, [r7, #2]
        strb r0, [sp]
        strb r2, [sp, #1]
        nop"""),
    ("name screen: read a stored name with letters of one byte", 0x02058D50, "LOAD_SHA", """
        cmp r7, #0
        mov r8, #0
        addle sp, sp, #8
        pople {r4, r5, r6, r7, r8, sb, sl, pc}
        sub r4, sp, #4
        add r5, sp, #4
        mov r6, r8
        next: ldrb r1, [sb, r8]
        add r8, r8, #1
        tst r1, #0x80
        ldrbne r0, [sb, r8]
        addne r8, r8, #1
        orrne r1, r0, r1, lsl #8
        strh r1, [sp, #4]
        strb r6, [sp]
        ldr r1, [sl, #4]
        ldr r0, [sl, #8]
        cmp r1, r0
        bhs grow
        mov r0, r1
        add r2, r0, #1
        str r2, [sl, #4]
        ldr r0, [sl]
        ldrh r1, [sp, #4]
        add r0, r0, r2, lsl #1
        strh r1, [r0, #-2]
        b more
        grow: strb r6, [sp, #1]
        and r0, r6, #0xff
        strb r0, [r4]
        ldr r2, [r4]
        mov r0, sl
        mov r1, r5
        bl 0x20591e8
        more: cmp r8, r7
        blt next
        add sp, sp, #8
        pop {r4, r5, r6, r7, r8, sb, sl, pc}"""),
    ("name screen: cursor under letters of any width, OK button off for a blank name", 0x02057DD0, "CURSOR_SHA", f"""
        ldr r0, ={SCREEN:#x}
        ldr r0, [r0, #0x10]
        ldr r6, [r0, #0xc4]     ; font
        ldr r0, [r4, #0x80]     ; keyboard: +7C characters, +80 how many, +94 chosen one
        ldr r7, [r0, #0x7c]
        ldr r8, [r0, #0x80]
        ldrsb sb, [r0, #0x94]
        mov sl, #0              ; width so far
        mvn fp, #5              ; cursor for an empty name
        mov r5, #1              ; blank?
        next: subs r8, r8, #1
        bmi done
        ldrh r1, [r7], #2
        cmp r1, #0x20
        subne r0, r1, #0x8100
        cmpne r0, #0x40
        movne r5, #0
        mov r0, #13
        cmp r1, #0x100
        bhs wide
        mov r0, r6
        bl 0x2037984
        mov r1, r0
        add r0, r0, #1
        tst r0, #0x10000        ; FFFF = not in the font
        ldrne r0, [r6]
        ldrhne r1, [r0, #2]
        mov r0, r6
        bl 0x20379cc
        ldrsb r0, [r0, #2]
        add r0, r0, #1
        wide: cmp sb, #0
        subeq r1, r0, #13
        addeq fp, sl, r1, asr #1
        sub sb, sb, #1
        add sl, sl, r0
        b next
        done: ldr r0, [r4, #0x80]
        ldrb r0, [r0, #0x64]
        tst r0, #1
        ldr r0, [r4, #0x98]
        mvneq r1, #0
        movne r1, #9
        beq hide
        bl 0x201ae8c
        rsb r0, sl, #195
        add r1, fp, r0, asr #1
        add r1, r1, #37
        ldr r0, [r4, #0x98]
        mov r2, #0xa7
        ldr r3, [r0]
        ldr r3, [r3, #0x40]
        blx r3
        b button
        hide: bl 0x201ae8c
        button: ldr r1, [r4, #0x84]
        ldrb r0, [r1, #0xac]
        cmp r5, #0
        orrne r0, r0, #1
        biceq r0, r0, #1
        strb r0, [r1, #0xac]
        b 0x2057f50"""),
    ("name screen: pre-filled name from a normal text; new routine 02058B14: is there room for one more?", 0x02058B0C, "DEFAULT_SHA", f"""
        ldr r1, ={DEFAULT_AT:#x}
        b 0x2058d1c
        ldr r2, [r0, #0x7c]     ; r0 keyboard, r1 new character -> r1 number of characters, condition ls = full
        ldr r3, [r0, #0x80]
        cmp r1, #0x100
        mov ip, #1              ; bytes
        movhs ip, #2
        next: subs r3, r3, #1
        bmi end
        ldrh r1, [r2], #2
        cmp r1, #0x100
        addhs ip, ip, #2
        addlo ip, ip, #1
        b next
        end: ldr r1, [r0, #0x80]
        ldrb r0, [r0, #0x97]
        cmp ip, #{NAME_BYTES}
        movhi r0, #0
        cmp r0, r1
        bx lr
        mov r1, #0x2d           ; 02058B5C: text field of 3 cells instead of 1, same middle
        mov r3, #3
        b 0x2029104"""),
    ("options: 4 cells for the drama screen (Bottom), like the audio field", 0x02053F94, """
        mov r3, #1
        str r3, [sp]
        ldr r0, [r4, #0x70]
        mov r1, #0x3a
        mov r2, #0x75
        bl 0x2029104
        mov r0, #1
        str r0, [sp]""", """
        mov r3, #1              ; rows; stays at [sp] for the audio field
        str r3, [sp]
        ldr r0, [r4, #0x70]
        mov r1, #0x24
        mov r2, #0x75
        mov r3, #4
        bl 0x2029104
        nop"""),
    ("options: wide green frame for the drama screen", 0x02053B70, "ldr r0, [r5, #0x7c]", "mov r1, #2"),
    ("options: its place", 0x02053B90, "mov r0, #0x30", "mov r0, #0x20"),
    ("profile: wider field for the gender", 0x02059E34, "bl 0x2029104", "bl 0x2058b5c"),
    ("profile: month under its arrow", 0x02059E44, "mov r1, #0x93", "mov r1, #0x98"),      # narrow digits: 5 pixels to the right
    ("profile: day under its arrow", 0x02059E60, "mov r1, #0xc3", "mov r1, #0xc8"),
    ("name screen: use it", 0x020586A8, """
        ldrb r0, [r5, #0x97]
        ldr r1, [r5, #0x80]
        mov r4, r2
        cmp r0, r1""", """
        mov r4, r2
        bl 0x2058b14
        nop
        nop"""),
    ("name screen: more letters", 0x02058030, "mov r1, #6", f"mov r1, #{NAME_LETTERS}"),
    ("name screen: open on the letters, key cursor on A", 0x0205800C, """
        str r1, [r4, #0x68]
        str r1, [r4, #0x6c]
        str r1, [r4, #0x70]
        str r1, [r4, #0x74]
        str r1, [r4, #0x78]
        strb r1, [r4, #0x94]
        mov r0, #3
        strb r0, [r4, #0x95]
        strb r1, [r4, #0x96]""", """
        str r1, [r4, #0x6c]     ; r1 = 0, r2 = 3
        str r1, [r4, #0x70]     ; capitals
        str r1, [r4, #0x74]
        str r1, [r4, #0x78]
        strb r1, [r4, #0x94]
        strb r2, [r4, #0x95]    ; column
        mov r0, #1
        str r0, [r4, #0x68]     ; page: 0 kana, 1 letters
        strb r0, [r4, #0x96]    ; row"""),
    ("money bar: \u00a5 in front of the number instead of the yen character behind it", 0x0201BE98, """
        mov r1, #9
        mov r2, #0x5c
        sub r4, r1, #1
        ldr r7, [r5, #0x94]
        bl 0x201bcf0
        ldr r6, =0xcccccccd
        mov r8, #0xa
        digit: umull r0, r2, r7, r6
        lsr r2, r2, #3
        umull r2, r0, r8, r2
        mov r0, r5
        mov r1, r4
        sub r2, r7, r2
        bl 0x201bd90
        mov r1, r7
        umull r0, r7, r1, r6
        subs r4, r4, #1
        lsr r7, r7, #3
        bmi filled
        cmp r7, #0
        bne digit
        filled: cmp r4, #0
        blt 0x201bf10
        mov r6, #0x20
        blank: mov r0, r5
        mov r1, r4
        mov r2, r6
        bl 0x201bcf0
        subs r4, r4, #1
        bpl blank""", """
        mov r4, #9              ; r4 place 9 - 0, r7 rest of the number
        ldr r7, [r5, #0x94]
        ldr r6, =0xcccccccd
        mov r8, #0xa
        digit: umull r0, r2, r7, r6
        lsr r2, r2, #3
        umull r2, r0, r8, r2
        mov r0, r5
        mov r1, r4
        sub r2, r7, r2
        bl 0x201bd90
        mov r1, r7
        umull r0, r7, r1, r6
        subs r4, r4, #1
        lsr r7, r7, #3
        bmi filled
        cmp r7, #0
        bne digit
        filled: cmp r4, #0
        blt 0x201bf10
        mov r6, #0x5c           ; the sign, then blanks
        blank: mov r0, r5
        mov r1, r4
        mov r2, r6
        bl 0x201bcf0
        mov r6, #0x20
        subs r4, r4, #1
        bpl blank
        nop
        nop"""),
    ("numbers in texts: one byte per digit", 0x0202DCB0, "bl 0x2013ca8", "nop"),
    ("photo number in the album: one byte per digit", 0x0202CAF4, """
        strb r3, [r2, #1]
        mov r3, #0
        strb r0, [r6]""", """
        strb r0, [r2, #1]       ; r0 = second digit
        mov r3, #0
        strb r3, [r6]"""),
    ("photo number when selling: one byte per digit", 0x0202CC50, """
        strb r1, [r7]
        strb r0, [r2, #1]""", """
        strb lr, [r7]           ; lr = 0
        strb r1, [r2, #1]       ; r1 = second digit"""),
    ("show: visitors' balloons fit the width of the text (was: half the bytes, none above 24 bytes), text centred", 0x0204D4E8, "AUDIENCE_SHA", """
        ldr r8, =0x02095284
        ldr r8, [r8]            ; text
        ldr r6, =0x02184ccc
        ldr r6, [r6, #0x30]
        ldr r6, [r6, #0xc4]     ; font
        mov sl, #0              ; width
        next: ldrb r1, [r8], #1
        cmp r1, #0
        beq done
        tst r1, #0x80
        addne r8, r8, #1
        movne r0, #12
        bne wide
        mov r0, r6
        bl 0x2037984
        mov r1, r0
        mov r0, r6
        bl 0x20379cc
        ldrsb r0, [r0, #2]
        wide: add r0, r0, #1
        add sl, sl, r0
        b next
        done: mov sb, #0        ; picture 0, 2, 4, 6, 8 = 4, 6, 8, 10, 12 cells
        mov r1, #52
        grow: cmp r1, sl
        cmplo sb, #8
        addlo sb, sb, #2
        addlo r1, r1, #26
        blo grow
        mov r0, r4
        mov r1, sb
        bl 0x201ae8c
        rsb r6, sl, #156        ; r4, r5, r7 are needed below, r6 = shift of the text
        asr r6, r6, #1"""),
    ("letters appear faster", 0x020281E0, "mov r0, #3", f"mov r0, #{FRAMES_PER_LETTER}"),
]


LETTER_KEYS = 0x0208A558 + 0x348                        # second page of the keyboard (A/1)
KEYS_SHA = "27a07557386d747fe39c168b123dd6218fdc9e35"
REPLACED = {"AUDIENCE_SHA": (0xC4, "8cd18536bbe20aa2ebc74b36a974a746d6a69410"), "LOAD_SHA": (0xA0, "cb961bb7e6bb68f88aefb34654c84e4815a043ed"), "DEFAULT_SHA": (0x1F8, "19a5e4aa92f34f85b5557ca4120052ee25ec14a1"), "CURSOR_SHA": (0x180, "1bddecf104345675d33f10e7dd58dc013fc99a0d")}

# only for test builds
TEST = [("extras: list every scene", 0x020553C4, "beq 0x20554c8", "nop")]

# measured in game: (pixels per row, rows); more is cut off, and a row over 255 pixels breaks the balloon
BOXES = {"title": (195, 1), "drama": (195, 2), "audience": (156, 1), "shop": (117, 3), "sign": (195, 3), "question": (195, 2),
         "heading": (195, 1), "status": (195, 1), "description": (184, 3), "list": (130, 1), "credits": (195, 3),
         "field": (30, 1), "owned": (39, 1), "sound": (52, 1), "piece": (195, 2)}

LIST_BYTES = 20                 # lists keep a copy of 20 bytes per entry, the rest is cut off

def encode(text):
    """bytes of an English text for the game. The yen sign is the code of the backslash, as in Japanese computers"""
    return text.replace("\u00a5", "\\").encode("cp932")


def problems(text, box, widths):
    """what is wrong with a text in a box: list of messages, empty = fits. widths: font.widths()"""
    width, rows = BOXES[box]
    text = text.replace("\u00a5", "\\")
    out, lines = [], text.split("\n")
    if len(lines) > rows:
        out.append(f"{len(lines)} rows, {rows} fit")
    for line in lines:
        plain = line.replace("%1", "")
        missing = {c for c in plain if ord(c) < 128 and c not in widths}
        if missing:
            out.append(f"no letter for {''.join(sorted(missing))}")
        w = sum(widths.get(c, CELL) for c in plain) + line.count("%1") * NAME_PIXELS
        if w > width:
            out.append(f"{w} pixels, {width} fit: {line}")
    size = len(text.replace("%1", "").encode("cp932")) + text.count("%1") * NAME_BYTES
    if size > MAX_BYTES:
        out.append(f"{size} bytes, {MAX_BYTES} fit")
    if box == "list" and size > LIST_BYTES:
        out.append(f"{size} characters, a list shows {LIST_BYTES}: {text}")
    if text.count("%1") > 1:
        out.append("only the first %1 becomes the name")
    return out


def patch(data, all_scenes=False):
    """the changed program; refuses when the old code is not the expected one"""
    d = bytearray(data)
    for name, at, old, new in PATCHES + (TEST if all_scenes else []):
        o, new = at - BASE, arm_tool.asm(new, at, {**CONSTANTS, **ORIGINAL})
        if old in REPLACED:
            size, digest = REPLACED[old]
            old = bytes(d[o:o + size])
            if hashlib.sha1(old).hexdigest() != digest:
                raise ValueError(f"{name}: unexpected code at {at:#x}")
            new += arm_tool.asm("nop", 0) * ((size - len(new)) // 4)
        else:
            old = arm_tool.asm(old, at, ORIGINAL)
        if len(old) != len(new):
            raise ValueError(f"{name}: {len(old)} bytes replaced by {len(new)}")
        if d[o:o + len(old)] != old:
            raise ValueError(f"{name}: unexpected code at {at:#x}")
        d[o:o + len(old)] = new
    for value, at in CONSTANTS.items():                 # places of constants that only the replaced code used
        struct.pack_into("<I", d, at - BASE, value)
    for at in DIGITS:                                   # tables of ten two-byte digits: both bytes become the same letter
        if d[at - BASE:at - BASE + 20] != "０１２３４５６７８９".encode("cp932"):
            raise ValueError(f"unexpected digits at {at:#x}")
        d[at - BASE:at - BASE + 20] = b"".join(bytes([c, c]) for c in b"0123456789")
    if d[BLANK - BASE:BLANK - BASE + 4] != b"\x81\x40\0\0":
        raise ValueError("unexpected filler of numbers")
    d[BLANK - BASE:BLANK - BASE + 4] = b"  \0\0"            # in front of short numbers: 8 pixels, about one digit
    for at in MONEY:
        if d[at - BASE:at - BASE + 4] != b"%dE\0":
            raise ValueError(f"unexpected number format at {at:#x}")
        d[at - BASE:at - BASE + 4] = b"E%d\0"
    o = DEFAULT_AT - BASE
    if d[o:o + 10] != struct.pack("<5H", 0x82F1, 0x82B5, 0x82A2, 0x82A2, 0x82AD):
        raise ValueError("unexpected pre-filled name")
    d[o:o + 10] = DEFAULT_NAME.encode("ascii").ljust(10, b"\0")
    sign = "\u3000（最大６文字）".encode("cp932")            # until this text is translated; a changed text is left alone
    if sign in d:
        o = d.index(sign)
        d[o:o + len(sign)] = "（最大１０文字）".encode("cp932")
    keys = slice(LETTER_KEYS - BASE, LETTER_KEYS - BASE + 0x348)
    if hashlib.sha1(d[keys]).hexdigest() != KEYS_SHA:
        raise ValueError("unexpected keyboard table")
    for o in range(keys.start, keys.stop, 12):          # u32 action, u32 kind, two characters
        for k in (o + 8, o + 10):
            c = struct.unpack_from("<H", d, k)[0]
            if c:
                u = c.to_bytes(2, "big").decode("cp932")
                struct.pack_into("<H", d, k, {0x3000: 0x20, 0x2212: 0x2D}.get(ord(u), ord(u) - 0xFEE0))
    # left side of the keyboard: kana / letters switch and the small capital / small letter keys go, in their place two keys
    # two fields wide (picture: pictures.py). Actions: 0 none, 6 capitals, 7 small letters; kind 1 / 2 = left / right half of a wide key
    for row, wide in enumerate((6, 7)):
        for column, key in enumerate(((wide, 1), (wide, 2), (0, 0))):
            struct.pack_into("<2I", d, keys.start + (row * 14 + column) * 12, *key)
    return bytes(d)


if __name__ == "__main__":
    data = open(ARM9, "rb").read()
    new = patch(data)
    import font
    w = font.widths()
    assert not problems("Hello!\nHow are you?", "drama", w) and problems("a\nb\nc", "drama", w) and not problems("a\nb\nc", "shop", w)
    assert problems("W" * 40, "sign", w) and problems("i" * 100, "sign", w) and problems("^", "sign", w) and problems("%1\n%1", "drama", w)
    assert not problems("My name is %1.\nNice to meet you!", "drama", w) and problems("%1" + "n" * 24, "drama", w)
    assert len(DEFAULT_NAME) < 10 and sum(w[c] for c in DEFAULT_NAME) <= NAME_PIXELS
    print(f"{len(PATCHES)} patches fit, {sum(a != b for a, b in zip(data, new))} bytes changed")
