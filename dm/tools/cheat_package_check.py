#!/usr/bin/env python3
"""Audit external TXT and built-in CHEAT_SWITCH content in a package tree."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BID_RE = re.compile(r"^[0-9A-Fa-f]{16}$")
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
        for line_no, raw in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if not raw.startswith("# CHEAT_SWITCH\t"):
                continue
            match = SWITCH_RE.fullmatch(raw)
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
    from cheat_orchestration import MARKER, PENDING, candidate_notes, filter_package_records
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
    kept, _ = filter_package_records(rows, platform=manifest['platform'], package_mode=package_mode)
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
    if report.get('candidate_notes') != candidate_notes(rows):
        raise ValueError('missing or stale candidate notes')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="work folder or unpacked app to inspect")
    parser.add_argument("--build-id", required=True, help="main NSO build ID, first 16 hex digits")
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
        result = audit(args.root, args.build_id)
    except (OSError, ValueError) as exc:
        print(f"cheat-package-check: ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"build={result['build_id']} mode={result['mode']} txt={result['txt_count']} switches={result['switch_count']}")
    for path in result["txt_files"]:
        print(f"txt={path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
