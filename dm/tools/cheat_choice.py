"""Canonical metadata for precompiled switches with selectable variants."""

from hashlib import sha256
import re


def _matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _id(value):
    return _matches(value, r'[a-z0-9_-]{1,32}')


def _label(value):
    return (isinstance(value, str) and value.isprintable() and value == value.strip()
            and 1 <= len(value.encode('utf-8')) <= 96)


def metadata_digest(key, label, default_choice, choices):
    """Hash the validated choice table as UTF-8 TSV; raise ValueError on invalid input."""
    if not _id(key) or not _label(label):
        raise ValueError('invalid switch key or label')
    if (not isinstance(choices, list) or not 1 <= len(choices) <= 255
            or type(default_choice) is not int or not 1 <= default_choice <= len(choices)):
        raise ValueError('invalid switch choices or default')
    rows = [f'{key}\t{label}\t{default_choice}\n']
    seen = set()
    for value, choice in enumerate(choices, 1):
        if (not isinstance(choice, dict) or choice.keys() != {'value', 'id', 'label'}
                or type(choice['value']) is not int or choice['value'] != value
                or not _id(choice['id']) or choice['id'] in seen or not _label(choice['label'])):
            raise ValueError('invalid switch choice entry')
        seen.add(choice['id'])
        rows.append(f'{value}\t{choice["id"]}\t{choice["label"]}\n')
    return sha256(''.join(rows).encode('utf-8')).hexdigest()


def descriptor(selector, title, main_bid, module_bid, key, label, default_choice, choices):
    """Emit one canonical fixups.tsv line for a precompiled switch with choices."""
    if (type(selector) is not int or not 0 <= selector < 1 << 64
            or not _matches(title, r'[0-9A-F]{16}')
            or not all(_matches(bid, r'[0-9a-f]{32}') for bid in (main_bid, module_bid))):
        raise ValueError('invalid switch selector or build identity')
    digest = metadata_digest(key, label, default_choice, choices)
    line = f'# CHEAT_SWITCH_V2\t{selector:#x}\t{title}\t{main_bid}\t{module_bid}\t{key}\t{digest}\n'
    if len(line) >= 256:  # ASCII-only line, including LF, leaves room for C's NUL.
        raise ValueError('switch descriptor too long')
    return line
