#!/usr/bin/env python3
# The author sign-off's one plaintext source, and the helpers both packers use to stamp it. The shipped binaries do NOT
# read it from here at run time — the Swift viewers (DmCredit.swift) carry the same text XOR-obfuscated + digest-checked,
# and the C/Host cannot decode Chinese at all. What this module gives the packers is the single place the plaintext lives
# outside the Swift source, so the metadata copies (Info.plist NSHumanReadableCopyright, the save-compat and launcher.json
# CREDIT keys) and the digest the Swift check compares against all come from one string; a change here is the only place a
# human edits the sign-off. DM_CREDIT_* read it: build_ipa.sh and dm/mac/pack_app.py import it, and it prints the pieces
# for a shell. AGENTS.md: text that must match a game's own data is escapes, but this is our own credit shown as UI text;
# it is kept here as real characters in a Python source (like the Swift comment), never byte-edited into a binary.

CREDIT_TEXT = '更多优质作品上闲鱼找'
CREDIT_SHORT = '更多优质作品'
CREDIT_LINK_LABEL = '咔哒一下'
CREDIT_URL = 'https://m.tb.cn/h.juAB5PX?tk=qYjB6OTO8gA'
# The whole line the metadata copies (Info.plist, CREDIT keys in the two JSONs): text, then the link label, then the URL,
# spaces between, exactly what the old hard-coded strings held.
CREDIT_FULL = f'{CREDIT_TEXT} {CREDIT_LINK_LABEL} {CREDIT_URL}'


def sha256_of_full():
    """The SHA-256 (lower-case hex) of CREDIT_FULL's UTF-8 bytes: the digest DmCredit.swift's check compares against, and
    the value the packers pass at run time as DM_CREDIT_EXPECT_DIGEST so a build never depends on a rebuild of that file."""
    import hashlib
    return hashlib.sha256(CREDIT_FULL.encode('utf-8')).hexdigest()


if __name__ == '__main__':
    # `dm_credit.py <field>` prints one piece for a shell script: full | text | short | link | url | sha256, so build_ipa.sh
    # can plutil -replace / json-stamp the same string the Swift viewers decode, without a second literal in the shell.
    import sys
    fields = {'full': CREDIT_FULL, 'text': CREDIT_TEXT, 'short': CREDIT_SHORT,
              'link': CREDIT_LINK_LABEL, 'url': CREDIT_URL, 'sha256': sha256_of_full()}
    if len(sys.argv) != 2 or sys.argv[1] not in fields:
        sys.exit(f'usage: {sys.argv[0]} {{{"|".join(fields)}}}')
    sys.stdout.write(fields[sys.argv[1]])
