#!/usr/bin/env python3
"""Save game resource paths and keep Xcode's derived data on the game's drive.

Called after xcodegen. --stage-features copies only verified cheat resources.
"""
import getpass
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import shlex
import sys


def workspace_settings(workspace, derived):
    settings = Path(workspace) / 'xcuserdata' / f'{os.environ.get("USER") or getpass.getuser()}.xcuserdatad/WorkspaceSettings.xcsettings'
    values = plistlib.loads(settings.read_bytes()) if settings.exists() else {}
    # A workspace-wide custom product path overrides the per-game target paths.
    # Keep only the cache preference here; the targets own their product/intermediate paths.
    values.update(BuildLocationStyle='UseAppPreferences', DerivedDataLocationStyle='AbsolutePath',
                  DerivedDataCustomLocation=str(Path(derived).resolve()))
    for key in ('CustomBuildLocationType', 'CustomBuildProductsPath', 'CustomBuildIntermediatesPath'):
        values.pop(key, None)
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_bytes(plistlib.dumps(values))


def stage_features(app, source, programs):
    """Replace only owned resources in a cached build, never sync the app root."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
    from cheat_release import check_files, contained

    if app.suffix != '.app' or app.is_symlink() or not app.is_dir():
        raise ValueError(f'unexpected app destination: {app}')
    app = app.resolve()
    copies = []
    if source:
        root = Path(source)
        tags = ['']
        if programs:
            tags = ['p' + row.split('\t')[0] for row in Path(programs).read_text().splitlines()
                    if row and not row.startswith('#')]
            if 'p0' not in tags or not all(re.fullmatch(r'p[0-9]+', t) for t in tags):
                raise ValueError('invalid resource program list')
        for tag in tags:
            relative = Path('dm') / tag / 'cheat_features.json'
            manifest = json.loads(contained(root, relative).read_bytes())
            if manifest.get('embed_tag', '') != tag or manifest['platform'] != 'ios':
                raise ValueError(f'wrong feature manifest: {relative}')
            check_files(root, manifest)
            copies.append(relative)
            copies.extend(Path(tag) / name for name in manifest['files'])

    # Validate all cached paths before cleanup, including obsolete program slots.
    dm = contained(app, 'dm')
    slots = {''} | {p.name for parent in (app, dm) for p in parent.glob('p[0-9]*')
                    if re.fullmatch(r'p[0-9]+', p.name)}
    old = [(contained(app, Path('dm') / tag / 'cheat_features.json'),
            contained(app, Path(tag) / 'cheats')) for tag in slots]
    for relative in copies:
        contained(app, relative)
    for manifest, folder in old:
        manifest.unlink(missing_ok=True)
        if folder.exists():
            shutil.rmtree(folder)
    for relative in copies:
        dest = app / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, dest)


def main():
    ios, romfs, marker, shaders, msldir, aoc, derived, chain_h, *rest = sys.argv[1:]
    pso = rest[0] if rest else ''   # the pipeline archive made offline (build_ipa.sh, dm/gfx/tools/pso_offline.py), or none
    programs = rest[1:]   # a game of several programs: the table of each one's files (build_ipa.sh)
    ios = Path(ios)
    features = os.environ.get('DM_RESOURCE_FEATURES', '')
    expected = os.environ.get('DM_RESOURCE_FEATURES_EXPECTED', '')
    audit = os.environ.get('DM_RESOURCE_FEATURES_AUDIT', '')
    mode = os.environ.get('DM_RESOURCE_FEATURES_MODE', '')
    if any((expected, audit, mode)):
        if not features or mode not in ('production', 'candidate', 'development') or not expected or not audit:
            raise ValueError('cheat feature certification requires resources, expected manifest, policy audit, and package mode')
        for evidence in (expected, audit):
            if not Path(evidence).is_file():
                raise ValueError(f'missing cheat feature evidence: {evidence}')
    cheats_dir = Path(os.environ['DM_CHEATS_DIR']) if not features and os.environ.get('DM_CHEATS_DIR') else None
    paths = {
        'DM_RESOURCE_ROMFS': str(Path(romfs).resolve()),
        'DM_RESOURCE_MARKER': marker,
        'DM_RESOURCE_SHADERS': str(Path(shaders).resolve()),
        'DM_RESOURCE_MSLDIR': msldir,
        'DM_RESOURCE_AOC': str(Path(aoc).resolve()) if aoc and Path(aoc).is_dir() else '',
        'DM_RESOURCE_AOC_CHECKSUM': os.environ.get('DM_RESOURCE_AOC_CHECKSUM', 'NO'),
        'DM_RESOURCE_CHAIN_H': str(Path(chain_h).resolve()),   # dm/gfx/nvn/dmsh_chain.h, which the host is compiled with (one chain version for every game)
        'DM_RESOURCE_MODS': os.environ.get('DM_RESOURCE_MODS', ''),   # → <App>/mods/<NNN> in this order, which main.m layers over the RomFS (build_ipa.sh DM_IOS_ROMFS_OVERLAY)
        'DM_RESOURCE_PSO': str(Path(pso).resolve()) if pso and Path(pso).is_dir() else '',   # → <App>/pso, which the app hands the host as DM_PSO_BUNDLE
        'DM_RESOURCE_CHEATS': str(cheats_dir.resolve()) if cheats_dir and cheats_dir.is_dir() and any(cheats_dir.glob('*.txt')) else '',
        # Feature manifests and filtered payloads are staged independently of TXT globs.
        'DM_RESOURCE_FEATURES': str(Path(features).absolute()) if features else '',
        'DM_RESOURCE_FEATURES_EXPECTED': str(Path(expected).absolute()) if expected else '',
        'DM_RESOURCE_FEATURES_AUDIT': str(Path(audit).absolute()) if audit else '',
        'DM_RESOURCE_FEATURES_MODE': mode,
        # → <App>/cheats: the compiled <buildID>.txt files a build may ship (stage_resources.sh). Empty = ship none
        # what the identity line of a RomFS image names (stage_resources.sh with DM_COPY_ROMFS=NO writes <App>/romfs.id): title ID, display version, package version
        'DM_RESOURCE_TITLE': os.environ.get('GAME', ''),
        'DM_RESOURCE_VERSION': os.environ.get('DM_APP_VERSION', ''),
        'DM_RESOURCE_BUILD': os.environ.get('DM_RESOURCE_BUILD', ''),
        'DM_RESOURCE_PROGRAMS': str(Path(ios, programs[0]).resolve()) if programs else '',   # with it, the RomFS and shaders above are program 0's and stage_resources.sh takes the table
    }
    (ios / 'Gen/resources.env').write_text(
        '# Generated by build_ipa.sh; regenerate when the game or its drive changes.\n'
        + ''.join(f'{k}={shlex.quote(v)}\n' for k, v in paths.items()), encoding='utf-8')
    # Target build settings also pin products/intermediates here: command-line Xcode can
    # ignore the per-user workspace preference, and the app's resources are very large.
    with (ios / 'Gen/dm.xcconfig').open('a', encoding='utf-8') as config:
        config.write(f'DM_XCODE_OUTPUT_ROOT = {Path(derived).resolve()}\n')
    workspace_settings(ios / 'DmIOS.xcodeproj/project.xcworkspace', derived)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--stage-features']:
        stage_features(Path(sys.argv[2]), *sys.argv[3:])
    else:
        main()
