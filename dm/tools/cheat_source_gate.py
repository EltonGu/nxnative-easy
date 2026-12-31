"""Check each audited program against discovery and optional trusted profile coverage."""
from collections import Counter
from hashlib import sha256
import json
import re
import runpy
import sys
from pathlib import Path

from cheat_package_check import _load, check_package_policy


def inventory_summary(inventory):
    """Hash the same serialized snapshot as the external inventory bundle."""
    data = json.dumps(inventory, ensure_ascii=False, sort_keys=True, indent=2) + '\n'
    rows = inventory['effects']
    reasons = {r['reason'].strip() for r in rows if r.get('status') in ('unsupported', 'excluded')
               and isinstance(r.get('reason'), str) and r['reason'].strip()}
    return dict(source_present=inventory['source_present'], inventory_sha256=sha256(data.encode()).hexdigest(),
                disposition_counts=dict(Counter(r.get('status') for r in rows)),
                unsupported_reasons=sorted(reasons))


class UnresolvedInventory(ValueError):
    def __init__(self, report):
        self.report = report
        super().__init__(f"pending or unaccounted source ordinals: {report['unresolved_ordinals']}")


def check_inventory_coverage(inventory: dict, manifest: dict, package_mode: str) -> dict:
    """Reconcile one-based source ordinals with the executable record union."""
    from cheat_orchestration import PACKAGE_MODES
    rows = inventory.get('effects')
    if package_mode not in PACKAGE_MODES or not isinstance(rows, list):
        raise ValueError('invalid inventory or package mode')
    if inventory.get('source_present') is not bool(rows) or (not rows and inventory.get('source_files')):
        raise ValueError('unaccounted source inventory')
    identity = inventory.get('final_identity', {})
    if any(identity[k] != manifest.get(k, '') for k in ('title_id', 'main_build_id', 'platform', 'embed_tag')
           if k in identity):
        raise ValueError('wrong inventory identity')
    if inventory.get('source_count', len(rows)) != len(rows):
        raise ValueError('unaccounted source ordinal count')
    actual = {key for f in manifest['features'] for key in f['payload']['records']}
    # Profile switches have no TXT ordinal. Their independent IR evidence is
    # verified by check_package_policy, including when there is no TXT at all.
    switches = set(inventory.get('retained_switches', []))
    if not switches <= {key for f in manifest['features'] if f.get('backend') == 'precompiled_switch'
                        for key in f['payload']['records'] if key.startswith('switch:')}:
        raise ValueError('inventory switch retention mismatch')
    seen = set()
    pending = []
    for ordinal, row in enumerate(rows, 1):
        if not isinstance(row, dict) or type(row.get('ordinal')) is not int or row['ordinal'] != ordinal:
            raise ValueError(f'unaccounted or duplicate source ordinal: {ordinal}')
        key = row.get('source_key')
        if not isinstance(key, str) or not key.strip() or key in seen or key in switches:
            raise ValueError(f'invalid or duplicate source key at ordinal {ordinal}')
        seen.add(key)
        status, reason = row.get('status'), row.get('reason')
        retained = status == 'retained'
        explained = (status in ('unsupported', 'excluded') and isinstance(reason, str)
                     and reason.strip() not in ('', 'awaiting classification'))
        if (row.get('retained') is not retained or retained != (key in actual)
                or not (retained or explained)):
            pending.append(ordinal)
    extra = actual - seen - switches
    if extra:
        raise ValueError(f'retained records absent from inventory: {sorted(extra)}')
    report = dict(inventory_summary(inventory), source_count=len(rows), package_mode=package_mode,
                  unresolved_ordinals=pending, packaged_unresolved_ordinals=pending)
    if pending:
        raise UnresolvedInventory(report)
    return report


def check_source_coverage(profile, manifest, *, package_mode='production', app_root=None, output=None, inventory_report=None):
    """A profile can require complete adaptation for named full builds and platforms.

    The hook owns reviewed source-to-choice mappings, never release authority.
    Its inventory is independent of the packaged features and the retained IR.
    """
    path = Path(profile) / 'coverage.py'
    if not path.exists():
        return None
    original = sys.path[:]
    try:
        sys.path.insert(0, str(path.parent))
        hook = runpy.run_path(str(path))
        builds = hook.get('REQUIRED_SOURCE_BUILDS', {})
        if manifest['platform'] not in builds.get(manifest['main_build_id'], ()):
            return None
        inventory = hook.get('required_source_rows')
        reconcile = hook.get('reconcile_source_coverage')
        if not callable(inventory) or not callable(reconcile):
            raise ValueError(f'{path}: missing required source coverage hook')
        rows = inventory()
        if not isinstance(rows, list) or not rows or any(
                not isinstance(row, dict) or type(row.get('ordinal')) is not int or row['ordinal'] != i
                for i, row in enumerate(rows, 1)):
            raise ValueError(f'{path}: invalid source inventory')
        digest = rows[0].get('source_digest')
        if not isinstance(digest, str) or not re.fullmatch('[0-9a-fA-F]{64}', digest) or any(
                row.get('source_digest') != digest for row in rows):
            raise ValueError(f'{path}: inconsistent source digest')
        gameplay = [r['ordinal'] for r in rows if r.get('role') != 'global_restore']
        resets = [r['ordinal'] for r in rows if r.get('role') == 'global_restore']
        report = reconcile(rows, manifest)
    finally:
        sys.path[:] = original
    covered = report.get('covered_gameplay_ordinals')
    unresolved = report.get('unresolved_ordinals')
    if not isinstance(covered, list) or not isinstance(unresolved, list):
        raise ValueError(f'{path}: invalid source coverage report')
    native_reset = False
    verified = report.get('reset_covered') is True
    # The candidate exception is proven from the host, not the manifest or a
    # source label. It never changes the profile's behavior/test evidence.
    if resets and not verified and package_mode == 'candidate' and app_root is not None:
        from cheat_reset_proof import packaged_reset_available
        native_reset = packaged_reset_available(app_root) is True
    missing = sorted(set(gameplay) - set(covered))
    pending = set(unresolved) | set(missing)
    if native_reset:
        pending.difference_update(resets)
    elif not verified:
        pending.update(resets)
    if inventory_report is not None:
        report = dict(report, inventory=inventory_report)
        # Native reset proof can clear a profile gap, never a TXT omission.
        pending.update(inventory_report['unresolved_ordinals'])
        report['unresolved_ordinals'] = sorted(set(unresolved) | set(inventory_report['unresolved_ordinals']))
    report = dict(report, source_digest=digest, source_count=len(rows), package_mode=package_mode,
                  title_id=manifest['title_id'], main_build_id=manifest['main_build_id'],
                  platform=manifest['platform'], embed_tag=manifest.get('embed_tag', ''),
                  candidate_packaged_reset=native_reset, packaged_unresolved_ordinals=sorted(pending),
                  release_authorized=False)
    if output is not None:
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    status = ('not required' if not resets else 'verified' if verified else
              'packaged, behavior pending' if native_reset else 'missing')
    print(f"cheat coverage {manifest['title_id']} {report['embed_tag'] or 'main'} {package_mode}: "
          f"{len(gameplay) - len(missing)}/{len(gameplay)} gameplay, reset: {status}, source SHA256 {digest}")
    if covered != gameplay or report.get('missing_gameplay_ordinals') != []:
        raise ValueError(f'{path}: missing gameplay choices or inconsistent source coverage: {missing}')
    if resets and not (verified or native_reset):
        raise ValueError(f'{path}: missing verified reset capability')
    if pending:
        raise ValueError(f'{path}: unresolved source ordinals: {sorted(pending)}')
    return report


def check_final_policy(root, expected, inputs, package_mode, *, preparing=False):
    """Recheck external audits and required coverage after audit_program verified manifest equality."""
    programs = expected.get('programs', [expected])
    if not programs or len(programs) != len(inputs):
        raise ValueError('wrong number of program cheat audits')
    for manifest, (audit, profile) in zip(programs, inputs):
        app = Path(root).parent.parent if manifest['platform'] == 'mac' else Path(root)
        output = Path(audit).with_suffix('.coverage.json')
        if output.is_symlink() or Path(audit).resolve().is_relative_to(app.resolve()):
            raise ValueError('cheat audit must be external to package')
        try:
            generic = check_package_policy(manifest, _load(Path(audit)), package_mode)
        except UnresolvedInventory as exc:
            generic = exc.report
        profile_report = check_source_coverage(profile, manifest, package_mode=package_mode,
                                               app_root=None if preparing else app, output=output,
                                               inventory_report=generic)
        if generic is None:
            raise ValueError('missing source inventory in final cheat audit')
        if profile_report is None:
            output.write_text(json.dumps(generic, indent=2, sort_keys=True) + '\n', encoding='utf-8')
            if generic['unresolved_ordinals']:
                raise UnresolvedInventory(generic)
