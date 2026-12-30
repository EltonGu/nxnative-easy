"""Violet 4.0.0, item source rows 59–60. Static candidate only."""

_BID = '709bfd66115298640155fcc4979dba15'


def items(identity):
    if identity != ('01008F6008C5E000', _BID, _BID):
        raise ValueError('items requires Violet 4.0.0 main')
    # W20 is the VM instruction fetched from X27 (42C9C), not an item ID.
    # Both helpers match 020502A3: opcode 0x23, dst 5, operands 5 and 2.
    # Other scripts might use the same instruction. Inventory exclusivity,
    # caps and save behavior are unproven; Off cannot undo prior mutations.
    # The integer path loads X8 at 42D08 and stores X8 to [X22] at 42D10.
    # Keep both; replace only the subtraction, without BL or helper caves.
    stock = 0xCB080148
    mask = [0xF81F0FF0,                 # STR X16,[SP,#-16]!
            0x52805470, 0x72A040B0,     # W16 = 0x020502A3
            0x4A100290,                 # EOR W16,W20,W16 (zero extended)
            0xCB1003F0,                 # NEG X16,X16
            0x93608210]                 # SBFX X16,X16,#32,#1: -1 iff different
    restore = 0xF84107F0                # LDR X16,[SP],#16
    # No flag-setting instructions. Match zeros the subtrahend in #59;
    # #60 computes ((stock - 990) & mask) + 990, modulo 2**64.
    keep = [*mask, 0x8A100108, stock, restore]
    set990 = [*mask, stock, 0xD10F7908, 0x8A100108, 0x910F7908, restore]
    site = (0x00042D0C, stock, [keep, set990], None)
    choices = [dict(value=1, id='keep', label='No decrease'),
               dict(value=2, id='990', label='990 when used')]
    group = ('items', 'Item use', (site,), dict(choices=choices, default_choice=1))
    review = dict(id='violet-400-items', executor=True, status='ios-build-patch-pending-test',
                  behavior='Static VM tag match only; inventory scope, gameplay and restoration pending',
                  source_sha256='0e4287de528deaaa5a7f7559a5eaf6fe013484e45bb710c29ec25661ecab6723')
    return [(group, review)]
