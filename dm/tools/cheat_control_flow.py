"""Lower reviewed AArch64 direct branches after the caller restores guest state.

All PCs must use the same unsigned address space (bias FAR layouts together).
The caller checks executable ownership, entry reach and disjoint placement.
"""
from typing import NamedTuple


class Branch(NamedTuple):
    kind: str
    target: int
    continuation: int


def _address(value):
    if type(value) is not int or not 0 <= value < 1 << 64 or value % 4:
        raise ValueError('invalid aligned branch address')
    return value


def decode_branch(word: int, pc: int) -> Branch:
    """Decode a non-linking edge relative to the original instruction PC."""
    _address(pc)
    if type(word) is not int or not 0 <= word < 1 << 32:
        raise ValueError('invalid instruction word')
    if word >> 26 == 5:
        kind, bits, shift = 'b', 26, 0
    elif word & 0xff000010 == 0x54000000:
        kind, bits, shift = 'b.cond', 19, 5
    elif word & 0x7e000000 in (0x34000000, 0x36000000):
        if word & 31 == 18:
            raise ValueError('reserved platform register')
        test = bool(word & (1 << 25))
        kind = ('tb' if test else 'cb') + ('nz' if word & (1 << 24) else 'z')
        bits, shift = (14 if test else 19), 5
    else:
        raise ValueError('unsupported branch or call')
    sign = 1 << (bits - 1)
    imm = (word >> shift) & (2 * sign - 1)
    return Branch(kind, _address(pc + 4 * ((imm ^ sign) - sign)), _address(pc + 4))


def _jump(pc, target):
    delta = target - _address(pc)
    if not -(1 << 27) <= delta < 1 << 27:
        raise ValueError('branch destination outside B reach')
    return 0x14000000 | ((delta >> 2) & 0x3ffffff)


def lower_branch(word: int, pc: int, entry: int, *, target: int, continuation: int) -> list[int]:
    """Emit a terminal path. No implicit return or guest register writes."""
    branch = decode_branch(word, pc)
    if _address(target) != branch.target or _address(continuation) != branch.continuation:
        raise ValueError('reviewed branch edge mismatch')
    _address(entry)
    end = entry + (4 if branch.kind == 'b' else 12)
    if any(entry <= addr < end for addr in (pc, target, continuation)):
        raise ValueError('lowered branch overlaps guest edge')
    if branch.kind == 'b':
        return [_jump(entry, target)]
    # Retain every non-immediate bit (including sf / bit index / Rt / cond).
    # True skips the fallthrough jump; neither jump links or writes flags.
    mask = 0x3fff if branch.kind.startswith('tb') else 0x7ffff
    predicate = (word & ~(mask << 5)) | (2 << 5)
    return [predicate, _jump(entry + 4, continuation), _jump(entry + 8, target)]
