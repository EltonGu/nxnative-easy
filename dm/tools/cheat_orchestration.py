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
MAC_MARKER = 'Awaiting matching-build device validation on Mac for statically reviewed precompiled switch'
MAC_PENDING = 'mac-build-patch-pending-test'


def filter_package_records(records: list[dict], *, platform: str, package_mode: str, expected_identity: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Partition classified IR, never promoting unknown statuses or orphaned groups."""
    if platform not in ('ios', 'mac') or package_mode not in PACKAGE_MODES:
        raise ValueError('invalid platform or package mode')
    allowed = {'mac-runtime-ready', 'mac-only', 'mac-data-ready', 'mac-code-ready'}
    if platform == 'mac' and package_mode == 'candidate':
        allowed.add(MAC_PENDING)
    if platform == 'ios':
        allowed = {'ios-runtime-ready', 'ios-build-patch-ready'}
        if package_mode != 'production':
            allowed.add(PENDING)
    rows = []
    for source in records:
        status = source.get('status')
        backend = source.get('backend')
        keep = source.get('platform', platform) == platform and status in allowed
        unreviewed_switch = (platform == 'ios' and backend == 'precompiled_switch'
                             and status == 'ios-runtime-ready')
        identity = source.get('identity', {})
        missing_patch_evidence = (platform == 'ios' and backend == 'precompiled_switch'
                                  and status == 'ios-build-patch-ready'
                                  and not (source.get('behavior_tested') is True
                                           and source.get('disabled_restore_tested') is True
                                           and source.get('validation_build_id') == identity.get('main_build_id')
                                           and identity.get('title_id') and identity.get('main_build_id')))
        mac_switch = platform == 'mac' and backend == 'precompiled_switch'
        identity_matches = (expected_identity is None or
                            (identity.get('title_id') == expected_identity.get('title_id') and
                             identity.get('main_build_id') == expected_identity.get('main_build_id')))
        missing_mac_evidence = (mac_switch and status != MAC_PENDING
                                and not (source.get('behavior_tested') is True
                                         and source.get('disabled_restore_tested') is True
                                         and source.get('validation_build_id') == identity.get('main_build_id')
                                         and identity.get('title_id') and identity.get('main_build_id')
                                         and identity_matches))
        if unreviewed_switch or missing_patch_evidence or missing_mac_evidence:
            keep = False
        if status in (PENDING, MAC_PENDING, 'ios-build-patch-ready') and source.get('backend', 'precompiled_switch') != 'precompiled_switch':
            keep = False
        row = dict(source, retained=keep)
        if keep and status in (PENDING, MAC_PENDING):
            row['marker'] = MAC_MARKER if status == MAC_PENDING else MARKER
        elif not keep and not row.get('reason'):
            row['reason'] = ('unreviewed iOS switch status' if unreviewed_switch else
                             'missing build-patch validation evidence' if missing_patch_evidence else
                             'missing Mac precompiled switch validation evidence' if missing_mac_evidence else
                             f'{status} excluded from {platform} {package_mode}')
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
    return [f"{r['source_key']}: {r.get('marker', MAC_MARKER if r['status'] == MAC_PENDING else MARKER)}"
            for r in records if r.get('retained') and r['status'] in (PENDING, MAC_PENDING)]


def cheat_build_summary(inventory: dict, audit: dict) -> str:
    """Build log and handoff only; exclusions are not player instructions."""
    from cheat_source_gate import inventory_summary
    facts = inventory_summary(inventory)
    summary = audit.get('summary', audit)
    counts = facts['disposition_counts']
    retained = summary.get('retained', counts.get('retained', 0))
    lines = [f"cheat source: source_present={str(facts['source_present']).lower()} "
             f"files={len(inventory.get('source_files', []))}",
             f"cheat effects: discovered={len(inventory['effects'])} " +
             ' '.join(f'{key}={counts[key]}' for key in sorted(counts)),
             f"cheat package: retained={retained} mode={summary.get('package_mode', 'unknown')}"]
    if facts['source_present'] and not retained:
        lines.append('No source effects were packaged.')
    lines.extend(f"Unsupported or excluded: {reason}" for reason in facts['unsupported_reasons'])
    return '\n'.join(lines)


def write_cheat_audit(path: Path, program: dict, records: list[dict], summary: dict, *, inventory=None) -> Path:
    """Write build diagnostics outside the immutable resource tree."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    report = dict(version=1, program=program, records=records, summary=summary,
                  candidate_notes=candidate_notes(records))
    if inventory is not None:
        from cheat_source_gate import inventory_summary
        report['inventory'] = inventory
        report['summary'] = dict(summary, **inventory_summary(inventory))
    path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    return path


def _verify_source_snapshot(discovery, txt_path, parsed_digest):
    """Locate staged source by identity but authorize only original discovery digest."""
    txt_path = Path(txt_path)
    txt_bid = txt_path.stem.upper()
    discovered = next((r for r in discovery.candidates if r.get('path') == str(txt_path)), None)
    if discovered is None:
        discovered = next((r for r in discovery.candidates
                           if r.get('source_bid') == txt_bid and
                           (r.get('sha256') == parsed_digest or r.get('staged_sha256') == parsed_digest)), None)
    if discovered is None:
        raise ValueError(f'cheat source is not present in discovery: {txt_path}')
    from hashlib import sha256
    original_path = Path(discovered.get('path', ''))
    if not original_path.is_file() or sha256(original_path.read_bytes()).hexdigest() != discovered.get('sha256'):
        raise ValueError(f'source changed during cheat preparation: {original_path}')
    if discovered.get('sha256') != parsed_digest:
        raise ValueError(f'source changed during cheat preparation: {txt_path}')
    return discovered


def _apply_policy(draft, rows, rejected, package_mode):
    import cheat_features
    records = draft.pop('_ir_records') + draft.pop('_ir_rejected')
    kept, excluded = filter_package_records(records, platform=draft['platform'], package_mode=package_mode,
                                            expected_identity=draft)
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


def prepare_release_features(program, sources, profile, txt_path, modules, destination, selection_path, rewrite_call, *, expected_path=None, audit_root=None, audit_after=None, diagnostic=print, package_mode='production', audit_path=None, source_discovery=None):
    """Resolve release features before rewrite, then stage and independently audit them."""
    import cheat_features
    from cheat_ir import audit_summary
    from tool_inputs import switch_inputs
    from cheat_package_check import audit_program, check_package_policy

    destination = Path(destination)
    audit_path = Path(audit_path) if audit_path is not None else destination.with_name(destination.name + '.audit.json')
    if audit_path.resolve().is_relative_to(destination.resolve()):
        raise ValueError('audit report must be outside package resources')
    rows = []
    inventory = None
    inventory_paths = {}
    if txt_path is not None:
        try:
            rows = cheat_features.read_txt(Path(txt_path))
        except cheat_features.InvalidUTF8 as exc:
            # No trustworthy row boundaries: account for the entire source once.
            failure = dict(source_key='txt:source', label=exc.path.name, ordinal=None,
                           source_sha256=exc.source_sha256, platform=program['platform'],
                           backend='data_vm', status='unsupported-static', retained=False, reason=str(exc))
            summary = dict(audit_summary([failure]), package_mode=package_mode, retained=0)
            from cheat_inventory import build_source_inventory, write_inventory_bundle
            from cheat_discovery import SourceDiscovery
            discovery = source_discovery or SourceDiscovery(True, [{"path": str(txt_path), "relative_path": Path(txt_path).name,
                "source_bid": Path(txt_path).stem.upper() if len(Path(txt_path).stem) == 16 else None,
                "sha256": exc.source_sha256}], [], [], Path(txt_path).parent)
            inventory = build_source_inventory(discovery, program, Path(txt_path))
            inventory_paths = write_inventory_bundle(audit_path.parent / (destination.name + '.inventory'), inventory)
            write_cheat_audit(audit_path, program, [failure], summary, inventory=inventory)
            diagnostic(str(exc))
            raise
    draft, rejected = cheat_features.prepare(program, sources, profile, rows)
    ir_records = _apply_policy(draft, rows, rejected, package_mode)
    from cheat_inventory import build_source_inventory, merge_inventory_records, write_inventory_bundle
    discovery = source_discovery
    if discovery is None:
        from cheat_discovery import SourceDiscovery
        source_row = {"path": str(txt_path), "relative_path": Path(txt_path).name,
                      "source_bid": Path(txt_path).stem.upper(), "sha256": rows[0]['source_sha256']} if txt_path and rows else None
        discovery = SourceDiscovery(bool(txt_path), [source_row] if source_row else [],
                                    [source_row] if source_row else [], [], Path(txt_path).parent if txt_path else destination)
    if txt_path is not None and rows:
        parsed_digest = rows[0]['source_sha256']
        _verify_source_snapshot(discovery, txt_path, parsed_digest)
    inventory = merge_inventory_records(build_source_inventory(discovery, program, Path(txt_path) if txt_path else None, rows=rows), ir_records)
    inventory['source_count'] = len(rows) if txt_path is not None else len(inventory['effects'])
    inventory['retained_switches'] = sorted(r['source_key'] for r in ir_records
                                            if r['retained'] and r['backend'] == 'precompiled_switch')
    inventory_paths = write_inventory_bundle(audit_path.parent / (destination.name + '.inventory'), inventory)
    draft['embed_tag'] = program.get('embed_tag', '')
    audit = dict(audit_summary(ir_records), package_mode=package_mode,
                 retained=sum(r['retained'] for r in ir_records))
    write_cheat_audit(audit_path, dict(program, modules=draft['modules'], review_sha256=draft['review_sha256']),
                      ir_records, audit, inventory=inventory)
    report = json.loads(audit_path.read_text(encoding='utf-8'))
    audit = report['summary']
    diagnostic(cheat_build_summary(inventory, audit))
    try:
        check_package_policy(draft, report, package_mode)
    except ValueError as exc:
        raise ValueError(f"{exc}; review {inventory_paths['source_inventory.json']}") from exc
    selection = switch_inputs(draft)
    selection_path = Path(selection_path)
    selection_path.parent.mkdir(parents=True, exist_ok=True)
    selection_path.write_text(json.dumps(selection, sort_keys=True) + '\n', encoding='utf-8')
    digest = sha256(selection_path.read_bytes()).hexdigest()
    rewrite_call(selection_path, digest)
    draft['_filtered_files'] = cheat_features.filtered_files(draft, rows)
    if destination.exists():
        import shutil
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = cheat_features.stage_features(program, draft, Path(modules), destination)
    expected = json.loads(manifest.read_text(encoding='utf-8'))
    check_package_policy(expected, json.loads(audit_path.read_text(encoding='utf-8')), package_mode)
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
                digest=digest, resources=destination, inventory=inventory, inventory_paths=inventory_paths)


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
