"""Check each audited program against the source inventory in its trusted profile."""
import json
import re
import runpy
import sys
from pathlib import Path

from cheat_package_check import _load, check_package_policy


def check_source_coverage(profile, manifest, *, package_mode='production', app_root=None, output=None):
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
        check_package_policy(manifest, _load(Path(audit)), package_mode)
        check_source_coverage(profile, manifest, package_mode=package_mode,
                              app_root=None if preparing else app, output=output)
