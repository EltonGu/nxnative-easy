"""Generic, deterministic accounting for every discovered cheat source effect."""
from __future__ import annotations

import json
from pathlib import Path


def _source_files(discovery):
    rows = list(discovery.candidates)
    return sorted(rows, key=lambda row: (row.get('relative_path', ''), row.get('sha256', '')))


def _effect(row, *, ordinal, source_sha256, status, retained, reason, kind='source', semantic_role=None):
    result = dict(ordinal=ordinal, source_key=row, source_sha256=source_sha256,
                  kind=kind, status=status, retained=retained, reason=reason)
    if semantic_role is not None:
        result['semantic_role'] = semantic_role
    return result


def build_source_inventory(discovery, final_program: dict, txt_path: Path | None, *, rows=None, invalid_utf8=None) -> dict:
    """Account for discovered files and every parsed TXT row.

    This function records facts only. It never marks a row executable merely
    because its text parses; policy and IR results are merged by orchestration.
    """
    final_bid = str(final_program.get('main_build_id', '')).lower()
    final_prefix = final_bid[:16]
    files = _source_files(discovery)
    inventory = dict(version=1, source_present=bool(discovery.source_present),
                     source_files=files, final_identity=dict(final_program), effects=[])
    if not files and txt_path is None:
        return inventory

    selected = None
    if txt_path:
        txt_digest = None
        if invalid_utf8 is not None:
            txt_digest = invalid_utf8.source_sha256
        elif rows:
            txt_digest = rows[0].get('source_sha256')
        elif Path(txt_path).is_file():
            from hashlib import sha256
            txt_digest = sha256(Path(txt_path).read_bytes()).hexdigest()
        txt_bid = Path(txt_path).stem.upper()
        selected = next((f for f in files if f.get('path') == str(txt_path)), None)
        if selected is None:
            selected = next((f for f in files if f.get('source_bid') == txt_bid and
                             (not txt_digest or f.get('sha256') == txt_digest or f.get('staged_sha256') == txt_digest)), None)
    if txt_path is not None:
        try:
            import cheat_features
            if rows is None and invalid_utf8 is None:
                rows = cheat_features.read_txt(Path(txt_path))
        except cheat_features.InvalidUTF8 as exc:
            invalid_utf8 = exc
        if invalid_utf8 is not None:
            inventory['effects'] = [_effect('txt:source', ordinal=1,
                source_sha256=invalid_utf8.source_sha256, status='unsupported', retained=False,
                reason=str(invalid_utf8), kind='source_file')]
            return inventory
        source_digest = rows[0]['source_sha256'] if rows else (selected or {}).get('staged_sha256') or (selected or {}).get('sha256')
        source_bid = (selected or {}).get('source_bid') or (Path(txt_path).stem.upper() if txt_path else None)
        mismatch = bool(source_bid and source_bid.lower() != final_prefix)
        effects = []
        for row in rows:
            semantic_role = row.get('role', 'feature')
            kind = row.get('backend', 'data_vm')
            effects.append(_effect(row['key'], ordinal=row['ordinal'] + 1,
                source_sha256=row['source_sha256'], status='version_mismatch' if mismatch else 'awaiting_classification',
                retained=False, reason=(f'source BID {source_bid} does not match final BID {final_prefix}'
                                       if mismatch else 'awaiting classification'), kind=kind,
                semantic_role=semantic_role))
        inventory['effects'] = effects
        return inventory

    for file_row in files:
        bid = file_row.get('source_bid')
        mismatch = bool(bid and bid.lower() != final_prefix)
        inventory['effects'].append(_effect(
            f"file:{file_row.get('relative_path', '')}", ordinal=len(inventory['effects']) + 1,
            source_sha256=file_row.get('sha256'), status='version_mismatch' if mismatch else 'pending',
            retained=False, reason=(f'source BID {bid} does not match final BID {final_prefix}'
                                   if mismatch else 'source was not parsed'), kind='source_file'))
    return inventory


def merge_inventory_records(inventory: dict, records: list[dict]) -> dict:
    """Merge retained/rejected IR dispositions by stable source key."""
    by_key = {r.get('source_key', r.get('key')): r for r in records}
    for effect in inventory.get('effects', []):
        row = by_key.get(effect['source_key'])
        if row is None:
            continue
        # A source BID mismatch is a hard safety boundary. IR classification cannot
        # turn an unmatched source into a releasable effect.
        if effect.get('status') == 'version_mismatch':
            effect['retained'] = False
            effect['reason'] = effect.get('reason') or 'source BID mismatch'
            continue
        effect['retained'] = bool(row.get('retained'))
        effect['status'] = 'retained' if effect['retained'] else 'excluded'
        effect['reason'] = row.get('reason') or row.get('resolver_reason') or effect.get('reason')
        if row.get('backend'):
            effect['kind'] = row['backend']
    return inventory


def write_inventory_bundle(root: Path, inventory: dict) -> dict[str, Path]:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    paths = {name: root / name for name in ('source_inventory.json', 'coverage.json', 'pending.json', 'migration_report.md')}
    paths['source_inventory.json'].write_text(json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    effects = inventory.get('effects', [])
    coverage = dict(version=1, source_present=inventory.get('source_present', False),
                    source_count=len(effects), covered_ordinals=[e['ordinal'] for e in effects if e.get('retained')],
                    unresolved_ordinals=[e['ordinal'] for e in effects if e.get('status') in ('pending', 'awaiting_classification', 'version_mismatch')])
    paths['coverage.json'].write_text(json.dumps(coverage, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    pending = [e for e in effects if e.get('status') in ('pending', 'awaiting_classification', 'version_mismatch')]
    paths['pending.json'].write_text(json.dumps(pending, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    lines = ['# Cheat source migration report', '', f"Source present: {inventory.get('source_present', False)}", '']
    lines.extend(f"- {e['ordinal']} `{e['source_key']}`: {e['status']} — {e.get('reason') or ''}" for e in effects)
    paths['migration_report.md'].write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return paths
