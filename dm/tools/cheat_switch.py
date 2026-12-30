"""Validate trusted profile entries before reserving any switch sites."""
from collections import Counter
import os
import re
import struct


def _portable(md, word):
    if not 0 <= word <= 0xffffffff:
        return False
    ins = next(md.disasm(struct.pack('<I', word), 0), None)
    # Positive list: no branches, PC-relative literals, TLS, system or x18.
    if not ins or ins.mnemonic not in {
            'nop', 'mov', 'movk', 'add', 'sub', 'neg', 'adds', 'subs', 'cmp', 'csel',
            'and', 'orr', 'eor', 'sbfx', 'scvtf', 'fadd', 'ldr', 'str', 'ldrb', 'strb', 'ldrh', 'strh'}:
        return False
    if ins.mnemonic.startswith('ld') and '[' not in ins.op_str:
        return False
    return not re.search(r'\b[wx]18\b', ins.op_str)


def trampoline(off, entry, selector, original, replacements):
    """Like fps_60 cuts, save x16 and leave NZCV untouched by the test."""
    if entry % 4 or off % 4 or not -(1 << 27) <= entry - off < 1 << 27:
        raise ValueError('switch entry outside B reach')
    pages = (selector >> 12) - ((entry + 4) >> 12)
    if not -(1 << 20) <= pages < 1 << 20:
        raise ValueError('switch selector outside ADRP reach')
    restore = 0xf84107f0  # ldr x16, [sp], #16
    words = [0xf81f0ff0,  # str x16, [sp, #-16]!
             0x90000010 | ((pages & 3) << 29) | (((pages >> 2) & 0x7ffff) << 5),
             0x39400210 | ((selector & 4095) << 10),  # ldrb w16, [x16, #lo12]
             0x34000010 | ((3 + len(replacements)) << 5),  # cbz w16, original
             restore, *replacements]

    def resume():
        delta = off + 4 - (entry + 4 * len(words))
        if delta % 4 or not -(1 << 27) <= delta < 1 << 27:
            raise ValueError('switch return outside B reach')
        return 0x14000000 | ((delta >> 2) & 0x3ffffff)

    words.extend((resume(), restore, original))
    words.append(resume())
    return words


def descriptor(selector, main_bid, module_bid, key, label):
    title = os.path.basename(os.environ['DM_GAME'].rstrip('/')).upper()
    return f'# CHEAT_SWITCH\t{selector:#x}\t{title}\t{main_bid}\t{module_bid}\t{key}\t{label}\n'


def generated_catalog(program, profile, descriptors):
    """Feed audited candidates into the ordinary review path; never grant a review."""
    from cheat_build_patch import InstructionRefusal
    try:
        if not isinstance(descriptors, (list, tuple)) or not isinstance(program, dict):
            raise InstructionRefusal('invalid generated catalog')
        return _generated_catalog(program, profile, descriptors)
    except InstructionRefusal:
        raise
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise InstructionRefusal('invalid generated catalog') from exc


def _generated_catalog(program, profile, descriptors):
    from cheat_build_patch import descriptor_group, InstructionRefusal
    groups = {identity: list(rows) for identity, rows in profile.get('CHEAT_SWITCHES', {}).items()}
    for item in descriptors:
        identity, group = descriptor_group(program, item)
        rows = groups.setdefault(identity, [])
        if any(key == group[0] or any(s[0] == group[2][0][0] for s in sites)
               for key, _, sites in rows):
            raise InstructionRefusal('generated switch conflict')
        rows.append(group)
    return catalog(program, dict(profile, CHEAT_SWITCHES=groups))


def plan_switches(profile, main_bid, module_bid, image, occupied):
    """Return complete non-overlapping groups. image must be limited to text."""
    title = os.path.basename(os.environ.get('DM_GAME', '').rstrip('/'))
    if not re.fullmatch('[0-9A-Fa-f]{16}', title) or not all(
            re.fullmatch('[0-9a-f]{32}', bid) for bid in (main_bid, module_bid)):
        return []
    groups = profile.get((title, main_bid, module_bid), ())
    if not groups:
        return []
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    counts = Counter(off for _, _, sites in groups for off, _, _ in sites)
    ids = Counter(key for key, _, _ in groups)

    def valid(off, original, replacements):
        return (off >= 0 and off % 4 == 0 and off + 4 <= len(image)
                and counts[off] == 1 and off not in occupied
                and struct.unpack_from('<I', image, off)[0] == original
                and 1 <= len(replacements) <= 16
                and _portable(md, original)
                and all(_portable(md, w) or (
                    # CBNZ Wt may skip only to a later word in this same payload.
                    0 <= w <= 0xffffffff and w >> 24 in (0x34, 0x35) and w & 31 != 18
                    and 0 < ((w >> 5) & 0x7ffff) < len(replacements) - index)
                    for index, w in enumerate(replacements)))

    return [(key, label, sites) for key, label, sites in groups
            if ids[key] == 1 and re.fullmatch('[a-z0-9_-]{1,32}', key)
            and label.isprintable() and label.strip() and len(label.encode()) <= 96
            and sites and all(valid(*site) for site in sites)]
