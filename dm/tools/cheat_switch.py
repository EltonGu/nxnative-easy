"""Validate trusted profile entries before reserving any switch sites."""
from collections import Counter
import hashlib
import json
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
            'and', 'orr', 'eor', 'sbfx', 'scvtf', 'fadd', 'lsl', 'ldr', 'str', 'ldrb', 'strb', 'ldrh', 'strh'}:
        return False
    if ins.mnemonic.startswith('ld') and '[' not in ins.op_str:
        return False
    if ins.mnemonic == 'lsl' and not re.fullmatch(r'w[0-9]+, w[0-9]+, #[0-9]+', ins.op_str):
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
               for key, _, sites, *_ in rows):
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
    from cheat_variant_binding import validate_group
    modules = [dict(module='main', build_id=main_bid)]
    if module_bid != main_bid:
        modules.append(dict(module='target', build_id=module_bid))
    program = dict(title_id=title, main_build_id=main_bid, modules=modules)
    for group in groups:
        if len(group) == 4:
            validate_group(group, program, modules[-1], text_end=len(image))
        elif len(group) != 3:
            raise ValueError('invalid switch group')
    counts = Counter(site[0] for group in groups for site in group[2])
    ids = Counter(group[0] for group in groups)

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

    def eligible(group):
        key, label, sites = group[:3]
        if ids[key] != 1:
            return False
        if len(group) == 4:
            return all(off + 4 <= len(image) and counts[off] == 1 and off not in occupied
                       and struct.unpack_from('<I', image, off)[0] == original
                       for off, original, *_ in sites)
        return (re.fullmatch('[a-z0-9_-]{1,32}', key)
                and label.isprintable() and label.strip() and len(label.encode()) <= 96
                and sites and all(valid(*site) for site in sites))

    return [group for group in groups if eligible(group)]


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def file_digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as source:
        for chunk in iter(lambda: source.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def catalog(program, profile):
    """Bind by full ID, not by a collector-assigned ordinal. Keys are module-local."""
    from copy import deepcopy
    reviews = deepcopy(profile.get('CHEAT_REVIEWS', {}))
    records = reviews.setdefault('records', {})
    rows = []
    for identity, groups in profile.get('CHEAT_SWITCHES', {}).items():
        title, main, bid = identity
        if (title, main) != (program['title_id'], program['main_build_id']):
            continue
        bindings = [b for b in program['modules'] if b['build_id'] == bid]
        evidence = profile.get('CHEAT_SWITCH_REVIEWS', {}).get(identity, {})
        for group in groups:
            if len(group) not in (3, 4):
                raise ValueError('invalid switch group')
            key, label, sites = group[:3]
            record = f'switch:{bid}:{key}'
            row = dict(key=record, id=key, label=label, category='', backend='precompiled_switch',
                       title_id=title, main_build_id=main, source_sha256=digest(group), bindings=bindings,
                       resource='dm/fixups.tsv', sites=sites, switch_key=key)
            if len(bindings) != 1:
                row['error'] = 'missing or ambiguous switch module'
            elif len(group) == 4:
                from cheat_variant_binding import validate_group
                validate_group(group, program, bindings[0])
                row['choice_metadata'] = deepcopy(group[3])
            if key in evidence:
                if record in records:
                    raise ValueError('duplicate switch review')
                records[record] = dict(evidence[key], title_id=title, main_build_id=main, bindings=bindings)
            rows.append(row)
    return rows, reviews


def selected(plan, profile, name, main, bid):
    title = os.path.basename(os.environ['DM_GAME'].rstrip('/')).upper()
    if (plan['title_id'] != title or plan['main_build_id'] != main or plan['platform'] not in ('mac', 'ios')
            or not re.fullmatch('[0-9a-f]{64}', plan['review_sha256'])):
        raise ValueError('wrong switch plan')
    identity = title, main, bid
    chosen = {s['key']: s for s in plan['switches'] if s['module'] == name}
    groups = [g for g in profile.get(identity, ()) if g[0] in chosen]
    if len(groups) != len(chosen) or any(chosen[g[0]]['build_id'] != bid or
                                         chosen[g[0]]['source_sha256'] != digest(g) for g in groups):
        raise ValueError('stale switch definition or binding')
    return {identity: groups}


def variant_trampoline(off, entry, selector, original, variants, *, snapshot=None, edges=None, call=None):
    """Emit flag-neutral dispatch while preserving x16/SP before guest code.

    Callers must validate straight-line words and reviewed edges, place the emitted
    block in disjoint executable memory, and guarantee a writable 16-byte
    stack scratch area. NZCV remains unchanged until the selected guest code
    starts; only guest instruction effects may then alter registers or flags.
    """
    if (not all(isinstance(value, int) and not isinstance(value, bool)
                for value in (off, entry, selector, original))
            or not isinstance(variants, (list, tuple))):
        raise ValueError('invalid variant trampoline arguments')
    if (not all(0 <= address < 1 << 64 for address in (off, entry, selector))
            or off % 4 or entry % 4 or not -(1 << 27) <= entry - off < 1 << 27):
        raise ValueError('invalid variant trampoline address')
    if (not 0 <= original <= 0xffffffff or not 1 <= len(variants) <= 255
            or any(not isinstance(variant, (list, tuple)) or not variant
                   or any(not isinstance(word, int) or isinstance(word, bool)
                          or not 0 <= word <= 0xffffffff for word in variant)
                   for variant in variants)):
        raise ValueError('invalid variant count or payload')
    if snapshot is not None:
        if (not isinstance(snapshot, (tuple, list)) or len(snapshot) != 2
                or snapshot[0] not in ('capture', 'reuse')
                or not isinstance(snapshot[1], int) or isinstance(snapshot[1], bool)
                or not 0 <= snapshot[1] <= 4095):
            raise ValueError('invalid variant snapshot')
        snapshot_mode, snapshot_offset = snapshot
        if snapshot_offset > 4095 - 16:
            raise ValueError('variant snapshot outside SP-relative range')
    if snapshot is None or snapshot_mode == 'capture':
        pages = (selector >> 12) - ((entry + 4) >> 12)
        if not -(1 << 20) <= pages < 1 << 20:
            raise ValueError('switch selector outside ADRP reach')
    restore = 0xf84107f0  # ldr x16, [sp], #16
    words = [0xf81f0ff0]  # str x16, [sp, #-16]!
    if snapshot is None:
        words.extend((0x90000010 | ((pages & 3) << 29) | (((pages >> 2) & 0x7ffff) << 5),
                      0x39400210 | ((selector & 4095) << 10)))  # ldrb w16, [x16, #lo12]
    elif snapshot_mode == 'capture':
        words.extend((0x90000010 | ((pages & 3) << 29) | (((pages >> 2) & 0x7ffff) << 5),
                      0x39400210 | ((selector & 4095) << 10),
                      0x390003f0 | ((snapshot_offset + 16) << 10)))  # strb w16, [sp, #offset+16]
    else:
        words.append(0x394003f0 | ((snapshot_offset + 16) << 10))  # ldrb w16, [sp, #offset+16]
    candidates = []
    for value, payload in enumerate(variants, 1):
        candidates.append((value, len(words)))
        words.extend([0] * 9)  # eight bit tests and a branch to the matching body
    fallback_branch = len(words)
    words.append(0)
    bodies = []
    if edges is not None and len(edges) != len(variants) + 1:
        raise ValueError('wrong branch domain')

    def emit_body(value, payload):
        body = len(words)
        words.append(restore)
        if call is not None:
            import cheat_call
            shift, text_end, spec, predicates = call
            predicate = predicates[value-1] if value and predicates is not None else None
            if (predicate is None and len(payload) != 1) or edges is not None:
                raise ValueError('invalid call arm')
            pc = off - shift
            at = entry - shift + 4 * len(words)
            if predicate is not None:
                words.extend(cheat_call.lower_predicate(payload, pc, at, text_end=text_end, predicate=predicate))
            elif payload[0] == original:
                words.extend(cheat_call.lower_call(original, pc, at, text_end=text_end, **spec))
            else:
                words.extend(cheat_call.lower_bypass(payload[0], pc, at, text_end=text_end))
            return body
        pair = edges[value] if edges is not None else None
        if pair is None:
            words.extend(payload)
            words.append(resume(len(words)))
        else:
            from cheat_control_flow import lower_branch
            if len(payload) != 1:
                raise ValueError('invalid direct arm')
            words.extend(lower_branch(payload[0], off, entry + 4 * len(words),
                                      target=pair[0], continuation=pair[1]))
        return body

    def b(from_index, to_index):
        delta = 4 * (to_index - from_index)
        if delta % 4 or not -(1 << 27) <= delta < 1 << 27:
            raise ValueError('switch branch outside B reach')
        return 0x14000000 | ((delta >> 2) & 0x3ffffff)

    def resume(from_index):
        delta = off + 4 - (entry + 4 * from_index)
        if delta % 4 or not -(1 << 27) <= delta < 1 << 27:
            raise ValueError('switch return outside B reach')
        return 0x14000000 | ((delta >> 2) & 0x3ffffff)

    for value, payload in enumerate(variants, 1):
        bodies.append(emit_body(value, payload))
    original_body = emit_body(0, [original])
    for pos, (value, candidate) in enumerate(candidates):
        mismatch = candidates[pos + 1][1] if pos + 1 < len(candidates) else fallback_branch
        for test, bit in enumerate(range(7, -1, -1)):
            # TBZ when expected=1, TBNZ when expected=0: mismatch advances.
            delta = mismatch - (candidate + test)
            if not -(1 << 13) <= delta < 1 << 13:
                raise ValueError('switch test outside TB reach')
            tb_op = 0x36000000 if value & (1 << bit) else 0x37000000
            words[candidate + test] = tb_op | (bit << 19) | ((delta & 0x3fff) << 5) | 16
        words[candidate + 8] = b(candidate + 8, bodies[pos])
    words[fallback_branch] = b(fallback_branch, original_body)
    return words
