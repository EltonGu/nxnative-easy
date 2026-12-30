"""One reviewed main-NSO word per candidate. Only patch_nso writes code."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

import cheat_switch
import nso


class InstructionRefusal(ValueError):
    """The exception text is the static audit reason."""


def _safe(word):
    # Only NOP, ADD/SUB immediate and MOVZ to ordinary integer registers.
    # No flags, SP, platform register, frame/link register or memory effects.
    if type(word) is not int or not 0 <= word <= 0xffffffff:
        return False
    if word == 0xd503201f:
        return True
    if word & 31 in (18, 29, 30, 31):
        return False
    if word & 0x7f800000 == 0x52800000:
        return bool(word >> 31 or not word & (1 << 22))
    return word & 0x3f800000 == 0x11000000 and (word >> 5) & 31 not in (18, 29, 30, 31)


def _check_site(sites):
    if (not isinstance(sites, list) or len(sites) != 1 or not isinstance(sites[0], list)
            or len(sites[0]) != 3):
        raise InstructionRefusal('single instruction site required')
    off, original, enabled = sites[0]
    if type(off) is not int or off < 0 or off % 4:
        raise InstructionRefusal('invalid instruction alignment')
    if not isinstance(enabled, list) or len(enabled) != 1:
        raise InstructionRefusal('single replacement word required')
    if (not _safe(original) or not _safe(enabled[0]) or original == enabled[0]
            or (enabled[0] != 0xd503201f and (enabled[0] ^ original) & 0x8000001f)):
        raise InstructionRefusal('unsupported instruction preservation')


def _check_feature(key, label, source):
    if (not isinstance(key, str) or not re.fullmatch('[a-z0-9_-]{1,32}', key)
            or not isinstance(label, str) or not label.strip() or not label.isprintable()
            or len(label.encode()) > 96 or not isinstance(source, str)
            or not re.fullmatch('[0-9a-f]{64}', source)):
        raise InstructionRefusal('invalid feature identity')


def checked_group(row, module, occupied):
    if not isinstance(row, dict):
        raise InstructionRefusal('invalid IR')
    identity = row.get('identity') or {}
    bid = module.build_id[:16].hex()
    title = os.path.basename(os.environ.get('DM_GAME', '').rstrip('/')).upper()
    if (not re.fullmatch('[0-9A-F]{16}', title) or not isinstance(identity, dict)
            or identity.get('title_id') != title or identity.get('main_build_id') != bid
            or identity.get('bindings') != [dict(module='main', build_id=bid)]):
        raise InstructionRefusal('wrong title/main/module identity')
    key, label = row.get('id'), row.get('label')
    _check_feature(key, label, row.get('source_sha256'))
    ops = row.get('operations')
    if not isinstance(ops, list) or len(ops) != 1 or not isinstance(ops[0], dict):
        raise InstructionRefusal('single instruction required')
    op = ops[0]
    if (op.get('operation') != 'instruction_replace' or op.get('dynamic', False) is not False
            or any(obj.get(k) for obj in (row, op) for k in ('conditions', 'key_trigger', 'dependencies', 'conflicts'))):
        raise InstructionRefusal('not an unconditional static replacement')
    if op.get('module') != 'main':
        raise InstructionRefusal('wrong module identity')
    off = op.get('offset')
    if type(off) is not int or off % 4:
        raise InstructionRefusal('invalid instruction alignment')
    if op.get('region') != 'text' or not 0 <= off <= module.text_end - 4:
        raise InstructionRefusal('outside executable text')
    original, enabled = op.get('expected_words'), op.get('replacement_words')
    if op.get('width') != 4 or not all(isinstance(w, list) and len(w) == 1 for w in (original, enabled)):
        raise InstructionRefusal('single expected and replacement word required')
    if struct.unpack_from('<I', module.image, off)[0] != original[0]:
        raise InstructionRefusal('changed original word')
    if ('main', off) in occupied:
        raise InstructionRefusal('selected site conflict')
    sites = [[off, original[0], enabled]]
    _check_site(sites)
    return [key, label, sites]


def validate_instruction_sites(ir_record: dict, module: object, occupied: set[tuple[str, int]]) -> tuple[bool, str]:
    try:
        checked_group(ir_record, module, occupied)
    except InstructionRefusal as exc:
        return False, str(exc)
    return True, ''


def descriptor_group(program, item):
    if (not isinstance(program, dict) or not isinstance(item, dict)
            or not isinstance(program.get('title_id'), str) or not isinstance(program.get('main_build_id'), str)
            or not isinstance(program.get('modules'), list)
            or any(not isinstance(b, dict) or 'build_id' not in b for b in program['modules'])):
        raise InstructionRefusal('invalid generated program or descriptor')
    title, bid = program['title_id'], program['main_build_id']
    binding = dict(module='main', build_id=bid)
    group = [item.get('feature_id'), item.get('label'), item.get('sites')]
    _check_feature(group[0], group[1], item.get('source_sha256'))
    _check_site(group[2])
    selector = item.get('selector')
    if (not re.fullmatch('[0-9A-F]{16}', title) or not re.fullmatch('[0-9a-f]{32}', bid)
            or (item.get('title_id'), item.get('main_build_id'), item.get('module_build_id')) != (title, bid, bid)
            or item.get('module') != 'main' or [b for b in program['modules'] if b['build_id'] == bid] != [binding]
            or type(selector) is not int or selector <= 0 or selector % 0x4000
            or item.get('group_sha256') != cheat_switch.digest(group)):
        raise InstructionRefusal('invalid generated descriptor identity or sites')
    line = f'# CHEAT_SWITCH\t{selector:#x}\t{title}\t{bid}\t{bid}\t{group[0]}\t{group[1]}\n'
    if item.get('payload_sha256') != sha256(line.encode()).hexdigest():
        raise InstructionRefusal('invalid generated payload digest')
    return (title, bid, bid), group


def _check_changed(path, bid, off):
    if not path.exists():
        return
    try:
        with path.open() as table:
            if table.readline().rstrip('\n') != f'# BUILD_ID\t{bid}':
                raise ValueError
            for line in table:
                start, size = (int(s, 0) for s in line.split())
                if start < 0 or size <= 0 or (start | size) % 4:
                    raise ValueError
                if start <= off < start + size:
                    raise InstructionRefusal('rewriter changed or moved word')
    except InstructionRefusal:
        raise
    except (OSError, ValueError) as exc:
        raise InstructionRefusal('invalid changed metadata') from exc


def build_instruction_switch(ir_record: dict, module_path: Path, output_dir: Path, *,
                             selected_sites: set[tuple[str, int]] | None = None) -> dict:
    """Build in a dedicated candidate directory; never replace a previous rewrite."""
    from cheat_release import verify_module
    try:
        if module_path.name != 'main':
            raise InstructionRefusal('wrong module identity')
        module = nso.read(module_path)
        key, label, sites = group = checked_group(ir_record, module, selected_sites or set())
        bid = module.build_id[:16].hex()
        title = ir_record['identity']['title_id']
        try:
            serialized = json.dumps(ir_record, allow_nan=False)
        except (TypeError, ValueError, RecursionError) as exc:
            raise InstructionRefusal('invalid IR serialization') from exc
        baseline = output_dir / 'main.changed.tsv'
        _check_changed(baseline, bid, sites[0][0])
        if any(path != baseline for path in output_dir.glob('main.*')):
            raise InstructionRefusal('candidate output conflict')
        source = cheat_switch.digest(group)
        plan = dict(platform='ios', title_id=title, main_build_id=bid, review_sha256=ir_record['source_sha256'],
                    switches=[dict(module='main', build_id=bid, key=key, source_sha256=source)])
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=output_dir) as tmp:
            folder = Path(tmp)
            selection, candidate = folder / 'plan.json', folder / 'candidate.json'
            selection.write_text(json.dumps(plan))
            candidate.write_text(serialized)
            result = subprocess.run([sys.executable, '-B', Path(__file__).with_name('patch_nso.py'),
                                     module_path, folder, 'main', bid, selection, candidate], capture_output=True)
            if result.returncode:
                reason = 'switch conflict' if b'generated switch conflict' in result.stderr else 'rewriter refused switch'
                raise InstructionRefusal(reason)
            payload = dict(records=[f'switch:{bid}:{key}'])
            feature = dict(label=label, source_sha256=source, _sites=sites, payload=payload)
            verify_module(folder, 'main', bid, [feature], dict(plan, plan_sha256=cheat_switch.digest(plan)))
            for path in folder.glob('main.*'):
                if path.name == baseline.name and baseline.exists():
                    continue  # This is caller-supplied input, not a previous candidate.
                path.rename(output_dir / path.name)
        return dict(feature_id=key, label=label, module='main', title_id=title, main_build_id=bid,
                    module_build_id=bid, selector=payload['selector'], sites=sites, group_sha256=source,
                    source_sha256=ir_record['source_sha256'], payload_sha256=payload['sha256'])
    except InstructionRefusal:
        raise
    except (ValueError, KeyError, OSError) as exc:
        raise InstructionRefusal('invalid module or unverified switch output') from exc
