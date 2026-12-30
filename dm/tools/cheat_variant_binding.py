"""Shared profile, rewrite and verification contract for choice switches."""
import cheat_choice
import cheat_call
from cheat_control_flow import decode_branch
import cheat_switch
from cheat_variant_plan import canonical_plan, _words


def metadata(payload):
    fields = {k: payload[k] for k in ('choices', 'default_choice') if k in payload}
    if len(fields) == 1:
        raise ValueError('incomplete switch choices')
    # Steps are reviewed input controls, not part of the signed descriptor.
    if 'steps' in payload:
        steps = payload['steps']
        if (not isinstance(fields.get('choices'), (list, tuple)) or not isinstance(steps, dict)
                or set(steps) != {'lo', 'hi', 'up', 'down'}
                or any(type(v) is not int or not 1 <= v <= 0xffffffff for v in steps.values())
                or not steps['lo'] < steps['hi'] <= len(fields['choices']) or steps['up'] == steps['down']):
            raise ValueError('invalid choice steps')
    return fields


def _proof(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _call(site):
    return len(site) == 5 and isinstance(site[4], dict) and 'call' in site[4]


def _local_flow(variants, spec, *, independent=False):
    import capstone
    import struct
    if (not isinstance(spec, dict) or set(spec) != {'arms', 'leaf_evidence'}
            or not isinstance(spec['arms'], (list, tuple)) or len(spec['arms']) != len(variants)):
        raise ValueError('invalid local flow metadata')
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    md.detail = True
    has_return = has_flow = False
    for words, declared in zip(variants, spec['arms']):
        actual = []
        for i, word in enumerate(words):
            if type(word) is not int or not 0 <= word <= 0xffffffff:
                raise ValueError('invalid local word')
            if word >> 24 in (0x34, 0x35) or (independent and word >> 24 == 0xb5):
                target = i + ((word >> 5) & 0x7ffff)
                if word & 31 in (18, 31) or not i < target < len(words):
                    raise ValueError('invalid local CBZ/CBNZ')
                actual.append((i, target))
            elif word == 0xd65f03c0:
                has_return = True
                actual.append((i, 'ret'))
            else:
                _words([word], 'local arm')
                ins = next(md.disasm(struct.pack('<I', word), 0))
                if any(ins.reg_name(reg) in ('lr', 'x30', 'w30', 'sp', 'wsp') for reg in ins.regs_access()[1]):
                    raise ValueError('local flow changes SP or LR')
        if (not isinstance(declared, (list, tuple)) or len(declared) != len(actual)
                or any(not isinstance(pair, (list, tuple)) or len(pair) != 2 or type(pair[0]) is not int
                       or type(pair[1]) is not type(edge[1]) or tuple(pair) != edge
                       for pair, edge in zip(declared, actual))):
            raise ValueError('local flow annotation mismatch')
        has_flow |= bool(actual)
    proof = spec['leaf_evidence']
    if not has_flow or (has_return and not (_proof(proof) and 'frameless leaf' in proof.lower()
                                             and len(proof.strip()) > len('frameless leaf'))):
        raise ValueError('missing reviewed frameless leaf evidence')
    if not has_return and proof != '':
        raise ValueError('unexpected return evidence')


def reviewed_edges(site, text_end=None):
    """Bind single-word direct arms to guest PCs, before any FAR translation."""
    if len(site) == 4:
        _words([site[1]], 'original')
        for arm in site[2]:
            _words(arm, 'variant')
        return None
    off, original, variants, _, edges = site
    if isinstance(edges, dict) and 'independence' in edges and not _call(site):
        if site[3] is not None or not _proof(edges['independence']):
            raise ValueError('invalid independent reader')
        if set(edges) == {'independence'}:
            return reviewed_edges(site[:4], text_end)
        if set(edges) != {'independence', 'local_flow'} or any(0xd65f03c0 in arm for arm in variants):
            raise ValueError('invalid independent control flow')
    if isinstance(edges, dict) and set(edges) in ({'local_flow'}, {'local_flow', 'independence'}):
        _words([original], 'original')
        _local_flow(variants, edges['local_flow'], independent='independence' in edges)
        return None
    if _call(site):
        spec = edges['call']
        if (set(edges) - {'call', 'independence', 'predicates'} or not isinstance(spec, dict)
                or not (set(spec) == {'target'} or (set(spec) == {'register', 'br_compatible', 'evidence'}
                        and _proof(spec['evidence']) and spec['br_compatible'] is True))):
            raise ValueError('invalid reviewed call')
        dest = cheat_call.check_call(original, off, text_end=(1 << 64 if text_end is None else text_end),
                                     **{k: v for k, v in spec.items() if k != 'evidence'})
        edge = (off + 4 if dest is None else dest, off + 4)
        predicates = edges.get('predicates', [None] * len(variants))
        if not isinstance(predicates, (tuple, list)) or len(predicates) != len(variants):
            raise ValueError('wrong predicate count')
        pairs = [edge]
        for arm, predicate in zip(variants, predicates):
            if predicate is not None:
                cheat_call.check_predicate(arm, predicate)
                pairs.append((off + 4, off + 4))
                continue
            if len(arm) != 1 or type(arm[0]) is not int:
                raise ValueError('invalid call arm')
            if arm[0] != original:
                cheat_call.check_bypass(arm[0])
            pairs.append(edge if arm[0] == original else None)
        return pairs
    if isinstance(edges, dict) and set(edges) == {'stack_fields'}:
        from cheat_stack_fields import stack_field_words
        spec = edges['stack_fields']
        if (not isinstance(spec, dict) or set(spec) != {'frame', 'arms'}
                or not isinstance(spec['arms'], (list, tuple)) or len(spec['arms']) != len(variants)):
            raise ValueError('invalid stack field review')
        for arm, fields in zip(variants, spec['arms']):
            if tuple(arm) != stack_field_words(original, spec['frame'], fields):
                raise ValueError('stack field arm mismatch')
        return None
    if (not isinstance(edges, dict) or set(edges) != {'original', 'variants'}
            or not isinstance(edges['variants'], (tuple, list)) or len(edges['variants']) != len(variants)):
        raise ValueError('invalid branch annotations')
    pairs = [edges['original'], *edges['variants']]
    if all(pair is None for pair in pairs):
        raise ValueError('empty branch annotations')
    for arm, pair in zip([[original], *variants], pairs):
        if pair is None:
            _words(arm, 'straight-line arm')
            continue
        if (len(arm) != 1 or not isinstance(pair, (list, tuple)) or len(pair) != 2
                or any(type(address) is not int for address in pair)):
            raise ValueError('invalid direct branch arm')
        branch = decode_branch(arm[0], off)
        if tuple(pair) != (branch.target, branch.continuation):
            raise ValueError('reviewed edge mismatch')
        if text_end is not None and any(address + 4 > text_end for address in pair):
            raise ValueError('branch edge outside text')
    return pairs


def validate_group(group, program, binding, *, text_end=None):
    key, label, sites, meta = group
    if not isinstance(meta, dict) or set(meta) != {'choices', 'default_choice'}:
        raise ValueError('invalid choice metadata')
    cheat_choice.metadata_digest(key, label, **meta)
    if not isinstance(sites, (tuple, list)) or not sites:
        raise ValueError('missing variant sites')
    independent = len(sites) > 1 and all(
        isinstance(s, (tuple, list)) and len(s) == 5 and isinstance(s[4], dict)
        and _proof(s[4].get('independence')) and _call(s) == _call(sites[0]) for s in sites)
    planned = []
    for i, site in enumerate(sites):
        if not isinstance(site, (tuple, list)) or len(site) not in (4, 5):
            raise ValueError('invalid variant site')
        off, original, variants, snapshot = site[:4]
        if (not isinstance(variants, (list, tuple)) or len(variants) != len(meta['choices'])
                or any(not isinstance(words, (list, tuple)) or not 1 <= len(words) <= 16 for words in variants)):
            raise ValueError('invalid variant domain or length')
        if (not independent and len(site) == 5 and isinstance(site[4], dict)
                and 'independence' in site[4] and not _call(site)):
            raise ValueError('independent readers require a fully reviewed group')
        if len(sites) == 1 or independent:
            if snapshot is not None:
                raise ValueError('unexpected single-site snapshot')
        elif (not isinstance(snapshot, (list, tuple)) or len(snapshot) != 2
              or snapshot[0] != ('capture' if i == 0 else 'reuse')
              or type(snapshot[1]) is not int or not 0 <= snapshot[1] <= 4079
              or snapshot[1] != sites[0][3][1]):
            raise ValueError('invalid capture/reuse snapshot')
        pairs = reviewed_edges(site, text_end)
        # Only the straight-line projection goes through canonical_plan. Never
        # emit or hash this projection: the reviewed tuple owns all real words.
        if pairs:
            if pairs[0] is not None:
                original = 0xd503201f
            variants = [arm if pair is None else [0xd503201f] for arm, pair in zip(variants, pairs[1:])]
        if len(site) == 5 and 'local_flow' in site[4]:
            variants = [[0xd503201f] for _ in variants]  # validated above; projection only
        planned.append(dict(offset=off, original=original, variants=dict(enumerate(variants, 1))))
    # The canonical plan's default is the disabled selector (zero), not the
    # option chosen on enable. Preserve profile order and snapshots for hashing.
    canonical_plan(program, [dict(binding, id=key, sites=planned)])


def site_words(site, entry, selector, *, text_end=None):
    off, original, words = site[:3]
    if len(site) == 3:
        return cheat_switch.trampoline(off, entry, selector, original, words)
    # FAR entries precede the image. Translate all addresses by whole ADRP pages.
    shift = (-min(entry, 0) + 4095) & ~4095
    pairs = reviewed_edges(site, text_end)
    if _call(site):
        if type(text_end) is not int:
            raise ValueError('missing call bounds')
        # Dispatch addresses are biased for FAR, call lowering uses guest offsets.
        spec = {k: v for k, v in site[4]['call'].items() if k != 'evidence'}
        return cheat_switch.variant_trampoline(off + shift, entry + shift, selector + shift,
                original, words, snapshot=site[3], call=(shift, text_end, spec, site[4].get('predicates')))
    if pairs:
        if type(text_end) is not int or off + 4 > text_end:
            raise ValueError('branch needs executable text bounds')
        pairs = [None if pair is None else tuple(a + shift for a in pair) for pair in pairs]
    return cheat_switch.variant_trampoline(off + shift, entry + shift, selector + shift,
                                           original, words, snapshot=site[3], edges=pairs)


def descriptor(selector, title, main, bid, key, label, meta):
    if meta:
        return cheat_choice.descriptor(selector, title, main, bid, key, label, **meta)
    return f'# CHEAT_SWITCH\t{selector:#x}\t{title}\t{main}\t{bid}\t{key}\t{label}\n'
