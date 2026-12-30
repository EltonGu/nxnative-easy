"""Release-only orchestration for cheat feature selection and package audits."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path


def resolve_feature_txt(folder, build_id):
    """Find exactly one exact-BID TXT independent of filesystem case behavior."""
    folder = Path(folder)
    wanted = build_id[:16].casefold() + '.txt'
    try:
        matches = [p for p in folder.iterdir() if p.is_file() and p.name.casefold() == wanted]
    except FileNotFoundError:
        return None
    if len(matches) > 1:
        raise ValueError(f'ambiguous cheat TXT for build {build_id[:16]} in {folder}')
    return matches[0] if matches else None


PACKAGE_MODES = ('development', 'candidate', 'production')
PENDING = 'ios-build-patch-pending-test'
MARKER = 'Awaiting matching-build device validation and disabled-state restoration'


def filter_package_records(records: list[dict], *, platform: str, package_mode: str) -> tuple[list[dict], list[dict]]:
    """Partition classified IR, never promoting unknown statuses or orphaned groups."""
    if platform not in ('ios', 'mac') or package_mode not in PACKAGE_MODES:
        raise ValueError('invalid platform or package mode')
    allowed = {'mac-runtime-ready', 'mac-only', 'mac-data-ready', 'mac-code-ready'}
    if platform == 'ios':
        allowed = {'ios-runtime-ready', 'ios-build-patch-ready'}
        if package_mode != 'production':
            allowed.add(PENDING)
    rows = []
    for source in records:
        status = source.get('status')
        keep = source.get('platform', platform) == platform and status in allowed
        if status in (PENDING, 'ios-build-patch-ready') and source.get('backend', 'precompiled_switch') != 'precompiled_switch':
            keep = False
        row = dict(source, retained=keep)
        if keep and status == PENDING:
            row['marker'] = MARKER
        elif not keep and not row.get('reason'):
            row['reason'] = f'{status} excluded from {platform} {package_mode}'
        rows.append(row)
    while True:
        keys = {r.get('source_key') for r in rows if r['retained']}
        blocked = [r for r in rows if r['retained'] and not keys.issuperset(r.get('dependencies', []))]
        if not blocked:
            break
        for row in blocked:
            row.update(retained=False, reason='unavailable package dependency')
    return [r for r in rows if r['retained']], [r for r in rows if not r['retained']]


def candidate_notes(records):
    return [f"{r['source_key']}: {MARKER}" for r in records if r.get('retained') and r['status'] == PENDING]


def write_cheat_audit(path: Path, program: dict, records: list[dict], summary: dict) -> Path:
    """Write build diagnostics outside the immutable resource tree."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = dict(version=1, program=program, records=records, summary=summary,
                  candidate_notes=candidate_notes(records))
    path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    return path


def _apply_policy(draft, rows, rejected, package_mode):
    import cheat_features
    records = draft.pop('_ir_records') + draft.pop('_ir_rejected')
    kept, excluded = filter_package_records(records, platform=draft['platform'], package_mode=package_mode)
    allowed = {r['source_key'] for r in kept}
    draft['features'] = [f for f in draft['features'] if allowed.issuperset(f['payload']['records'])]
    retained = {key for f in draft['features'] for key in f['payload']['records']}
    # Removing one group changes the shared TXT digest for every surviving feature.
    data = ''.join(r['raw'] for r in rows if r['key'] in retained).encode()
    for feature in draft['features']:
        if feature['backend'] == 'data_vm':
            feature['payload']['sha256'] = sha256(data).hexdigest()
    files = cheat_features.filtered_files(draft, rows)
    draft['files'] = {name: sha256(blob).hexdigest() for name, blob in files.items()}
    refused = {r['key']: r for r in rejected}
    for row in kept + excluded:
        key = row['source_key']
        if key in refused:
            row['resolver_reason'] = refused[key]['reason']
        elif key not in retained:
            row.update(retained=False, reason=row.get('reason') or 'unused dependency')
            rejected.append(dict(row, key=key))
    return sorted(kept + excluded, key=lambda r: (r.get('ordinal') is None, r.get('ordinal')))


def prepare_release_features(program, sources, profile, txt_path, modules, destination, selection_path, rewrite_call, *, expected_path=None, audit_root=None, audit_after=None, diagnostic=print, package_mode='production', audit_path=None):
    """Resolve release features before rewrite, then stage and independently audit them."""
    import cheat_features
    from cheat_ir import audit_summary
    from tool_inputs import switch_inputs
    from cheat_package_check import audit_program, check_package_policy

    rows = []
    if txt_path is not None:
        try:
            rows = cheat_features.read_txt(Path(txt_path))
        except ValueError as exc:
            if 'invalid UTF-8 TXT excluded' not in str(exc):
                raise
            diagnostic(str(exc))
    draft, rejected = cheat_features.prepare(program, sources, profile, rows)
    destination = Path(destination)
    audit_path = Path(audit_path) if audit_path is not None else destination.with_name(destination.name + '.audit.json')
    if audit_path.resolve().is_relative_to(destination.resolve()):
        raise ValueError('audit report must be outside package resources')
    ir_records = _apply_policy(draft, rows, rejected, package_mode)
    selection = switch_inputs(draft)
    selection_path = Path(selection_path)
    selection_path.parent.mkdir(parents=True, exist_ok=True)
    selection_path.write_text(json.dumps(selection, sort_keys=True) + '\n', encoding='utf-8')
    digest = sha256(selection_path.read_bytes()).hexdigest()
    rewrite_call(selection_path, digest)
    draft['_filtered_files'] = cheat_features.filtered_files(draft, rows)
    draft['embed_tag'] = program.get('embed_tag', '')
    if destination.exists():
        import shutil
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = cheat_features.stage_features(program, draft, Path(modules), destination)
    expected = json.loads(manifest.read_text(encoding='utf-8'))
    audit = dict(audit_summary(ir_records), package_mode=package_mode,
                 retained=sum(r['retained'] for r in ir_records))
    write_cheat_audit(audit_path, dict(program, modules=draft['modules'], review_sha256=draft['review_sha256']),
                      ir_records, audit)
    check_package_policy(draft, json.loads(audit_path.read_text(encoding='utf-8')), package_mode)
    for note in candidate_notes(ir_records):
        diagnostic(note)
    if rejected:
        rejected_path = destination.parent / (destination.name + '.rejected.json')
        rejected_path.write_text(json.dumps(rejected, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')
    if expected_path is not None:
        expected_path = Path(expected_path)
        expected_path.parent.mkdir(parents=True, exist_ok=True)
        expected_path.write_text(json.dumps(expected, sort_keys=True, ensure_ascii=False) + '\n', encoding='utf-8')
    if audit_root is not None:
        audit_program(Path(audit_root), expected)
    if audit_after is not None:
        audit_after(expected_path, expected)
    return dict(draft=draft, expected=expected, expected_path=expected_path, manifest=manifest,
                rejected=rejected, audit=audit, audit_path=audit_path, audit_records=ir_records, selection=selection,
                digest=digest, resources=destination)


def release_feature_inputs(exefs, module_names, nro_inputs, title_id, main_build_id, platform, *, embed_tag='', arch='aarch64'):
    """Build the release identity and exact source map used by rewrite selection."""
    sources = {name: Path(exefs) / name for name in module_names}
    sources.update(nro_inputs or {})
    program = dict(title_id=f'{int(title_id):016X}' if not isinstance(title_id, str) else title_id.upper(),
                   main_build_id=main_build_id.lower(), platform=platform)
    if embed_tag:
        program['embed_tag'] = embed_tag
    if arch == 'arm32':
        program['arch'] = 'arm32'
    return program, sources
