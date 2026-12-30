"""Auditable intermediate representation for release cheat classification.

This layer is deliberately additive: the legacy manifest is still produced by
``cheat_features.resolve``.  IR records retain source ordinals and stable IDs
so audit reports can account for every input row exactly once.
"""
from collections import Counter


IOS_RUNTIME_READY = 'ios-runtime-ready'
MAC_DATA_READY = 'mac-data-ready'
MAC_CODE_READY = 'mac-code-ready'
UNSUPPORTED_STATIC = 'unsupported-static'

_OPERATION_NAMES = {
    'store_static': 'data_write',
    'store_pointer': 'data_write',
    'load': 'load',
    'compare': 'compare',
}


def _operation(row, *, code=False):
    accesses = row.get('accesses') or []
    result = []
    for access in accesses:
        operation = access.get('operation')
        if operation not in _OPERATION_NAMES:
            return None
        normalized = dict(access)
        normalized['operation'] = _OPERATION_NAMES[operation]
        if code or row.get('metadata', {}).get('kind') == 'code' or row.get('kind') == 'code':
            normalized['operation'] = 'instruction_replace'
        result.append(normalized)
    if row.get('backend') == 'precompiled_switch':
        result = [dict(operation='instruction_replace')]
    return result


def _base(row, program, platform, status, reason=None, operations=None):
    return {
        'id': row.get('id'),
        'label': row.get('label', ''),
        'ordinal': row.get('ordinal'),
        'backend': row.get('backend'),
        'status': status,
        'reason': reason,
        'platform': platform,
        'identity': {
            'title_id': program.get('title_id'),
            'main_build_id': program.get('main_build_id'),
            'bindings': row.get('bindings'),
        },
        'source_sha256': row.get('source_sha256'),
        'operations': operations if operations is not None else (_operation(row) or []),
        'dependencies': sorted(set(row.get('requires', []))),
        'conflicts': sorted(set(row.get('conflicts', []))),
        'source_key': row.get('key'),
    }


def classify_rows(program: dict, rows: list[dict], reviews: dict, *, platform: str):
    """Return normalized ``(records, rejected)`` IR rows.

    Classification delegates admission and exact identity checks to the
    existing resolver. Any row not admitted, malformed operation, or unknown
    backend is retained in the report as fail-closed ``unsupported-static``.
    """
    if platform not in ('ios', 'mac'):
        raise ValueError('invalid platform')
    import cheat_features

    effective = dict(program, platform=platform)
    source_keys = [row.get('key') for row in rows]
    duplicate_keys = {key for key in source_keys if source_keys.count(key) > 1}
    ids = [row.get('id') for row in rows]
    duplicate_ids = {ident for ident in ids if ident and ids.count(ident) > 1}
    unique_rows = []
    for row in rows:
        if row.get('key') not in {item.get('key') for item in unique_rows}:
            unique_rows.append(row)
    draft, resolver_rejected = cheat_features.resolve(effective, unique_rows, reviews or {})
    rejected_by_key = {item.get('key'): item for item in resolver_rejected}
    accepted = {
        key
        for feature in draft.get('features', [])
        for key in feature.get('payload', {}).get('records', [])
    }
    records, rejected = [], []
    for row in rows:
        key = row.get('key')
        review = (reviews or {}).get('records', {}).get(key, {})
        target_kinds = {target.get('kind') for target in review.get('targets', [])}
        if len(target_kinds.intersection({'code', 'data'})) > 1:
            rejected.append(_base(row, effective, platform, UNSUPPORTED_STATIC,
                                 'mixed code and data targets'))
            continue
        if key in duplicate_keys:
            rejected.append(_base(row, effective, platform, UNSUPPORTED_STATIC, 'duplicate source key'))
            continue
        if row.get('id') in duplicate_ids:
            rejected.append(_base(row, effective, platform, UNSUPPORTED_STATIC, 'duplicate stable ID'))
            continue
        code = target_kinds == {'code'}
        op = _operation(row, code=code)
        if not op:
            item = _base(row, effective, platform, UNSUPPORTED_STATIC, 'unknown operation')
            rejected.append(item)
            continue
        if key in accepted:
            if platform == 'ios' and code:
                rejected.append(_base(row, effective, platform, UNSUPPORTED_STATIC,
                                     'code target unsupported on ios', operations=op))
                continue
            status = MAC_CODE_READY if platform == 'mac' and code else (
                MAC_DATA_READY if platform == 'mac' else IOS_RUNTIME_READY)
            records.append(_base(row, effective, platform, status, operations=op))
            continue
        source = rejected_by_key.get(key, {})
        reason = source.get('reason') or row.get('error') or 'not admitted'
        rejected.append(_base(row, effective, platform, UNSUPPORTED_STATIC, reason))
    return records, rejected


def audit_summary(records: list[dict]) -> dict:
    """Count IR rows by platform and status for an auditable build report."""
    by_status = Counter(item.get('status') for item in records)
    by_platform = Counter(item.get('platform') for item in records)
    by_platform_status = Counter((item.get('platform'), item.get('status')) for item in records)
    return {
        'total': len(records),
        'by_status': dict(sorted(by_status.items())),
        'by_platform': dict(sorted(by_platform.items())),
        'by_platform_status': {
            f'{platform}:{status}': count
            for (platform, status), count in sorted(by_platform_status.items())
        },
    }
