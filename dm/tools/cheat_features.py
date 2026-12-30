"""Build-time feature catalog. Reviews come from the trusted game profile only.

One resolve call covers one program and one original BID.txt (plus switches).
Keep the original candidates for staging: emit the union of payload.records
in source order, not one concatenation per feature (masters can be shared).
"""
from collections import defaultdict
import csv
from hashlib import sha256
from pathlib import Path
import re
import struct


_REGIONS = ('main', 'heap', 'alias', 'aslr', 'absolute')
_MAX_CHEAT_FEATURES = 256
_MAX_TXT_RECORDS = 256
# read_text in hle_cheats.c splits a header glued to a single whole word.
_HEADER = re.compile(rb'(?:^[ \t]*|(?<=[ \t\r\n][a-fA-F0-9]{8}))'
                     rb'(?:\[([^\]\r\n]+)\]|\{([^}\r\n]+)\})', re.M)
_PAIR = re.compile(r'(.+?)[ :_(\[\-]+(on|off)[)\]]?$', re.I)


def _decode(body, row, writers):
    """Conservative subset of hle_cheats.c. Never split a conditional or
    mistake an operand for an opcode. Registers survive entry boundaries;
    conditional writes and failed reads may leave an older producer live.
    """
    words = []
    for token in body.split():
        if not re.fullmatch(r'(?:[a-fA-F0-9]{8})+', token):
            return 'noncanonical TXT'
        words.extend(int(token[i:i+8], 16) for i in range(0, len(token), 8))
    if not words:
        return 'empty entry'
    blocks = []
    local = set()
    i = 0
    while i < len(words):
        w = words[i]
        op, t, m, r, mode, x = [(w >> n) & 15 for n in (28, 24, 20, 16, 12, 8)]
        if op in (0, 1, 5, 6, 7) and t not in (1, 2, 4, 8):
            return 'unsupported width'
        size = {0: 3 + (t == 8), 1: 3 + (t == 8), 2: 1, 4: 3,
                5: 2, 6: 3, 7: 2, 8: 1}.get(op)
        if w >> 24 in (0xC1, 0xC2):
            # Number saved registers 16..31 to track both register banks.
            single = w >> 24 == 0xC1
            action = (w >> 4) & 15 if single else m
            regs = [r] if single else [j for j in range(16) if w & (1 << j)]
            for dest in regs:
                src = x if single else dest
                if action not in (2, 3):
                    src += 0 if action == 1 else 16
                    if src not in local:
                        row['requires'].extend(k for k in writers[src] if k != row['key'])
                dest += 16 if action in (1, 2) else 0
                writers[dest].add(row['key'])
                if not blocks:
                    local.add(dest)
            i += 1
            continue
        if not size or i + size > len(words):
            return 'unsupported or truncated instruction'
        reads = []
        if op == 0:
            reads = [r]
        elif op == 1:
            if not 1 <= r <= 6:
                return 'unknown condition'
            if mode:
                reads = [x]
            blocks.append(False)
        elif op == 8:
            blocks.append(False)
        elif op == 2:
            if not blocks or t > 1 or (t and blocks[-1]):
                return 'invalid conditional'
            if t:
                blocks[-1] = True
            else:
                blocks.pop()
        elif op == 5:
            if mode > 3:
                return 'unknown load'
            reads = [r] if mode == 1 else [x] if mode else []
        elif op == 6:
            reads = [r] + ([(w >> 4) & 15] if x else [])
        elif op == 7:
            if mode > 4:
                return 'unknown arithmetic'
            reads = [r]
        for reg in reads:
            if reg not in local:
                row['requires'].extend(k for k in writers[reg] if k != row['key'])
        if op in (0, 1, 5, 6):
            indirect = op == 6 or (op == 5 and mode in (1, 2))
            offset = 0 if op == 6 else ((w & 255) << 32) | words[i+1]
            row['accesses'].append(dict(operation={0: 'store_static', 1: 'compare',
                5: 'load', 6: 'store_pointer'}[op], width=t, offset=offset,
                region=None if indirect else (_REGIONS[m] if m < 5 else 'main'),
                dynamic=indirect or any(reg in local or writers[reg] for reg in reads)))
        if op in (4, 5, 7) or (op == 6 and mode):
            writers[r].add(row['key'])
            if op == 4 and not blocks:
                local.add(r)
        i += size
    if blocks:
        return 'open conditional'
    return None


def _link(rows):
    masters = [r['key'] for r in rows if r['role'] == 'master']
    writers = defaultdict(set)
    names = defaultdict(list)
    pairs = defaultdict(list)
    for row in rows:
        names[row['label']].append(row)
        match = _PAIR.fullmatch(row['label'])
        if match:
            base, half = match.groups()
            pairs[base, half.lower()].append(row)
    for row in sorted(rows, key=lambda r: r['role'] != 'master'):
        if row['role'] != 'master':
            row['requires'].extend(masters)
        row['record_sha256'] = sha256(row['raw'].encode()).hexdigest()
        row['error'] = _decode(row.pop('body'), row, writers)
        row['requires'] = sorted(set(row['requires']))
        meta = row['metadata']
        kind = meta.get('kind')
        match = _PAIR.fullmatch(row['label'])
        if meta.get('pair'):
            peers = names[meta['pair']]
            off = kind == 'patch-off'
        elif match:
            base, half = match.groups()
            off = half.lower() == 'off'
            peers = pairs[base, 'on' if off else 'off']
        elif kind in ('patch-on', 'patch-off'):
            peers, off = [], kind == 'patch-off'
        else:
            continue
        if len(peers) != 1 or peers[0] is row or row['role'] == 'master':
            row['error'] = 'missing or ambiguous pair'
        else:
            row['pair'] = peers[0]['key']
            row['requires'].append(row['pair'])
            if off:
                row['role'] = 'restore'


class InvalidUTF8(ValueError):
    def __init__(self, path, source, error):
        super().__init__(f'invalid UTF-8 TXT excluded: {path}: {error}')
        self.path = path
        self.source_sha256 = sha256(source).hexdigest()


def read_txt(path: Path) -> list[dict]:
    source = path.read_bytes()
    text = source.removeprefix(b'\xef\xbb\xbf')
    try:
        text.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise InvalidUTF8(path, source, exc) from exc
    companion = path.with_suffix('.meta.tsv')
    meta = companion.read_bytes() if companion.exists() else None
    metadata = defaultdict(list)
    if meta is not None:
        lines = (s for s in meta.decode('utf-8-sig').splitlines() if not s.startswith('#'))
        for entry in csv.DictReader(lines, delimiter='\t', quoting=csv.QUOTE_NONE):
            if entry.get('kind') != 'unresolved':
                metadata[entry['name']].append(entry)
    headers = list(_HEADER.finditer(text))
    prefix = text[:headers[0].start()] if headers else text
    if prefix.strip() or b'\0' in text or b'\v' in text:
        raise ValueError('ambiguous TXT prefix or control character')
    rows = []
    counts = defaultdict(int)
    digest = sha256(source).hexdigest()
    meta_digest = sha256(meta).hexdigest() if meta is not None else None
    for i, header in enumerate(headers):
        label = (header[1] or header[2]).decode()
        start = header.start() + len(source) - len(text) if i else 0
        dup = counts[label]
        counts[label] += 1
        info = metadata[label][dup] if dup < len(metadata[label]) else {}
        end = headers[i+1].start() if i+1 < len(headers) else len(text)
        rows.append(dict(key=f'txt:{i}', id=f'txt-{digest[:16]}-{i}', ordinal=i,
                         name_ordinal=dup, label=label, backend='data_vm',
                         category=info.get('section') or '', metadata=info,
                         role='master' if header[2] else 'feature', requires=[], accesses=[],
                         source_sha256=digest, meta_sha256=meta_digest,
                         resource='cheats/' + path.name, raw=source[start:end + len(source) - len(text)].decode(),
                         body=text[header.end():end].decode()))
    _link(rows)
    return rows


def _hex(value, n):
    return isinstance(value, str) and re.fullmatch(f'[0-9a-fA-F]{{{n}}}', value)


def _known(value):
    return isinstance(value, str) and value.strip().lower() not in ('', 'unknown', 'none', 'n/a', '?')


def _verified(access, target, bindings, allow_code):
    if not isinstance(target, dict) or target.get('module') not in {b['module'] for b in bindings}:
        return False
    if target.get('kind') != 'data' and not (allow_code and target.get('kind') == 'code'
                                              and target['module'] == 'main'):
        return False
    if any(access[k] != target.get(k) for k in ('operation', 'width', 'offset')):
        return False
    if target.get('region') not in _REGIONS or access['region'] not in (None, target['region']):
        return False
    if target.get('alignment') != access['width'] or target.get('writable') is not True:
        return False
    if not all(_known(target.get(k)) for k in ('structure', 'lifetime', 'failure')):
        return False
    path = target.get('pointer_path')
    if access['dynamic']:
        return isinstance(path, list) and bool(path) and all(map(_known, path))
    return path == 'direct' and access['offset'] % access['width'] == 0


def _refusal(program, row, review, bindings):
    if row.get('error'):
        return row['error']
    if not _hex(row.get('source_sha256'), 64):
        return 'missing source digest'
    if not re.fullmatch(r'[\w.-]+(?:/[\w.-]+)*', row['resource']) or '..' in row['resource'].split('/'):
        return 'invalid resource'
    if row['backend'] == 'data_vm':
        if not bindings or bindings[0] != dict(module='main', build_id=program['main_build_id']):
            return 'missing main binding'
        if any(b not in program.get('modules', []) or not _hex(b.get('build_id'), 32)
               or not _known(b.get('module')) for b in bindings[1:]):
            return 'unverified module binding'
        if sha256(row['raw'].encode()).hexdigest() != row['record_sha256']:
            return 'modified record'
        if row['resource'].lower() != 'cheats/' + program['main_build_id'][:16].lower() + '.txt':
            return 'wrong TXT build'
        if program['platform'] == 'mac' and review is None:
            return None  # The host still checks every write against main.changed.tsv.
    elif row['backend'] == 'precompiled_switch':
        if any(row.get(k) != program[k] for k in ('title_id', 'main_build_id')):
            return 'wrong switch program'
        if not bindings or any(not _known(b.get('module')) or not _hex(b.get('build_id'), 32)
                               or (b['module'] == 'main' and b['build_id'] != program['main_build_id'])
                               or (b['module'] != 'main' and b not in program.get('modules', []))
                               for b in bindings):
            return 'wrong switch binding'
    else:
        return 'unknown backend'
    if not isinstance(review, dict) or not _known(review.get('id')):
        return 'missing review or stable ID'
    if any(review.get(k) != program[k] for k in ('title_id', 'main_build_id')) or (
            review.get('bindings') != bindings or review.get('executor') is not True or
            review.get('source_sha256') != row['source_sha256'] or
            review.get('meta_sha256') != row.get('meta_sha256')):
        return 'review identity, digest or executor mismatch'
    if row['backend'] == 'precompiled_switch':
        return None if _known(review.get('behavior')) else 'missing switch behavior'
    targets = review.get('targets')
    if not isinstance(targets, list) or len(targets) != len(row['accesses']):
        return 'incomplete targets'
    for access, target in zip(row['accesses'], targets):
        allow_code = program['platform'] == 'mac' and review.get('changed_words_checked') is True
        if not _verified(access, target, bindings, allow_code):
            return 'unverified data target'
    return None


def resolve(program: dict, candidates: list[dict], reviews: dict) -> tuple[dict, list[dict]]:
    if (program.get('platform') not in ('mac', 'ios') or not _hex(program.get('title_id'), 16)
            or not _hex(program.get('main_build_id'), 32)):
        raise ValueError('invalid program identity')
    main = [{'module': 'main', 'build_id': program['main_build_id']}]
    rows, reasons, ids, bindings = {}, {}, {}, {}
    for row in candidates:
        key = row['key']
        if key in rows and rows[key] != row:
            raise ValueError(f'conflicting record {key}')
        rows[key] = row
        review = reviews.get('records', {}).get(key)
        if isinstance(review, dict) and 'steps' in review:
            from cheat_variant_binding import metadata
            if row['backend'] != 'precompiled_switch':
                raise ValueError('steps require a choice switch')
            metadata(dict(row.get('choice_metadata', {}), steps=review['steps']))
        ident = (review or {}).get('id', row['id'])
        ids[key] = reviews.get('aliases', {}).get(ident, ident)
        bindings[key] = ((review or {}).get('bindings', main) if row['backend'] == 'data_vm'
                         else row.get('bindings'))
        reason = _refusal(program, row, review, bindings[key])
        if reason:
            reasons[key] = reason
        elif reviews.get('select', {}).get(ids[key], row['backend']) != row['backend']:
            reasons[key] = 'backend not selected'
        elif 'pair' in row:
            peer = next((p for p in candidates if p['key'] == row['pair']), {})
            if peer.get('pair') != key or peer['role'] == row['role']:
                reasons[key] = 'incomplete pair'

    # Remove invalid groups to a fixed point (including pair cycles).
    while True:
        before = len(reasons)
        for key, row in rows.items():
            for dep in row.get('requires', []):
                if dep not in rows or dep in reasons or rows[dep]['source_sha256'] != row['source_sha256']:
                    reasons.setdefault(key, f'unavailable dependency {dep}')
        if before == len(reasons):
            break
    features, retained = {}, set()
    for key, row in rows.items():
        if key in reasons or row.get('role', 'feature') != 'feature':
            continue
        group, pending = set(), [key]
        while pending:
            member = pending.pop()
            if member not in group:
                group.add(member)
                pending.extend(rows[member].get('requires', []))
        retained.update(group)
        keys = sorted(group, key=lambda k: rows[k].get('ordinal', 0))
        feature = dict(id=ids[key], label=row['label'], category=row['category'],
                       backend=row['backend'], bindings=bindings[key], source_sha256=row['source_sha256'],
                       payload=dict(resource=row['resource'], records=keys, sha256=None))
        if row['backend'] == 'precompiled_switch' and 'choice_metadata' in row:
            feature['payload'].update(row['choice_metadata'])
            review = reviews.get('records', {}).get(key) or {}
            if 'steps' in review:
                feature['payload']['steps'] = dict(review['steps'])
        if row['backend'] == 'data_vm':
            feature.update(ordinal=row['ordinal'], name_ordinal=row['name_ordinal'],
                           meta_sha256=row['meta_sha256'])
        if ids[key] in features and features[ids[key]] != feature:
            raise ValueError(f'conflicting eligible definitions for {ids[key]}')
        features[ids[key]] = feature
    filtered = ''.join(row['raw'] for row in sorted(rows.values(), key=lambda r: r.get('ordinal', 0))
                       if row['key'] in retained and row['backend'] == 'data_vm')
    digest = sha256(filtered.encode()).hexdigest()
    for feature in features.values():
        if feature['backend'] == 'data_vm':
            feature['payload']['sha256'] = digest
    txt_records = {key for feature in features.values() if feature['backend'] == 'data_vm'
                   for key in feature['payload']['records']}
    if len(txt_records) > _MAX_TXT_RECORDS:
        raise ValueError(f'too many TXT records: {len(txt_records)} > {_MAX_TXT_RECORDS}')
    switch_count = sum(feature['backend'] == 'precompiled_switch' for feature in features.values())
    if len(txt_records) + switch_count > _MAX_CHEAT_FEATURES:
        raise ValueError(f'too many cheats for executor capacity: {len(txt_records)} TXT records + '
                         f'{switch_count} switches > {_MAX_CHEAT_FEATURES}')
    if len(features) > _MAX_CHEAT_FEATURES:
        raise ValueError(f'too many cheat features: {len(features)} > {_MAX_CHEAT_FEATURES}')
    rejected = [dict(program, id=ids[k], key=k, backend=rows[k]['backend'], bindings=bindings[k],
                     reason=reasons.get(k, 'unused dependency')) for k in rows if k not in retained]
    return dict(program, version=1, features=list(features.values())), rejected


def _superseded_rows(program, rows, switches, reviews):
    """Reserve reviewed raw effects even if production later filters a pending switch."""
    owners = {}
    for switch in switches:
        review = reviews['records'].get(switch['key'])
        if not review or 'supersedes' not in review or _refusal(program, switch, review, switch['bindings']):
            continue
        claims = review['supersedes']
        if not isinstance(claims, list) or not claims:
            raise ValueError('invalid TXT supersession list')
        for claim in claims:
            if (not isinstance(claim, dict) or set(claim) != {'source_sha256', 'ordinal'} or
                    not _hex(claim['source_sha256'], 64) or type(claim['ordinal']) is not int or
                    not 0 <= claim['ordinal'] < _MAX_TXT_RECORDS):
                raise ValueError('invalid TXT supersession identity')
            key = (claim['source_sha256'].lower(), claim['ordinal'])
            if key in owners:
                raise ValueError('duplicate TXT supersession')
            owners[key] = switch['key']
    result = []
    for row in rows:
        owner = owners.get((row['source_sha256'], row['ordinal']))
        result.append(dict(row, error=f'superseded by {owner}') if owner else row)
    return result


def _mac_package_rows(rows, header, switches, reviews):
    """Apply package-only constraints before both resolver passes, leaving imports alone."""
    text, size = struct.unpack_from('<II', header, 0x14)
    ro, ro_size = struct.unpack_from('<II', header, 0x24)
    data, data_size, bss = struct.unpack_from('<III', header, 0x34)
    # main_rx_end() rounds up to the host page. Be safe on both 4K and 16K Macs.
    rx_end = (text + size + 0x3fff) & ~0x3fff
    spans = []
    if text == 0 and size and size <= ro <= ro + ro_size <= data and data + data_size + bss <= 1 << 32:
        spans = [(max(rx_end, ro), ro + ro_size), (max(rx_end, data), data + data_size + bss)]
    # Reserve exact-build sites even when the switch is still candidate-only:
    # production must not silently fall back to its original runtime patch.
    sites = {site[0] for switch in switches if not switch.get('error')
             and switch['bindings'][0]['module'] == 'main' for site in switch['sites']}

    def refusal(row):
        review = reviews['records'].get(row['key'])
        for access in row['accesses']:
            off, width = access['offset'], access['width']
            if access['region'] == 'main' and access['operation'].startswith('store') and any(
                    off < site + 4 and site < off + width for site in sites):
                return 'write overlaps precompiled switch site'
        if review is None and (not row['accesses'] or any(
                a['dynamic'] or a['region'] != 'main' or a['offset'] % a['width'] or not any(
                    lo <= a['offset'] and a['offset'] + a['width'] <= hi for lo, hi in spans)
                for a in row['accesses'])):
            return 'unreviewed Mac target outside proven writable main data'

    return [dict(row, error=row.get('error') or refusal(row)) for row in rows]


def prepare(program: dict, sources: dict, profile: dict, rows: list[dict]):
    """Release entry to resolve. Take module IDs from actual rewrite inputs, including NROs."""
    import cheat_switch
    modules, late = [], {}
    for name, path in sources.items():
        if not re.fullmatch(r'[a-zA-Z0-9_-]+', name):
            raise ValueError('unsafe rewrite name')
        with Path(path).open('rb') as source:
            header = source.read(0x60)
        if len(header) != 0x60:
            raise ValueError('short module header')
        if header[:4] != b'NSO0':
            if header[16:20] != b'NRO0' or name == 'main':
                raise ValueError('unknown module format')
            late[name] = cheat_switch.file_digest(path)
        if name == 'main':
            main_header = header
        modules.append(dict(module=name, build_id=header[64:80].hex()))
    if dict(module='main', build_id=program['main_build_id']) not in modules:
        raise ValueError('source main build mismatch')
    program = dict(program, modules=modules)
    switches, reviews = cheat_switch.catalog(program, profile)
    rows = _superseded_rows(program, rows, switches, reviews)
    if program['platform'] == 'mac':
        rows = _mac_package_rows(rows, main_header, switches, reviews)
    draft, rejected = resolve(program, rows + switches, reviews)
    from cheat_ir import classify_rows
    ir_records, ir_rejected = classify_rows(program, rows + switches, reviews, platform=program['platform'])
    # Review aliases and bindings refine the audit row without changing admission.
    for item in ir_records:
        review = reviews.get('records', {}).get(item['source_key'], {})
        if review.get('id'):
            item['id'] = reviews.get('aliases', {}).get(review['id'], review['id'])
        if review.get('bindings'):
            item['identity']['bindings'] = review['bindings']
    draft['_ir_records'] = ir_records
    draft['_ir_rejected'] = ir_rejected
    if program.get('arch') == 'arm32' and (draft['features'] or late):
        raise ValueError('translated ARM32 requires empty catalog and no NROs')
    draft['review_sha256'] = cheat_switch.digest(reviews)
    draft['_late'] = late
    by_key = {row['key']: row for row in switches}
    for feature in draft['features']:
        if feature['backend'] == 'precompiled_switch':
            key, = feature['payload']['records']
            feature['_sites'] = by_key[key]['sites']
    draft['files'] = {name: sha256(data).hexdigest() for name, data in filtered_files(draft, rows).items()}
    return draft, rejected


def filtered_files(draft: dict, rows: list[dict]) -> dict:
    """One copy per retained record, preserving source order and metadata association."""
    features = [f for f in draft['features'] if f['backend'] == 'data_vm']
    if not features:
        return {}
    keys = {k for f in features for k in f['payload']['records']}
    kept = [row for row in rows if row['key'] in keys]
    path = features[0]['payload']['resource']
    data = ''.join(r['raw'] for r in kept).encode()
    if len(kept) != len(keys) or any(f['payload']['sha256'] != sha256(data).hexdigest() or
                                     f['payload']['resource'] != path for f in features):
        raise ValueError('stale filtered TXT')
    files = {path: data}
    metadata = [r['metadata'] for r in kept if r['metadata']]
    if metadata:
        header = list(metadata[0])
        if None in header or any(not isinstance(v, str) for info in metadata for v in info.values()):
            raise ValueError('ambiguous cheat metadata')
        lines = ['\t'.join(header)] + ['\t'.join(info[k] for k in header) for info in metadata]
        files[path[:-4]+'.meta.tsv'] = ('\n'.join(lines)+'\n').encode()
    return files


def finalize(draft: dict, modules: Path, resources: Path) -> dict:
    """Verify stamped rewrite outputs and filtered files, before copying or embedding."""
    from cheat_release import finalize_program
    try:
        return finalize_program({k: v for k, v in draft.items() if not k.startswith('_ir_')},
                                Path(modules), Path(resources))
    except (OSError, KeyError, TypeError) as exc:
        raise ValueError(f'invalid release inputs: {exc}') from exc


def stage_features(program: dict, draft: dict, modules: Path, destination: Path) -> Path:
    """Finalize one program and stage only its retained resources and manifest.

    ``prepare`` callers may attach ``_filtered_files`` (a mapping of relative
    names to bytes) while the original candidate rows are still available.  The
    private value is deliberately not emitted in the manifest or package.
    """
    destination = Path(destination)
    tag = draft.get('embed_tag', program.get('embed_tag', ''))
    if tag and not re.fullmatch(r'p[0-9]+', tag):
        raise ValueError('invalid program tag')
    filtered = draft.pop('_filtered_files', {})
    try:
        for relative, data in filtered.items():
            rel = Path(relative)
            if rel.is_absolute() or '..' in rel.parts:
                raise ValueError(f'unsafe resource {relative}')
            out = destination / tag / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
        expected = finalize(draft, Path(modules), destination)
    finally:
        if filtered:
            draft['_filtered_files'] = filtered
    manifest = destination / 'dm' / tag / 'cheat_features.json'
    manifest.parent.mkdir(parents=True, exist_ok=True)
    import json
    manifest.write_text(json.dumps(expected, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')
    return manifest
