#!/usr/bin/env python3
"""ARM programs (DS ARM9 / ARM7, GBA): disassemble, find references, assemble small patches.

  python arm_tool.py dis  arm9.bin 0x2028A74 [0x2028B8C] [--base 0x2000000]   (default 64 instructions)
  python arm_tool.py xref arm9.bin 0x2027C90 [--base 0x2000000]               branches to it, words holding it
  python arm_tool.py test arm9.bin 0x2000800 0x208D000                        assembles the disassembly again and compares

The file is loaded as one block at --base (the DS dump's arm9.bin: 0x2000000). ARM code only, not Thumb.
In a pc-relative load the value is shown after ";". Needs capstone.
asm() assembles what capstone prints: data processing, mul / mla / umull ..., loads / stores, push / pop, b / bl / bx / blx,
plus labels ("name:") and "ldr r0, =0x1234" when the caller gives a place for the constant.
"""
import re, struct, sys

REG = {f"r{i}": i for i in range(16)} | {"sb": 9, "sl": 10, "fp": 11, "ip": 12, "sp": 13, "lr": 14, "pc": 15}
COND = {c: i for i, c in enumerate("eq ne hs lo mi pl vs vc hi ls ge lt gt le".split())} | {"cs": 2, "cc": 3, "": 14, "al": 14}
OPS = {o: i for i, o in enumerate("and eor sub rsb add adc sbc rsc tst teq cmp cmn orr mov bic mvn".split())}
SHIFTS = {"lsl": 0, "lsr": 1, "asr": 2, "ror": 3}
MEM = {"ldr": (1, 0), "str": (0, 0), "ldrb": (1, 1), "strb": (0, 1)}
HALF = {"strh": (0, 1), "ldrh": (1, 1), "ldrsb": (1, 2), "ldrsh": (1, 3)}
LONG = {"umull": 4, "umlal": 5, "smull": 6, "smlal": 7}
NAMES = sorted([*LONG, *OPS, *SHIFTS, *MEM, *HALF, "mul", "mla", "push", "pop", "b", "bl", "bx", "blx", "nop"], key=len, reverse=True)


def split(name):
    """mnemonic -> (operation, sets flags, condition)"""
    for op in NAMES:
        if name.startswith(op):
            rest = name[len(op):]
            for flag in ("s", ""):
                for r in {rest[1:] if flag and rest.startswith("s") else None, rest[:-1] if flag and rest.endswith("s") else None,
                          rest if not flag else None} - {None}:
                    if r in COND and (not flag or op in OPS or op in SHIFTS or op in ("mul", "mla") or op in LONG):
                        return op, bool(flag), COND[r]
    raise ValueError(f"unknown instruction {name}")


def immediate(v):
    v &= 0xFFFFFFFF
    for r in range(16):
        x = (v << 2 * r | v >> 32 - 2 * r) & 0xFFFFFFFF if r else v
        if x < 256:
            return r << 8 | x
    raise ValueError(f"{v:#x} does not fit an ARM immediate")


def number(s):
    return int(s.strip().lstrip("#"), 0)


def shifted(parts):
    """["r1", "lsl #2"] -> operand bits"""
    bits = REG[parts[0]]
    if len(parts) > 1:
        kind, by = parts[1].split()
        if by.startswith("#"):
            bits |= SHIFTS[kind] << 5 | (number(by) & 31) << 7
        else:
            bits |= SHIFTS[kind] << 5 | 1 << 4 | REG[by] << 8
    return bits


def operand(parts):
    if len(parts) > 1 and parts[0].startswith("#"):        # "#160, #22": value and rotation written out
        return 1 << 25 | number(parts[1]) // 2 << 8 | number(parts[0])
    return 1 << 25 | immediate(number(parts[0])) if parts[0].startswith("#") else shifted(parts)


def encode(name, args, at, labels):
    op, flags, cond = split(name)
    c, s = cond << 28, flags << 20
    a = [x.strip() for x in re.split(r",(?![^\[{]*[\]}])", args)] if args else []
    if op == "nop":
        return c | 0x01A00000
    if op in ("b", "bl", "blx", "bx"):
        if a[0] in REG:
            return c | {"bx": 0x012FFF10, "blx": 0x012FFF30}[op] | REG[a[0]]
        to = labels[a[0]] if a[0] in labels else number(a[0])
        if op not in ("b", "bl") or to - at & 3:
            raise ValueError("only ARM targets")
        return c | (0x0B000000 if op == "bl" else 0x0A000000) | (to - at - 8 >> 2) & 0xFFFFFF
    if op in ("push", "pop"):
        regs = 0
        for r in args.strip("{} ").split(","):
            lo, _, hi = r.strip().partition("-")
            for i in range(REG[lo], REG[hi or lo] + 1):
                regs |= 1 << i
        return c | (0x092D0000 if op == "push" else 0x08BD0000) | regs
    if op in LONG:                                  # umull low, high, a, b
        return c | s | LONG[op] << 21 | 0x90 | REG[a[1]] << 16 | REG[a[0]] << 12 | REG[a[2]] | REG[a[3]] << 8
    if op == "mul":
        return c | s | 0x90 | REG[a[0]] << 16 | REG[a[1]] | REG[a[2]] << 8
    if op == "mla":
        return c | s | 0x00200090 | REG[a[0]] << 16 | REG[a[1]] | REG[a[2]] << 8 | REG[a[3]] << 12
    if op in SHIFTS:                                # lsl r0, r1, #2 = mov r0, r1, lsl #2
        return c | s | 0x01A00000 | REG[a[0]] << 12 | shifted([a[1], f"{op} {a[2]}"])
    if op in OPS:
        n = OPS[op]
        if op in ("mov", "mvn"):
            rd, rn, rest = REG[a[0]], 0, a[1:]
        elif op in ("tst", "teq", "cmp", "cmn"):
            rd, rn, rest, s = 0, REG[a[0]], a[1:], 1 << 20
        else:
            rd, rn, rest = REG[a[0]], REG[a[1]], a[2:]
        return c | s | n << 21 | rn << 16 | rd << 12 | operand(rest)
    m = re.fullmatch(r"\[(.+?)\](!?)", a[1])
    inside = [x.strip() for x in m[1].split(",")]
    after = a[2:]
    pre = not after
    parts = inside[1:] if pre else after
    up = 1
    if parts and parts[0].startswith("#"):
        v = number(parts[0])
        up, off, reg = int(v >= 0 and not parts[0].startswith("#-")), abs(v), False
    elif parts:
        up = int(not parts[0].startswith("-"))
        off, reg = shifted([parts[0].lstrip("-"), *parts[1:]]), True
    else:
        off, reg = 0, False
    word = c | pre << 24 | up << 23 | bool(m[2]) << 21 | REG[inside[0]] << 16 | REG[a[0]] << 12
    if op in MEM:
        load, byte = MEM[op]
        if not reg and off > 4095:
            raise ValueError("offset too big")
        return word | 1 << 26 | reg << 25 | byte << 22 | load << 20 | off
    load, kind = HALF[op]
    if not reg and off > 255:
        raise ValueError("offset too big")
    return word | load << 20 | 0x90 | kind << 5 | (off if reg else 1 << 22 | (off & 0xF0) << 4 | off & 15)


def asm(text, org, constants=None):
    """assemble lines (";" or "@" starts a comment) for address org -> bytes. constants: {value: address of a word holding it}"""
    labels, prog = {}, []
    for line in text.split("\n"):
        line = re.split(r"[;@]", line)[0].strip()
        while m := re.match(r"(\w+):\s*", line):
            labels[m[1]] = org + 4 * len(prog)
            line = line[m.end():]
        if line:
            prog.append(line)
    out = b""
    for i, line in enumerate(prog):
        at = org + 4 * i
        name, _, args = line.partition(" ")
        if m := re.search(r"=(0x[0-9a-fA-F]+|\d+)$", args):
            args = args[:m.start()] + f"[pc, #{constants[int(m[1], 0)] - at - 8}]"
        try:
            out += struct.pack("<I", encode(name, args.strip(), at, labels))
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise ValueError(f"{line!r}: {e}") from None
    return out


def disassemble(data, start, end, base):
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    md.skipdata = True
    return md.disasm(data[start - base:end - base], start)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    args, base = sys.argv[1:], 0x2000000
    if "--base" in args:
        i = args.index("--base")
        base = int(args[i + 1], 0)
        del args[i:i + 2]
    cmd, d, start = args[0], open(args[1], "rb").read(), int(args[2], 16)
    end = int(args[3], 16) if len(args) > 3 else start + 256
    if cmd == "dis":
        for i in disassemble(d, start, end, base):
            note = ""
            if m := re.search(r"\[pc, #(-?\w+)\]", i.op_str):
                a = i.address + 8 + int(m[1], 0) - base
                if 0 <= a < len(d) - 3:
                    note = f"    ; {struct.unpack_from('<I', d, a)[0]:#010x}"
            print(f"{i.address:08X}  {i.mnemonic:8} {i.op_str}{note}")
    elif cmd == "xref":
        for k in range(0, len(d) - 3, 4):
            w = struct.unpack_from("<I", d, k)[0]
            if w >> 25 & 7 == 5 and w >> 28 != 15 and base + k + 8 + ((w & 0xFFFFFF ^ 0x800000) - 0x800000) * 4 == start:
                print(f"{base + k:08X}  {'bl' if w >> 24 & 1 else 'b'}")
            elif w == start:
                print(f"{base + k:08X}  word")
    elif cmd == "test":
        same, wrong, other = 0, 0, {}
        for i in disassemble(d, start, end, base):
            try:
                new = asm(f"{i.mnemonic} {i.op_str}", i.address)
            except ValueError:
                other[i.mnemonic] = other.get(i.mnemonic, 0) + 1
                continue
            if new == bytes(i.bytes):
                same += 1
            else:
                wrong += 1
                if wrong < 20:
                    print(f"{i.address:08X} {i.mnemonic} {i.op_str}: {i.bytes.hex()} -> {new.hex()}")
        print(f"{same} the same, {wrong} different, {sum(other.values())} not supported:", dict(sorted(other.items(), key=lambda x: -x[1])[:12]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
