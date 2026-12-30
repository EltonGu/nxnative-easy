"""Independent checks of gen_embed.py's page slices, packed NRO index and Mach-O sections."""
from hashlib import sha256
import plistlib
import re
import struct

from cheat_release import contained, PAGE


def _aligned(size):
    return (size+PAGE-1) & -PAGE


def _hash_range(source, offset, length, h):
    source.seek(offset)
    while length:
        chunk = source.read(min(length, 1 << 20))
        if not chunk:
            raise ValueError('truncated module or section')
        h.update(chunk)
        length -= len(chunk)


def expected_sections(folder, layouts, late, tag):
    hashes, sizes, index = {}, {}, bytearray()
    for name in [n for n in layouts if n not in late] + late:
        header = layouts[name]
        if 'ARCH' in header:
            for key, ext in ((f'__TEXT,__dm{tag}{name}tr','tr.bin'),
                             (f'__DM{tag}{name}W,__img','bin'), (f'__DATA,__dm{tag}{name}ix','tr.idx')):
                path = contained(folder, name+'.'+ext)
                length = path.stat().st_size
                if not length:
                    raise ValueError('empty translated module')
                sizes[key] = _aligned(length) if ext == 'tr.bin' else length
                hashes[key] = sha256()
                with path.open('rb') as source:
                    _hash_range(source, 0, length, hashes[key])
                hashes[key].update(bytes(sizes[key]-length))
            continue
        text = _aligned(int(header['TEXT_END'],16))
        patch = int(header['PATCH_OFF'],16)
        start = patch if patch >= 0 else int(header['FILE_IMAGE_LEN'],16)
        back = int(header.get('BACK_LEN','0'),16)
        path = folder/(name+'.patched.bin')
        size = path.stat().st_size
        end = _aligned(size)
        if not text <= start <= size-back or start % PAGE or back % PAGE or (back and name in late):
            raise ValueError('invalid embed layout')
        stem = tag + ('_nro_' if name in late else name)
        sections = [f'__TEXT,__dm{stem}x0', f'__DM{tag}{"_NRO_" if name in late else name}W,__img',
                    f'__TEXT,__dm{stem}x1', f'__TEXT,__dm{stem}x2']
        bounds = [0,text,start,end-back] + ([end] if back else [])
        if name in late:
            index.extend(struct.pack('<32s', name.encode()))
        with path.open('rb') as source:
            for key, lo, hi in zip(sections,bounds,bounds[1:]):
                if name in late:
                    index.extend(struct.pack('<QQ', sizes.get(key,0), hi-lo))
                h = hashes.setdefault(key, sha256())
                _hash_range(source, lo, min(hi,size)-lo, h)
                h.update(bytes(max(hi-size,0)))
                sizes[key] = sizes.get(key,0)+hi-lo
    if index:
        key = f'__DATA,__dm{tag}_nro_tab'
        hashes[key], sizes[key] = sha256(index), len(index)
    return {k: dict(size=sizes[k], sha256=h.hexdigest()) for k,h in hashes.items() if sizes[k]}


def verify_sections(root, expected):
    with contained(root,'Info.plist').open('rb') as source:
        executable = plistlib.load(source)['CFBundleExecutable']
    if '/' in executable:
        raise ValueError('invalid executable name')
    remaining = dict(expected)
    with contained(root,executable).open('rb') as source:
        magic, cpu, _, _, count, size, _, _ = struct.unpack('<8I',source.read(32))
        if magic != 0xfeedfacf or cpu != 0x100000c or size > 1 << 24:
            raise ValueError('expected thin arm64 Mach-O')
        commands = source.read(size)
        file_size = source.seek(0, 2)
        pos = 0
        for _ in range(count):
            cmd, length = struct.unpack_from('<II', commands, pos)
            if length < 8 or pos+length > size:
                raise ValueError('bad Mach-O command')
            if cmd == 0x19:  # LC_SEGMENT_64
                segment = commands[pos+8:pos+24].rstrip(b'\0')
                vm, vmsize, fileoff, filesize = struct.unpack_from('<4Q', commands, pos+24)
                nsects, = struct.unpack_from('<I',commands,pos+64)
                if length != 72+80*nsects:
                    raise ValueError('bad Mach-O section list')
                for i in range(nsects):
                    sect, seg, addr, n, off = struct.unpack_from('<16s16sQQI',commands,pos+72+80*i)
                    key = (seg.rstrip(b'\0')+b','+sect.rstrip(b'\0')).decode()
                    if key not in expected:
                        if n and re.fullmatch(r'__TEXT,__dm.*(?:x[012]|tr)|__DM.*W,__img|__DATA,__dm.*(?:ix|_nro_tab)', key):
                            raise ValueError(f'unexpected embedded section {key}')
                        continue
                    if key not in remaining or seg.rstrip(b'\0') != segment or n != remaining[key]['size']:
                        raise ValueError(f'bad embedded section {key}')
                    alignment = 8 if segment == b'__DATA' else PAGE
                    if (addr % alignment or off % alignment or vm % PAGE or fileoff % PAGE
                            or fileoff+filesize > file_size or vm+vmsize > 1 << 64
                            or not vm <= addr <= vm+vmsize-n or not fileoff <= off <= fileoff+filesize-n
                            or addr-vm != off-fileoff):
                        raise ValueError(f'invalid embedded mapping {key}')
                    h = sha256()
                    _hash_range(source,off,n,h)
                    if h.hexdigest() != remaining.pop(key)['sha256']:
                        raise ValueError(f'changed embedded section {key}')
            pos += length
        if remaining or pos != size:
            raise ValueError(f'missing sections or invalid commands: {list(remaining)}')
