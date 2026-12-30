"""Terminal stock-call and MOV-only bypass arms for pre-signing dispatch.

Use module-relative PCs with a page-aligned load base. The caller restores
all guest state before entry and checks executable ownership and disjoint
placement. Negative patch offsets denote the rewriter's front area.
"""


def _layout(pc, entry, text_end, size):
    if (any(type(x) is not int or x % 4 for x in (pc, entry, text_end))
            or not 0 <= pc <= text_end - 8 or text_end > 1 << 64
            or not -(1 << 27) <= entry - pc < 1 << 27
            or entry + size > 1 << 64 or (entry < text_end and entry + size > 0)):
        raise ValueError('invalid call layout or reach')


def _jump(at, target):
    delta = target - at
    if not -(1 << 27) <= delta < 1 << 27:
        raise ValueError('call destination outside B reach')
    return 0x14000000 | ((delta >> 2) & 0x3ffffff)


def check_call(word, pc, *, text_end, target=None, register=None, br_compatible=False):
    if type(pc) is not int or pc < 0 or pc % 4 or not pc + 8 <= text_end:
        raise ValueError('invalid call site')
    if type(word) is not int or not 0 <= word < 1 << 32:
        raise ValueError('invalid call word')
    if word >> 26 == 0x25:
        delta = ((word & 0x1ffffff) - (word & 0x2000000)) * 4
        if (type(target) is not int or register is not None or br_compatible is not False
                or target != pc + delta or not 0 <= target <= text_end - 4):
            raise ValueError('invalid reviewed BL target')
        return target
    elif word & 0xfffffc1f == 0xd63f0000:
        if (type(register) is not int or register != (word >> 5) & 31
                or register in (18, 30, 31) or target is not None or br_compatible is not True):
            raise ValueError('unsafe or unreviewed BLR register')
        return None
    else:
        raise ValueError('unsupported call')


def lower_call(word, pc, entry, *, text_end, target=None, register=None, br_compatible=False):
    """Replay BL or reviewed BLR with guest LR. BR compatibility must cover
    every possible indirect destination, including its BTI landing policy.
    """
    _layout(pc, entry, text_end, 12)
    dest = check_call(word, pc, text_end=text_end, target=target, register=register, br_compatible=br_compatible)
    jump = _jump(entry + 8, dest) if dest is not None else 0xd61f0000 | register << 5
    # ADRP + ADD (not ADDS) write only LR. Never link from the patch area.
    lr = pc + 4
    pages = (lr >> 12) - (entry >> 12)
    if not -(1 << 20) <= pages < 1 << 20:
        raise ValueError('guest return outside ADRP reach')
    return [0x9000001e | ((pages & 3) << 29) | (((pages >> 2) & 0x7ffff) << 5),
            0x910003de | ((lr & 4095) << 10), jump]


def check_bypass(word):
    if type(word) is not int or not 0 <= word < 1 << 32 or word & 0xffe0001f != 0x52800000:
        raise ValueError('expected MOVZ W0 immediate')


def lower_bypass(word, pc, entry, *, text_end):
    """One MOVZ W0,#imm16 result, then fall through without touching LR."""
    _layout(pc, entry, text_end, 8)
    check_bypass(word)
    return [word, _jump(entry + 4, pc + 4)]


def check_predicate(words, predicate):
    if not isinstance(predicate, dict) or set(predicate) != {'register', 'immediate', 'condition'}:
        raise ValueError('invalid call predicate')
    reg, imm = predicate['register'], predicate['immediate']
    if (type(reg) is not int or not 0 <= reg < 31 or reg == 18 or type(imm) is not int
            or not 0 <= imm < 4096 or predicate['condition'] != 'eq'
            or not isinstance(words, (tuple, list)) or any(type(w) is not int for w in words)
            or tuple(words) != (0x7100001f | (reg << 5) | (imm << 10), 0x1a9f17e0)):
        raise ValueError('expected reviewed CMP Wn,#imm12; CSET W0,EQ')


def lower_predicate(words, pc, entry, *, text_end, predicate):
    """Return an equality result and leave the guest CMP flags live."""
    _layout(pc, entry, text_end, 12)
    check_predicate(words, predicate)
    return [*words, _jump(entry + 8, pc + 4)]
