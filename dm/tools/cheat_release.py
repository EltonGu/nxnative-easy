"""Build-side checks for exact per-program cheat resources. No package self-enrollment."""
from copy import deepcopy
from hashlib import sha256
import os
from pathlib import Path
import re
import struct

from cheat_switch import digest, file_digest
import cheat_variant_binding as variants
from tool_inputs import switch_inputs

PAGE = 0x4000


def contained(root, relative):
    if root.is_symlink() or Path(relative).is_absolute() or '..' in Path(relative).parts:
        raise ValueError(f'unsafe resource {relative}')
    path = root
    for part in Path(relative).parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f'symlinked resource {relative}')
    return path


def release_guard():
    if os.environ.get('DM_CHEATS_ANY_BUILD') not in (None, '', '0'):
        raise ValueError('DM_CHEATS_ANY_BUILD forbidden for release')


def check_files(root, manifest):
    release_guard()
    tag = manifest.get('embed_tag', '')
    if tag and not re.fullmatch('p[0-9]+', tag):
        raise ValueError('invalid program tag')
    base = contained(root, tag)
    folder = contained(base, 'cheats')
    actual = {'cheats/'+p.name for p in folder.iterdir()} if folder.is_dir() else set()
    if actual != set(manifest['files']) or (folder.exists() and not folder.is_dir()):
        raise ValueError('unexpected or missing cheat files')
    for name, want in manifest['files'].items():
        path = contained(base, name)
        if not path.is_file() or file_digest(path) != want:
            raise ValueError(f'changed resource {name}')


def verify_sites(binary, hdr, feature, selector):
    patch = int(hdr['PATCH_OFF'], 16)
    start = patch if patch >= 0 else int(hdr['FILE_IMAGE_LEN'], 16)
    sites = feature.pop('_sites')
    payload = feature['payload']
    key = payload['records'][0].split(':')[-1]
    meta = variants.metadata(payload)
    group = (key, feature['label'], sites)
    if digest((*group, meta) if meta else group) != feature['source_sha256']:
        raise ValueError('switch site review mismatch')
    with binary.open('rb') as image:
        if patch >= 0:
            image.seek(selector)
            if image.read(1) != b'\0':
                raise ValueError('selector not initially off')
        for site in sites:
            if len(site) not in ((4, 5) if meta else (3,)):
                raise ValueError('wrong switch site shape')
            off = site[0]
            if not 0 <= off <= int(hdr['TEXT_END'], 16)-4:
                raise ValueError('site outside text')
            image.seek(off)
            branch = int.from_bytes(image.read(4), 'little')
            entry = off + ((branch & 0x1ffffff) - (branch & 0x2000000))*4
            if branch >> 26 != 5 or entry < patch:
                raise ValueError('missing switch branch')
            words = variants.site_words(site, entry, selector, text_end=int(hdr['TEXT_END'], 16))
            image.seek(start + entry - patch)
            if image.read(4*len(words)) != struct.pack(f'<{len(words)}I', *words):
                raise ValueError('wrong selector or on/off path')
    payload.update(key=key, selector=selector)


def verify_module(folder, name, bid, features, manifest):
    table = contained(folder, name+'.fixups.tsv')
    binary = contained(folder, name+'.patched.bin')
    headers, descriptors = {}, []
    for raw in table.read_bytes().splitlines(keepends=True):
        line = raw.removesuffix(b'\n').decode('utf-8')
        if any(c in line for c in '\0\v\f'):
            raise ValueError('invalid fixup control character')
        match = re.match(r'\s*#\s*(\S+)', line)
        if match and not line.startswith('# '+match[1]+'\t'):
            raise ValueError('noncanonical fixup header')
        if line.startswith('# CHEAT_SWITCH'):
            descriptors.append(raw)
        elif line.startswith('# '):
            key, value = line[2:].split(maxsplit=1)
            if key in headers and key in {'ARCH','BUILD_ID','CHEAT_PLAN','CHEAT_IMAGE','CHEAT_CHANGED','KEY_PAGE_OFF',
                                          'KEY_PAGE_SIZE','PATCH_OFF','TEXT_END','FILE_IMAGE_LEN','IMAGE_SIZE'}:
                raise ValueError(f'duplicate {key}')
            headers[key] = value
    if manifest.get('arch') == 'arm32':
        if headers.get('ARCH') not in ('32', '0x32') or headers.get('BUILD_ID') != bid or descriptors:
            raise ValueError('invalid translated module')
        translated = {ext: file_digest(contained(folder, name+'.'+ext))
                      for ext in ('bin','tr.bin','tr.idx')}
        return dict(fixups=file_digest(table), translated=translated), headers
    if 'ARCH' in headers or headers.get('BUILD_ID') != bid or headers.get('CHEAT_PLAN') != manifest['plan_sha256']:
        raise ValueError(f'stale module or selection: {name}')
    if len(descriptors) != len(features) or len(features) > 32:
        raise ValueError(f'unexpected descriptor count: {name}')
    for index, (line, feature) in enumerate(zip(descriptors, features)):
        page = int(headers['KEY_PAGE_OFF'], 16)+PAGE
        patch = int(headers['PATCH_OFF'], 16)
        end = patch if patch >= 0 else int(headers['IMAGE_SIZE'], 16)
        if (page % PAGE or int(headers['KEY_PAGE_SIZE'],16) != PAGE or page+PAGE > end or
                page-PAGE < int(headers['TEXT_END'],16) or 'BACK_OFF' in headers or
                {'FPS_STATE_OFF','FPS_CUT_MODE','LIQUID_RENDER_PERIOD','FPS_STARTUP_INTERVAL'} & headers.keys()):
            raise ValueError('invalid selector page')
        selector = page + index
        payload = feature['payload']
        key = payload['records'][0].split(':')[-1]
        meta = variants.metadata(payload)
        if meta:
            variants.validate_group((key, feature['label'], feature['_sites'], meta), manifest,
                                    dict(module=name, build_id=bid))
        expected = variants.descriptor(selector, manifest['title_id'], manifest['main_build_id'], bid,
                                       key, feature['label'], meta)
        if line != expected.encode('utf-8'):
            raise ValueError(f'wrong descriptor: {name} {key}')
        verify_sites(binary, headers, feature, selector)
        payload.update(resource=f'dm/{manifest.get("embed_tag", "")}/{table.name}'.replace('//','/'),
                       sha256=sha256(line).hexdigest())
    image_digest = file_digest(binary)
    if image_digest != headers.get('CHEAT_IMAGE'):
        raise ValueError(f'modified rewrite {name}')
    output = dict(fixups=file_digest(table), image=image_digest)
    if name == 'main' and manifest['platform'] == 'mac':
        output['changed'] = file_digest(contained(folder, 'main.changed.tsv'))
        if output['changed'] != headers.get('CHEAT_CHANGED'):
            raise ValueError('modified changed-word table')
    return output, headers


def inventory(folder, names, embedded, translated=False):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('missing or unsafe module directory')
    translated_names = names if translated and not embedded else set()
    for suffix, wanted in [('.fixups.tsv', names), ('.tr.bin', translated_names), ('.tr.idx', translated_names),
                           ('.patched.bin', set() if embedded or translated else names)]:
        if {p.name[:-len(suffix)] for p in folder.iterdir() if p.name.lower().endswith(suffix)} != wanted:
            raise ValueError(f'unexpected {suffix} inventory')


def late_modules(folder, late):
    table = contained(folder, 'nro.tsv')
    rows = {}
    if table.exists():
        for line in table.read_text().splitlines():
            if not line.strip() or line.startswith(('#', 'refused\t')):
                continue
            name, hash_, *_ = line.split('\t')
            if name in rows:
                raise ValueError('duplicate NRO')
            rows[name] = hash_.lower()
    if rows != late:
        raise ValueError('NRO source mismatch')
    return list(rows), file_digest(table) if table.exists() else None


def finalize_program(draft, modules, root):
    manifest = deepcopy(draft)
    check_files(root, manifest)
    names = {b['module']: b['build_id'] for b in manifest['modules']}
    if names.get('main') != manifest['main_build_id'] or len(names) != len(manifest['modules']):
        raise ValueError('wrong program modules')
    translated = manifest.get('arch') == 'arm32'
    if len(manifest['features']) > 256:
        raise ValueError(f'too many cheat features: {len(manifest["features"])} > 256')
    txt_records = {record for feature in manifest['features'] if feature.get('backend') == 'data_vm'
                   for record in feature.get('payload', {}).get('records', [])}
    if len(txt_records) > 256:
        raise ValueError(f'too many TXT records: {len(txt_records)} > 256')
    switch_count = sum(feature.get('backend') == 'precompiled_switch' for feature in manifest['features'])
    if len(txt_records) + switch_count > 256:
        raise ValueError(f'too many cheats for executor capacity: {len(txt_records)} TXT records + '
                         f'{switch_count} switches > 256')
    if translated and (manifest['features'] or manifest['files'] or manifest['_late']):
        raise ValueError('translated ARM32 is empty-only')
    inventory(modules, set(names), False, translated)
    late, manifest['nro_sha256'] = late_modules(modules, manifest.pop('_late'))
    manifest['plan_sha256'] = digest(switch_inputs(manifest))
    groups = {name: [] for name in names}
    for feature in manifest['features']:
        if not feature['bindings'] or any(b not in manifest['modules'] for b in feature['bindings']):
            raise ValueError('unverified feature binding')
        if feature['backend'] == 'precompiled_switch':
            binding, = feature['bindings']
            groups[binding['module']].append(feature)
        elif feature['backend'] == 'data_vm':
            payload = feature['payload']
            if manifest['files'].get(payload['resource']) != payload['sha256']:
                raise ValueError('filtered TXT mismatch')
            payload['meta_sha256'] = manifest['files'].get(payload['resource'][:-4]+'.meta.tsv')
        else:
            raise ValueError('unknown backend')
    outputs, layouts = {}, {}
    for name, bid in names.items():
        outputs[name], layouts[name] = verify_module(modules, name, bid, groups[name], manifest)
    manifest['outputs'] = outputs
    if manifest['platform'] == 'ios':
        from cheat_embed import expected_sections
        manifest['sections'] = expected_sections(modules, layouts, late, manifest.get('embed_tag',''))
    return manifest
