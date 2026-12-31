#!/usr/bin/env python3
"""Audit external TXT and built-in CHEAT_SWITCH content in a package tree."""
from __future__ import annotations

import argparse
import json
import struct
import re
import sys
from pathlib import Path

BID_RE = re.compile(r"^[0-9A-Fa-f]{16}$")
SWITCH_V2_RE = re.compile(
    r"^# CHEAT_SWITCH_V2\t0x(?:0|[1-9a-f][0-9a-f]{0,15})\t[0-9A-F]{16}\t"
    r"([0-9a-f]{32})\t[0-9a-f]{32}\t[a-z0-9_-]{1,32}\t[0-9a-f]{64}\n$"
)
SWITCH_RE = re.compile(
    r"^# CHEAT_SWITCH\t0x[0-9a-fA-F]+\t[0-9A-Fa-f]{16}\t"
    r"([0-9A-Fa-f]{32})\t[0-9a-fA-F]{32}\t[a-z0-9_-]{1,32}\t[^\t\r\n]+$"
)


def audit(root: Path, build_id: str) -> dict[str, object]:
    """Inspect *root* and raise ValueError for a release-invalid mismatch."""
    build_id = build_id.upper()
    if not BID_RE.fullmatch(build_id):
        raise ValueError(f"invalid main build ID: {build_id}")
    txt = sorted(p for p in root.rglob("*.txt") if p.is_file())
    txt_matches = [p for p in txt if p.stem.upper() == build_id]
    txt_mismatches = [p for p in txt if BID_RE.fullmatch(p.stem) and p.stem.upper() != build_id]
    if txt_mismatches:
        names = ", ".join(str(p.relative_to(root)) for p in txt_mismatches)
        raise ValueError(f"TXT cheats for another build are present: {names}")

    descriptors = []
    malformed = []
    for path in sorted(root.rglob("*.fixups.tsv")):
        if not path.is_file():
            continue
        for line_no, raw in enumerate(path.read_bytes().decode("utf-8", errors="replace").splitlines(keepends=True), 1):
            if not re.match(r"\s*#\s*CHEAT_SWITCH", raw):
                continue
            match = SWITCH_RE.fullmatch(raw.rstrip("\r\n")) or SWITCH_V2_RE.fullmatch(raw)
            if not match:
                malformed.append(f"{path.relative_to(root)}:{line_no}")
            elif not match.group(1).upper().startswith(build_id):
                raise ValueError(f"CHEAT_SWITCH main build mismatch at {path.relative_to(root)}:{line_no}")
            else:
                descriptors.append((path, line_no))
    if malformed:
        raise ValueError("malformed CHEAT_SWITCH descriptor(s): " + ", ".join(malformed))
    mode = "both" if txt_matches and descriptors else "external TXT" if txt_matches else "built-in CHEAT_SWITCH" if descriptors else "none"
    return {
        "build_id": build_id,
        "mode": mode,
        "txt_count": len(txt_matches),
        "switch_count": len(descriptors),
        "txt_files": [str(p.relative_to(root)) for p in txt_matches],
    }


def check_package_policy(manifest, report, package_mode):
    """Cross-check external classification against the actual executable record union."""
    from cheat_ir import audit_summary
    from cheat_orchestration import MAC_MARKER, MAC_PENDING, MARKER, PENDING, candidate_notes, filter_package_records
    program = report['program']
    if report['version'] != 1 or any(program.get(k, '') != manifest.get(k, '') for k in
            ('title_id', 'main_build_id', 'platform', 'embed_tag', 'modules', 'review_sha256')):
        raise ValueError('wrong cheat audit identity')
    rows = report['records']
    summary = report['summary']
    if summary.get('package_mode') != package_mode or any(summary.get(k) != v for k, v in audit_summary(rows).items()):
        raise ValueError('wrong cheat audit mode or totals')
    if 'retained' in summary and summary['retained'] != sum(r['retained'] for r in rows):
        raise ValueError('wrong retained count')
    kept, _ = filter_package_records(rows, platform=manifest['platform'], package_mode=package_mode,
                                     expected_identity=manifest)
    allowed = {r['source_key'] for r in kept}
    actual = {key: f['backend'] for f in manifest['features'] for key in f['payload']['records']}
    retained = {r['source_key'] for r in rows if r['retained']}
    if retained != set(actual) or not retained <= allowed or len(retained) != sum(r['retained'] for r in rows):
        raise ValueError('cheat audit retention mismatch')
    for row in rows:
        if not row['retained']:
            continue
        if row['backend'] != actual[row['source_key']] or not retained.issuperset(row.get('dependencies', [])):
            raise ValueError('cheat audit payload mismatch')
        if row['status'] == PENDING and (row.get('marker') != MARKER or row['backend'] != 'precompiled_switch'):
            raise ValueError('unmarked pending iOS build patch')
        if row['platform'] == 'mac' and row['backend'] == 'precompiled_switch' and row['status'] != MAC_PENDING:
            identity = row.get('identity', {})
            if (identity.get('title_id') != manifest.get('title_id') or
                    identity.get('main_build_id') != manifest.get('main_build_id') or
                    row.get('behavior_tested') is not True or
                    row.get('disabled_restore_tested') is not True or
                    row.get('validation_build_id') != manifest.get('main_build_id')):
                raise ValueError('Mac precompiled switch missing exact validation evidence')
        if row['status'] == MAC_PENDING:
            if row['backend'] != 'precompiled_switch' or row.get('marker') != MAC_MARKER:
                raise ValueError('unmarked pending Mac build patch')
            if package_mode != 'candidate':
                raise ValueError('pending Mac build patch is candidate-only')
    if report.get('candidate_notes') != candidate_notes(rows):
        raise ValueError('missing or stale candidate notes')
    # Legacy v1 reports predate discovery. Never accept a partially stripped
    # inventory or a stale summary on a discovery-aware report.
    if 'inventory' in report or any(k in summary for k in (
            'source_present', 'inventory_sha256', 'disposition_counts', 'unsupported_reasons')):
        from cheat_source_gate import check_inventory_coverage
        inventory = report.get('inventory')
        if not isinstance(inventory, dict):
            raise ValueError('missing cheat inventory')
        coverage = check_inventory_coverage(inventory, manifest, package_mode)
        if any(summary.get(k) != coverage[k] for k in (
                'source_present', 'inventory_sha256', 'disposition_counts', 'unsupported_reasons')):
            raise ValueError('wrong cheat inventory digest or totals')
        effects = inventory['effects']
        seen = set()
        for row in rows:
            if row.get('backend') == 'precompiled_switch':
                continue
            ordinal = row.get('ordinal')
            if (type(ordinal) is not int or ordinal in seen or not 1 <= ordinal <= len(effects)
                    or effects[ordinal - 1]['source_key'] != row.get('source_key')
                    or not row.get('source_sha256')
                    or effects[ordinal - 1].get('source_sha256') != row.get('source_sha256')):
                raise ValueError('unaccounted cheat audit source ordinal')
            seen.add(ordinal)
        if any(i not in seen for i, effect in enumerate(effects, 1)
               if effect.get('kind') == 'data_vm' or effect['source_key'] == 'txt:source'):
            raise ValueError('missing cheat audit source ordinal')
        return coverage


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def _load(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=_unique)


def _check_switch_lines(table, name, manifest):
    from hashlib import sha256
    import cheat_variant_binding as variants
    actual = [line for line in table.read_bytes().splitlines(keepends=True) if re.match(rb'\s*#\s*CHEAT_SWITCH', line)]
    index = 0
    for feature in manifest['features']:
        payload = feature['payload']
        meta = variants.metadata(payload)
        if feature['backend'] != 'precompiled_switch':
            if meta:
                raise ValueError('unexpected choices on data feature')
            continue
        binding, = feature['bindings']
        if binding['module'] != name:
            continue
        key = payload['key']
        bid = binding['build_id']
        line = variants.descriptor(payload['selector'], manifest['title_id'], manifest['main_build_id'],
                                   bid, key, feature['label'], meta).encode()
        if (index >= len(actual) or actual[index] != line or payload['records'] != [f'switch:{bid}:{key}']
                or sha256(actual[index]).hexdigest() != payload['sha256']):
            raise ValueError('switch payload mismatch')
        index += 1
    if index != len(actual):
        raise ValueError('switch descriptor mismatch')


def _audit_one(root, expected):
    from cheat_release import check_files, contained, inventory, file_digest, digest
    check_files(root, expected)
    tag = expected.get('embed_tag','')
    folder = contained(root, 'dm/'+tag)
    manifest = _load(contained(folder, 'cheat_features.json'))
    if digest(manifest) != digest(expected) or expected['version'] != 1:
        raise ValueError('manifest mismatch')
    embedded = expected['platform'] == 'ios'
    outputs = expected['outputs']
    inventory(folder, set(outputs), embedded, expected.get('arch') == 'arm32')
    for name, hashes in outputs.items():
        table = contained(folder, name+'.fixups.tsv')
        if file_digest(table) != hashes['fixups']:
            raise ValueError(f'changed fixups {name}')
        _check_switch_lines(table, name, manifest)
        if embedded:
            continue
        if name == 'main' and expected.get('arch') != 'arm32':
            if file_digest(contained(folder, 'main.changed.tsv')) != hashes['changed']:
                raise ValueError('changed Mac write guard')
        if expected.get('arch') == 'arm32':
            for ext, value in hashes['translated'].items():
                if file_digest(contained(folder, name+'.'+ext)) != value:
                    raise ValueError(f'changed translated module {name}')
        elif file_digest(contained(folder, name+'.patched.bin')) != hashes['image']:
            raise ValueError(f'changed module {name}')
    nro = contained(folder,'nro.tsv')
    if (file_digest(nro) if nro.exists() else None) != expected['nro_sha256']:
        raise ValueError('changed NRO table')
    txt = [x for x in expected['files'] if x.endswith('.txt')]
    switches = sum(f['backend']=='precompiled_switch' for f in expected['features'])
    return dict(build_id=expected['main_build_id'][:16].upper(), txt_files=txt, txt_count=len(txt),
                switch_count=switches, mode='strict')


def audit_program(root: Path, expected: dict) -> dict:
    """Audit one standalone program or every tagged program via {'programs': [manifest,...]}."""
    from cheat_release import contained
    try:
        root = Path(root)
        programs = expected.get('programs', [expected])
        if not programs:
            raise ValueError('empty program list')
        platform = programs[0]['platform']
        if platform not in ('mac', 'ios') or any(p['platform'] != platform for p in programs):
            raise ValueError('invalid or mixed program platforms')
        tags = [p.get('embed_tag', '') for p in programs]
        # The two hosts read different tables. Never accept the other host's
        # listing, even if both claim the same set of programs.
        mac = platform == 'mac'
        listing = contained(root, 'dm/programs.tsv' if mac else 'dm/programs.txt')
        alternate = contained(root, 'dm/programs.txt' if mac else 'dm/programs.tsv')
        if alternate.exists():
            raise ValueError('wrong platform program list')
        if listing.exists():
            indices = [line.split('\t', 1)[0] if mac else line for line in listing.read_text().splitlines()
                       if line and not line.startswith('#')]
            if not indices or indices[0] != '0':
                raise ValueError('program list must start with main')
            actual = ['' if mac and index == '0' else 'p' + index for index in indices]
        else:
            actual = ['']
        if tags != actual or len(tags) != len(set(tags)):
            raise ValueError('program list mismatch')
        if tags != [''] and not mac and (contained(root,'cheats').exists() or contained(root,'dm/cheat_features.json').exists()):
            raise ValueError('mixed tagged and untagged resources')
        if tags != [''] and not mac:
            for entry in contained(root, 'dm').iterdir():
                if entry.name.lower().endswith(('.bin', '.tr.idx', '.fixups.tsv', '.changed.tsv',
                                                '.cuts.tsv', '.obs.tsv', '.gates.tsv', '.exefs.tsv', 'nro.tsv')):
                    raise ValueError(f'untagged module resource {entry.name}')
        for parent in (root, contained(root,'dm')):
            if any(re.fullmatch('p[0-9]+',p.name) and p.name not in tags for p in parent.iterdir()):
                raise ValueError('unexpected program directory')
        results = [_audit_one(root,p) for p in programs]
        if platform == 'ios':
            from cheat_embed import verify_sections
            sections = {key:value for p in programs for key,value in p['sections'].items()}
            if len(sections) != sum(len(p['sections']) for p in programs):
                raise ValueError('overlapping program sections')
            verify_sections(root, sections)
        if len(results)==1:
            return results[0]
        return dict(build_id=','.join(r['build_id'] for r in results), mode='strict',
                    txt_count=sum(r['txt_count'] for r in results), switch_count=sum(r['switch_count'] for r in results),
                    txt_files=[tag+'/'+x for tag,r in zip(tags,results) for x in r['txt_files']])
    except (OSError, KeyError, TypeError, AttributeError, struct.error) as exc:
        raise ValueError(f'invalid release resources: {exc}') from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="work folder or unpacked app to inspect")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build-id', help='inventory only, first 16 hex digits (not release certification)')
    mode.add_argument('--expected-manifest', type=Path, help='independent finalized build manifest')
    parser.add_argument('--package-mode', choices=('production', 'development', 'candidate'))
    parser.add_argument('--cheat-audit', type=Path, help='independent coverage report for package policy')
    args = parser.parse_args(argv)
    if args.package_mode or args.cheat_audit:
        if not getattr(args, 'expected_manifest', None) or not args.cheat_audit:
            parser.error('package policy requires --expected-manifest and --cheat-audit')
        if args.cheat_audit.resolve().is_relative_to(args.root.resolve()):
            parser.error('cheat audit must come from outside package')
        try:
            expected = _load(args.expected_manifest)
            report = _load(args.cheat_audit)
            programs = expected.get('programs', [expected])
            reports = report.get('programs', [report])
            if len(reports) != len(programs):
                raise ValueError('wrong number of cheat audits')
            for manifest, audit_record in zip(programs, reports):
                check_package_policy(manifest, audit_record, args.package_mode or 'production')
        except (OSError, ValueError, KeyError, AttributeError, TypeError) as exc:
            print(f'cheat-package-check: ERROR: {exc}', file=sys.stderr)
            return 2
    try:
        if args.expected_manifest:
            if args.expected_manifest.resolve().is_relative_to(args.root.resolve()):
                raise ValueError('expected manifest must come from outside package')
            result = audit_program(args.root, _load(args.expected_manifest))
        else:
            result = audit(args.root, args.build_id)
            print('Inventory only; not release certification.')
    except (OSError, ValueError) as exc:
        print(f"cheat-package-check: ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"build={result['build_id']} mode={result['mode']} txt={result['txt_count']} switches={result['switch_count']}")
    for path in result["txt_files"]:
        print(f"txt={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
