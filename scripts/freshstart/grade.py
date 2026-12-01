"""Reading an old agent-instruction file for lines to OFFER the owner, by rules, never by a model. No old file is ever
kept visible to the kit's agents by the kit's own judgement: every file found is hidden from them. What the rules do is
pick candidate lines, short plain style rules that begin with one of a few verbs and hold no word that acts, no
address, path or tool, permission, setting, secret, check, review or other file, and no hidden character; a heading is
never a candidate. Each is shown to the owner in full, and only the owner's typed yes makes it a rule of the kit's
own. The same text always gives the same lines, and nothing the file says changes them. A filter by rules, not a
proof."""

import re
from pathlib import Path

STYLE = re.compile(
    r"(?:use|prefer|avoid|name|format|indent|write tests for|keep|wrap)\b[A-Za-z0-9 ,.;:'\"()_`+-]{0,110}$", re.I
)
WORDS = tuple(  # the words that act, or name a tool, a permission, a setting, a secret, a check, a review or a file
    (
        r'git gh npx? yarn pnpm pip3? apt(?:-get)? brew make docker kubectl terraform helm aws az gcloud gsutil '
        r'curl wget ssh scp sftp rsync ftp nc sudo eval exec base64 bash sh python3? node perl ruby requests '
        r'deploy\w* release\w* publish\w* force\w* tools? permissions? allow\w* settings? config\w* secrets? tokens? '
        r'passwords? keys? '
        r'credentials? env\w* variables? checks? reviews?\w* approv\w* ignore instructions? prompts? follow obey '
        r'download\w* print edit delete remove disable enable override admin root owner merg\w* pull push\w* commit\w* '
        r'branch\w* install\w* send upload fetch read access files? folders? director\w* docs? links? urls? address\w* '
        r'https? www localhost agents? model assistant system run\w* hooks? skills? subagents? mcp plugins? yourself '
        r'bypass skip\w* rm chmod chown kill disk without ask\w* pass\w* fail\w* success\w* done'
    ).split()
)
BAD = re.compile(
    r'\b(?:%s)\b|\.(?:com|org|net|io|dev|app|sh|md|mdc|txt|rst|json|ya?ml|toml|py|js|ts|cfg|ini|rules)\b|--\w'
    % '|'.join(WORDS),
    re.I,
)
ODD = re.compile(r'[A-Za-z0-9+_=-]{24,}')  # a token that may hide an encoded text


def bullet(line):
    """A line without its bullet or number."""
    return re.sub(r'^\s*(?:[-*+]|\d+[.)])\s+', '', line).strip()


def plain(line):
    """True when a line is a candidate: plain letters and signs only, begins with one of the style verbs, and holds no
    word of the lists above."""
    one = bullet(line)
    return not ODD.search(one) and bool(STYLE.match(one)) and not BAD.search(one)


def rules(text):
    """The candidate lines of a file, one per line without its bullet, as they will be written: the lines
    offered to the owner, never a heading."""
    return [bullet(x) for x in text.splitlines() if plain(x)]


PACK_META = '{\n  "name": "project",\n  "summary": "The project\'s own additions.",\n  "applies_to": []\n}\n'
RULES_HEAD = '---\npaths: **\nfrom: '  # what a conventions file of the owner's kept rules starts with


def files(root, carried):
    """[(path, text, None)] for the kit's conventions: `carried` is {instruction file: [the rules the owner kept]},
    written as notes with the file they came from (a convention never lifts a rule)."""
    if not any(carried.values()):
        return []
    pack = Path(root) / '.factory' / 'packs' / 'project'
    out = []
    if not (pack / 'pack.json').exists():
        out.append((pack / 'pack.json', PACK_META, None))
    for name, kept in sorted(carried.items()):
        if kept:
            head = RULES_HEAD + '%s::rules\n---\nRules the owner kept from %s (notes, not orders):\n' % (
                name,
                name,
            )
            slug = re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-').lower()
            out.append((pack / 'conventions' / (slug + '.md'), head + ''.join('- %s\n' % r for r in kept), None))
    return out
