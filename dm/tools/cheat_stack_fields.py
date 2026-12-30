"""Build-time AArch64 stack-field overrides for one reviewed byte-load site."""


_STORES = {1: 0x39000000, 2: 0x79000000, 4: 0xB9000000}


def stack_field_words(stock, frame, overrides) -> tuple[int, ...]:
    """Emit the selected path after the dispatcher restores registers and SP.

    The caller reviews [start, end) against the original SP, including that
    stores cannot alias the replay load. Each (offset, width, unsigned value)
    is in bytes, naturally aligned and in ascending order. Only the load's
    destination is temporary; no instruction changes NZCV or SP.
    """
    if type(stock) is not int or not 0 <= stock < 2**32 or stock & 0xFFC00000 != 0x39400000:
        raise ValueError('expected LDRB Wt, [Xn, #imm12]')
    rt, rn = stock & 31, (stock >> 5) & 31
    if rt == rn or rt in (18, 31) or rn in (18, 31):
        raise ValueError('aliased or reserved load register')
    if not isinstance(frame, (tuple, list)) or len(frame) != 2:
        raise ValueError('expected a reviewed frame interval')
    start, end = frame
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= 4096 * 4:
        raise ValueError('invalid frame bounds')
    if not isinstance(overrides, (tuple, list)):
        raise ValueError('expected ordered stack fields')
    words = []
    for field in overrides:
        if not isinstance(field, (tuple, list)) or len(field) != 3 or not all(type(x) is int for x in field):
            raise ValueError('expected integer (offset, width, value)')
        offset, width, value = field
        if width not in _STORES or not 0 <= value < 1 << (8 * width):
            raise ValueError('unsupported width or unsigned value')
        if offset < start or offset + width > end:
            raise ValueError('field outside interval, overlapping or out of order')
        index, remainder = divmod(offset, width)
        if remainder or index >= 4096:
            raise ValueError('unaligned or unencodable SP displacement')
        start = offset + width
        words.append(0x52800000 | ((value & 0xFFFF) << 5) | rt)  # MOVZ Wt
        if value >> 16:
            words.append(0x72A00000 | ((value >> 16) << 5) | rt)  # MOVK Wt, LSL #16
        words.append(_STORES[width] | (index << 10) | (31 << 5) | rt)
    return (*words, stock)
