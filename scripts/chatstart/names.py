"""The owner's private names: asked at set-up in plain words, kept in the untracked list the privacy scan reads, and the
words and links a plan holds that look like names shown to the owner before anything is posted. It reads, asks and
words; what refuses a post that was not confirmed is the core's."""

import os
import re
import time
from pathlib import Path

from freshstart import madeby, namecheck
from setupguard import guard

from . import namefold

ASK = (
    'Which names must never appear in anything posted: a person, a company, a client, a project or a computer? Give '
    'them in your own words, separated by commas, or say none. Nothing is assumed. '
    'They are kept on this computer, in a list the project does not track. Any post that holds one is refused. '
    'A name of four characters or more is also found inside a longer word; a name of three characters is found only '
    'as a whole word. '
    'The git user name of this computer counts as well, as a whole and by each of its words. '
    'A word of two or three letters counts only as a whole word, so ZedAttack and li2 are not seen. '
    'To let a word through, write `drop:` before it in the list.'
)


def parse(text):
    """The names in the owner's answer: split at commas and new lines; 'none' is no name."""
    names = [x.strip() for x in re.split(r'[,\n;]', str(text)) if x.strip()]
    return [] if [x.lower() for x in names] in (['none'], ['no'], ['nothing']) else list(dict.fromkeys(names))


def prepare(names):
    """(names to keep, sentences): a leading '#' would make the line a comment the list drops, so it is taken off and
    said; a name shorter than three characters would refuse nearly every post, so it is refused and said."""
    keep, said = [], []
    for n in names:
        bare = n.lstrip('#').strip()
        if bare != n:
            said.append('"%s" began with #, which the list reads as a comment: it is kept as "%s".' % (n, bare))
        if len(bare) < 3 or not namefold.fold(bare).strip():  # or it folds to nothing (zero-width characters)
            said.append(
                '"%s" is too short to keep (three characters at least): it would refuse almost every post. Write it '
                'with the word it always comes with, for example "%s Corp".' % (n, n)
            )
        else:
            keep.append(bare)
    return list(dict.fromkeys(keep)), said


def exclude(root):
    """Put the list's path in the repository's own exclude file, so no `git add -A` can commit the names before
    set-up writes `.gitignore`; True when the folder is a git repository."""
    from sfk import leaks
    from sfk.common import run

    r = run(['git', 'rev-parse', '--git-path', 'info/exclude'], cwd=str(root))
    if r.returncode:
        return False
    path = Path(root) / r.stdout.strip()
    if leaks.TERMS_FILE not in (path.read_text().splitlines() if path.exists() else []):
        madeby.excluded(guard.write, root, path, leaks.TERMS_FILE)  # in the marker too, and the kit's record
    return True


def store(root, names):
    """Append the names to the untracked list the privacy scan reads; the names that were new. The list is excluded
    from git first."""
    from sfk import leaks

    names, _ = prepare(names)
    exclude(root)
    path = Path(root) / leaks.TERMS_FILE
    have = {t.lower() for t in leaks.listed_terms(root)}
    new = [n for n in dict.fromkeys(names) if n.lower() not in have]
    if new:
        path.parent.mkdir(parents=True, exist_ok=True)
        head = '' if path.exists() else '# private names, one a line: this file is not tracked\n'
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        os.chmod(path, 0o600)  # the names are the owner's: an older, wider file is narrowed on the next write
        with os.fdopen(fd, 'a') as f:
            f.write(head + ''.join(n + '\n' for n in new))
    return new


def listed_in(text, listed):
    """The names on the owner's list that the text holds (`namefold.found`: one fold, one boundary rule)."""
    return sorted(set(namefold.found(text, listed)))


def lines(text, listed):
    """What `plan open` shows before it posts: a listed name refuses; else the words and links that look like names (the
    list `plan open` itself asks the owner to say yes to), for a yes."""
    if hit := listed_in(text, listed):
        return [
            'REFUSED: %s is on your list of names that must never be posted, and this holds it. Take it out.'
            % ', '.join(hit)
        ]
    looks = namecheck.candidates(text)
    return [
        'Words and links that look like names: ' + ', '.join(looks) if looks else 'No word or link looks like a name.',
        'Nothing is posted until you say yes: that none of this is private. A private name goes on your list first.',
    ]


MOST_FILE, MOST_ALL = (
    1_000_000,
    20_000_000,
)  # bytes: a file past the first is left out; past the second main is not read whole
ALL_SECONDS, CALL_SECONDS = (
    300,
    120,
)  # what a run may spend looking names up on a main too large to read, and one search of git in it
GROUP = 200  # names in one search of git
CACHE = '.factory/work/names-on-main.json'  # what was found, for one commit of main: a second run goes on from it


CLOCK = time.monotonic  # the time the bounds are counted by (a test puts its own here)


def on_main(root, ref, words):
    """Which of `words` (the names and links the plan repeats) the project's own text files on `ref` (main) already
    hold: what a change repeats from there is not new, and is not asked again. Dependency and vendored folders, lock
    files, package lists, binary files and files over MOST_FILE bytes are left out (what lives there is not the
    project's own word). Main is read whole when it holds MOST_ALL bytes of text or less; past that it is never
    loaded: git is asked for a group of words at a time (`held`), and a run that cannot finish says so and goes on from
    what it kept."""
    from sfk.common import git

    from .planconvert import LISTS, SKIP

    r = git(root, 'ls-tree', '-r', '-l', '--full-tree', ref, check=False)
    paths, total = [], 0
    for row in r.stdout.splitlines() if r.returncode == 0 else []:
        meta, _, path = row.partition('\t')
        size = int(meta.split()[-1]) if meta.split()[-1].isdigit() else 0
        *folders, name = path.split('/')
        if size <= MOST_FILE and not SKIP & set(folders) and not LISTS.fullmatch(name):
            paths.append(path)
            total += size
    if total > MOST_ALL:
        return held(root, ref, words)
    print('Reading main (%d files, %d KB of text).' % (len(paths), total // 1000), file=__import__('sys').stderr)
    text = ''.join(
        git(
            root,
            '--literal-pathspecs',
            'grep',
            '-I',
            '-h',
            '--no-color',
            '-e',
            '',
            ref,
            '--',
            *paths[i : i + 400],
            check=False,
        ).stdout
        for i in range(0, len(paths), 400)
    )
    return set(namecheck.candidates(text))


LINE, BATCH = 2000, 2000  # characters of a line that are read, and lines read between two looks at the clock


def judged(text, stop):
    """The names and links the lines of `text` hold (each line is read to its first LINE characters, so one line of a
    minified file is no more than any other), or None when `stop` came before they were all read."""
    found, lines = set(), text.splitlines()
    for i in range(0, len(lines), BATCH):
        if CLOCK() > stop:
            return None
        found |= set(namecheck.candidates('\n'.join(x[:LINE] for x in lines[i : i + BATCH])))
    return found


def groups_of(words, size):
    """`words` in groups of at most `size` in which no word holds another (git shows one match where two overlap), so
    that each is found when it is there: the same groups for the same words."""
    out = []
    for w in sorted(words, key=lambda x: (-len(x), x)):
        for g in out:
            if len(g) < size and not any(w in x or x in w for x in g):
                g.append(w)
                break
        else:
            out.append([w])
    return out


def _cache(root, commit):
    import json

    try:
        got = json.loads(Path(root, CACHE).read_text())
        if got.get('commit') == commit:
            return got
    except (OSError, ValueError, AttributeError):
        pass
    return {'commit': commit, 'found': [], 'absent': [], 'size': GROUP}


def held(root, ref, words):
    """The `words` that git finds in main's text files, looked up a group at a time (one pass of git over main for each
    group) and kept for this commit of main, so that a second run goes on from what the first found. A run that
    cannot finish in ALL_SECONDS says how far it got and stops: the names are never asked by what the clock reached, so
    the list the owner says yes to is the same each time."""
    import json
    import sys
    import tempfile

    from sfk.common import FactoryError, git, run

    from . import filesafe
    from .planconvert import SKIP

    out = [':(exclude,glob)**/%s/**' % d for d in sorted(SKIP)]
    out += [':(exclude,glob)**/%s' % x for x in ('*.lock', '*-lock.*', 'requirements*.txt', 'constraints*.txt')]
    commit = git(root, 'rev-parse', ref, check=False).stdout.strip()
    kept = _cache(root, commit) if commit else {'commit': '', 'found': [], 'absent': [], 'size': GROUP}
    done = set(kept['found']) | set(kept['absent'])
    todo = [w for w in words if w not in done]
    stop, late = CLOCK() + ALL_SECONDS, False
    todo and print('Looking up %d names on main; a large main takes minutes.' % len(todo), file=sys.stderr)
    for plain in (False, True):  # a link or an address is looked for as it is; the rest as whole words
        mine = [w for w in todo if (w.startswith(('http://', 'https://')) or '@' in w) == plain]
        for group in groups_of(mine, kept['size']):
            left = stop - CLOCK()
            if left <= 0:
                late = True
                break
            with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
                f.write('\n'.join(group) + '\n')
                f.flush()
                # --no-color: with colour git hunts every match of a long line again, and a long line never ends
                cmd = ['git', 'grep', '-h', '-I', '-F', '--no-color', *([] if plain else ['-w']), '-f', f.name]
                cmd += [ref, '--', '.']
                r = run(cmd + out, cwd=str(root), timeout=min(CALL_SECONDS, left))
            if r.returncode not in (0, 1):  # too slow (or git failed): a smaller group next time
                kept['size'] = max(10, len(group) // 2)
                late = True
                break
            seen = judged(r.stdout, stop)  # the lines git found, judged by the rule of the whole read
            if seen is None:  # the budget ended while the lines were read: the group is not an answer
                late = True
                break
            kept['found'] += [w for w in group if w in seen]
            kept['absent'] += [w for w in group if w not in seen]
            done |= set(group)
            print('Looked up %d of %d names on main.' % (len(done & set(words)), len(words)), file=sys.stderr)
            commit and filesafe.write(root, CACHE, json.dumps(kept) + '\n')  # kept after each group: a kill loses none
        if late:
            break
    if commit:
        filesafe.write(root, CACHE, json.dumps(kept) + '\n')
    if late:
        raise FactoryError(
            'Main is too large to read at once: %d of %d names are looked up so far, and the kit keeps what it found. '
            'Run the same command again to go on. Nothing is asked until every name is looked up, so that the list you '
            'say yes to is the same each time.' % (len(done & set(words)), len(words))
        )
    return {w for w in words if w in set(kept['found'])}


def kit_words():
    """The names and links in the kit's own plan templates, read from the template files themselves: the headings of the
    plan the kit hands out are not names the owner has to say yes to."""
    found = set()
    for p in Path(__file__).resolve().parents[2].glob('templates/**/*.md'):
        found |= set(namecheck.candidates(p.read_text(errors='replace')))
    return found


def known(root, ref, words):
    """What is not asked: the words of the kit's own templates and the names already in the project's files on main."""
    return kit_words() | on_main(root, ref, words)
