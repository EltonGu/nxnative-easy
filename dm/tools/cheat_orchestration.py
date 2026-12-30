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


def prepare_release_features(program, sources, profile, txt_path, modules, destination, selection_path, rewrite_call, *, expected_path=None, audit_root=None, audit_after=None, diagnostic=print):
    """Resolve release features before rewrite, then stage and independently audit them."""
    import cheat_features
    from cheat_ir import audit_summary
    from tool_inputs import switch_inputs
    from cheat_package_check import audit_program

    rows = []
    if txt_path is not None:
        try:
            rows = cheat_features.read_txt(Path(txt_path))
        except ValueError as exc:
            if 'invalid UTF-8 TXT excluded' not in str(exc):
                raise
            diagnostic(str(exc))
    draft, rejected = cheat_features.prepare(program, sources, profile, rows)
    selection = switch_inputs(draft)
    selection_path = Path(selection_path)
    selection_path.parent.mkdir(parents=True, exist_ok=True)
    selection_path.write_text(json.dumps(selection, sort_keys=True) + '\n', encoding='utf-8')
    digest = sha256(selection_path.read_bytes()).hexdigest()
    rewrite_call(selection_path, digest)
    draft['_filtered_files'] = cheat_features.filtered_files(draft, rows)
    draft['embed_tag'] = program.get('embed_tag', '')
    destination = Path(destination)
    if destination.exists():
        import shutil
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = cheat_features.stage_features(program, draft, Path(modules), destination)
    expected = json.loads(manifest.read_text(encoding='utf-8'))
    ir_records = draft.get('_ir_records', []) + draft.get('_ir_rejected', [])
    audit = audit_summary(ir_records)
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
                rejected=rejected, audit=audit, audit_records=ir_records, selection=selection,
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
