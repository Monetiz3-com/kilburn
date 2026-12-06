"""How the owner's private names are looked for: one fold for the list and for the text, and one rule for where a name
counts as found. It reads and decides nothing; the core refuses a post that holds a name it finds."""

import hashlib
import os
import socket
import unicodedata
from pathlib import Path

from sfk.common import FactoryError, run

LONG = 4  # a listed name of this many characters (once folded) or more is found inside a longer word too
DROP = (
    'drop:'  # a line of the private-names file that reads `drop: WORD`: a word of this computer's names, never counted
)
MOST = 5  # a name from this computer found in more files than this is said in one line, not one line for each file


def fold(text):
    """`text` as it is compared: width forms and compatibility forms made plain, case folded, and the characters that do
    not show (category Cf) and the marks that sit on a letter (category M) left out."""
    plain = unicodedata.normalize('NFKD', unicodedata.normalize('NFKD', str(text)).casefold())
    return ''.join(c for c in plain if unicodedata.category(c) not in ('Cf', 'Mn', 'Mc', 'Me'))


TRACKED = (
    'the list of private names is a file of this computer and must not be in the repository, and what it says is not '
    'honoured: it came from the repository, not from you, so read it first, then delete it (git rm %s, and make your '
    'own again) or check every line and change it yourself; the kit does not honour a `drop:` line the repository holds'
)
LINK = 'the list of private names must be a plain file of this computer: %s is a link (or lies behind one), not read'
GONE = (
    'the word `%s` of your list of private names is not dropped: the repository holds a `drop:` line for it, or once '
    'held one, so it is not your word. Delete the line; if you truly want that word dropped, say so to whoever keeps '
    "the repository's history clean"
)
MARKED = (
    'the word `%s` of your list of private names is not dropped: the kit refused a `drop:` line for it before, and '
    'keeps a mark of that in %s. Delete the line; if this folder now holds a different project than before, delete '
    'that file'
)
PARTIAL = (
    'no `drop:` line of your list of private names is honoured: the history here is %s, so the kit cannot tell which '
    'lines the repository holds. Fetch the full history (git fetch --unshallow), then scan again'
)
REFUSED = []  # the sentences about the `drop:` lines of the owner's file that the last reading did not honour


def _word(line):
    """The word a `drop:` line settles: what follows `drop:`, folded, trimmed, inner spaces folded."""
    return ' '.join(fold(line.strip()[len(DROP) :]).split())


def _is_drop(line):
    return line.strip().lower().startswith(DROP)


def _digest(word):
    return hashlib.sha256(word.encode()).hexdigest()


def _marks(top, git_dir):
    """The two places the kit keeps the digests of the words it refused: git's own folder and the owner's own folder
    of the kit's files, keyed by the project's path (so deleting one does not undo it)."""
    outside = Path(os.path.expanduser('~/.config/kilburn')) / ('refused-names-%s' % _digest(str(top))[:16])
    return [m for m in (Path(git_dir) / 'kit-refused-names' if git_dir else None, outside) if m]


def _held(top, rel):
    """(the words of every `drop:` line any version of the file has had on any branch git holds, why that cannot be
    known or ''): the whole path-limited history, with a time limit; a shallow clone or a failed read is not known."""
    git = ['git', '-C', str(top)]
    if run([*git, 'rev-parse', '--is-shallow-repository']).stdout.strip() == 'true':
        return set(), 'partial (a shallow copy)'
    got = run(
        [*git, 'log', '--all', '--format=', '-p', '-U0', '--no-color', '--no-ext-diff', '--no-textconv', '--text']
        + ['--', rel],
        timeout=120,
    )
    if got.returncode:
        return set(), 'too long to read, or unreadable'
    kept = [x[1:] for x in got.stdout.splitlines() if x[:1] in '+-' and x[:3] not in ('+++', '---')]
    return {_word(x) for x in kept if _is_drop(x)}, ''


def text(root, rel):
    """The private-names file's text, read only from a plain file (no part of its path is a link) that git does not
    track, and without any `drop:` line whose word the repository holds or ever held, or that the kit refused before
    (a word the repository wrote is never the owner's). A tracked file is refused by name, and the digests of its
    words are marked in git's own folder and in the owner's own folder, so that a history rewrite does not undo
    the refusal. A history that cannot be read in full honours no `drop:` line."""
    REFUSED.clear()
    top = Path(root).resolve()
    plain = top / rel
    if plain.resolve() != plain:
        raise FactoryError(LINK % rel)
    if not plain.is_file():
        return ''
    body, git_dir = (
        plain.read_text(encoding='utf-8'),
        run(['git', '-C', str(top), 'rev-parse', '--absolute-git-dir']).stdout.strip(),
    )
    drops, marks, failed = [x for x in body.splitlines() if _is_drop(x)], _marks(top, git_dir), []
    if run(['git', '-C', str(top), 'ls-files', '--error-unmatch', '--', rel]).returncode == 0:
        for mark in marks:
            try:
                mark.parent.mkdir(parents=True, exist_ok=True)
                mark.open('a').write(''.join(_digest(_word(x)) + '\n' for x in drops))
            except OSError as e:  # the refusal stands whether or not the mark could be kept
                failed.append('%s (%s)' % (mark, e.strerror or e))
        raise FactoryError(TRACKED % rel + (' (a mark could not be kept at %s)' % '; '.join(failed)) * bool(failed))
    REFUSED.clear()
    if not drops:
        return body
    held, why = _held(top, rel) if git_dir else (set(), '')  # a folder that is no repository has no history to hold it
    marked = set()
    for mark in marks:
        try:
            marked |= set(mark.read_text(encoding='utf-8').split()) if mark.is_file() else set()
        except OSError:
            pass
    gone = drops if why else [x for x in drops if _word(x) in held or _digest(_word(x)) in marked]
    REFUSED.extend(
        [PARTIAL % why] * bool(why)
        + [
            (GONE if _word(x) in held else MARKED) % ((_word(x),) if _word(x) in held else (_word(x), marks[-1]))
            for x in gone
            if not why
        ]
    )
    return '\n'.join(x for x in body.splitlines() if x not in gone)


def refusal(found, root, again):
    """The sentence for a post that holds a secret or a private word: which kind of word it is, where the full word can
    be seen (never in the sentence), and the honest ways out. `found` is {file: [(kind, value)]}."""
    from sfk import leaks

    kind, word = next(iter(found.values()))[0]
    said = 'a secret or a private word is in %s (%s). Nothing was pushed. ' % (
        ', '.join(sorted(Path(k).name for k in found)),
        leaks.redact((kind, word)),
    )
    if kind != 'name':
        return said + 'Take it out of the file, then run %s again' % again
    names = Path(root).resolve() / leaks.TERMS_FILE
    if fold(word) in {fold(n) for n in computer()}:
        why = _held(Path(root).resolve(), leaks.TERMS_FILE)[1]
        way = (
            "It is a word of this computer's git user name or host name (`git config user.name` shows it), not one "
            'of your list. Take it out of the file, or, if it is only your own name and you mean it to stand, add '
            "the line `drop:` followed by the word, as `git config user.name` shows it, to %s (this computer's own "
            'names file: git does not track it), then run %s again' % (names, again)
        )
        return said + way + (' (not in this copy: %s)' % (PARTIAL % why)) * bool(why)
    return said + (
        'It is a name on your private list (%s: the full word is there, and never on a page). Take it out of the file, '
        'or take it off the list, then run %s again' % (names, again)
    )


def parse(text):
    """(names, dropped words) of the private-names file: `drop: WORD` settles a word, `#` is a comment."""
    names, dropped = [], set()
    for line in (x.strip() for x in str(text).splitlines()):
        if line.lower().startswith(DROP):
            dropped.add(_word(line))
        elif line and not line.startswith('#'):
            names.append(line)
    return names, dropped


def drops_told(root, new):
    """What is true of the `drop:` lines among the lines just kept: whether the reading honours them here."""
    from sfk import leaks

    lines = [x for x in new if _is_drop(x)]
    if not lines:
        return []
    try:
        text(root, leaks.TERMS_FILE)
    except FactoryError as e:
        return [str(e)]
    if REFUSED:
        return list(REFUSED)
    top = Path(root).resolve()
    words = ', '.join('`%s`' % _word(x) for x in lines)
    if not run(['git', '-C', str(top), 'rev-parse', '--absolute-git-dir']).stdout.strip():
        return [
            'The `drop:` line kept (%s) counts: this folder is not a repository, so there is no history to hold it.'
            % words
        ]
    return ['The `drop:` line kept (%s) counts: the history of this repository holds no such line.' % words]


def computer():
    """{name: where it came from}: the git user name whole and each word of it (a word of two or three letters counts
    only as a whole word), and the host name."""
    mine = [
        'git',
        'config',
        '--file',
        os.path.expanduser('~/.gitconfig'),
        'user.name',
    ]  # the person's own, not the kit's
    name = (run(mine).stdout or run(['git', 'config', '--local', 'user.name']).stdout).strip()
    got = {w: 'the git user name on this computer' for w in [name, *name.split()] if len(w) >= 2}
    host = socket.gethostname().split('.')[0]
    return {**got, **({host: 'the name of this computer'} if len(host) >= LONG else {})}


def condense(found, listed):
    """(one line for each name from this computer found in more than MOST files, the finds without those names):
    `found` is {file: [(kind, value)]}; a listed name is never summed up."""
    local = {fold(n): w for n, w in computer().items() if fold(n) not in {fold(x) for x in listed}}
    files = {}
    for f, hits in found.items():
        for kind, value in hits:
            if kind == 'name' and fold(value) in local:
                files.setdefault(value, []).append(f)
    big = {n: sorted(set(fs)) for n, fs in files.items() if len(set(fs)) > MOST}
    short = (
        ' (a word of two or three letters counts only as a whole word: joined to other letters or digits, as in '
        'ZedAttack or li2, it is not seen, and `<li>` in a web page counts as the word li; this line and `drop: li` '
        'are the way out)'
    )
    lines = [
        "scan: '%s' (from %s, not from your list) is in %d files; the first five: %s. If it is only an ordinary word, "
        'settle it yourself: add the line `drop: %s` to .factory/local-leak-terms.txt and it is never counted again; '
        'until then it counts, and every file counts in the exit code; to see each file, put the word on your own '
        'list%s' % (n, local[fold(n)], len(fs), ', '.join(fs[:MOST]), n, short * (len(n) < LONG))
        for n, fs in big.items()
    ]
    lines += REFUSED
    rest = {f: [h for h in hits if not (h[0] == 'name' and h[1] in big)] for f, hits in found.items()}
    return lines, {f: h for f, h in rest.items() if h}


def found(text, names):
    """The listed names `text` holds, one entry for each time. A name of four characters or more is found anywhere,
    also inside a longer word (the owner listed it because it must not appear, so over-refusing is the safe side); a
    shorter one only between characters that are not letters or digits, so that it does not refuse half the language."""
    low, hits = fold(text), []
    for name in names:
        want = fold(name).strip()
        at = low.find(want) if want else -1
        while at >= 0:
            end = at + len(want)
            if len(want) >= LONG or not ((at and low[at - 1].isalnum()) or (end < len(low) and low[end].isalnum())):
                hits.append(name)
            at = low.find(want, end)
    return hits
