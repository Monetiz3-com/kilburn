"""The search of names in main's text files: which files count (one rule for main read whole and main searched by
git), a pass of git over a chunk of them for a group of names, a pass that is too slow cut in two until it is not, and a
prefilter that rules out the names whose capitalised words main does not hold. The chat's own rules (which words are
names, the budget of a run) are given by the caller; this only searches."""

import json
import re
import tempfile
from pathlib import Path

CHUNK_BYTES, CHUNK_FILES = 64_000_000, 1000  # the text and the paths one pass of git is given
WORK = 30_000_000_000  # byte-names one pass may do in its time (git does about 5e8 a second): sets the group size
RULE = 2  # what is searched: a cache made by another rule is dropped (1: large files were searched past the bound)
TOKENS = 2_000_000  # capital-bearing words of main kept for the prefilter; past it the prefilter is not used
CAPITAL = re.compile(r'\w*[A-Z]\w*')
GREP = '[[:alnum:]_]*[[:upper:]][[:alnum:]_]*'  # the same, as git reads it (POSIX: a Mac has no \\w there)


def files_of(root, ref, most_file, skip, lists):
    """[(path, size)] of main's files that count: not over `most_file` bytes, in no `skip` folder, not a `lists` name.
    The one rule of every way of reading main."""
    from sfk.common import git

    r = git(root, 'ls-tree', '-r', '-l', '--full-tree', ref, check=False)
    out = []
    for row in r.stdout.splitlines() if r.returncode == 0 else []:
        meta, _, path = row.partition('\t')
        size = int(meta.split()[-1]) if meta.split()[-1].isdigit() else 0
        *folders, name = path.split('/')
        if size <= most_file and not skip & set(folders) and not lists.fullmatch(name):
            out.append((path, size))
    return out


def chunks(files):
    """The paths of `files` ([(path, size)]) in runs of at most CHUNK_BYTES of text and CHUNK_FILES paths."""
    out, run, held = [], [], 0
    for path, size in files:
        if run and (held + size > CHUNK_BYTES or len(run) >= CHUNK_FILES):
            out.append(run)
            run, held = [], 0
        run.append(path)
        held += size
    return out + [run] * bool(run)


def tokens(root, ref, runs, clock, stop):
    """The words of main that hold a capital letter, a chunk of files at a time; None when too many or `stop` came."""
    from sfk.common import run

    words = set()
    for paths in runs:
        if clock() > stop:
            return None
        cmd = ['git', 'grep', '-h', '-o', '-I', '--no-color', '-E', GREP, ref, '--']
        r = run(cmd + [':(literal)' + x for x in paths], cwd=str(root), timeout=max(1, stop - clock()))
        if r.returncode not in (0, 1):
            return None
        words |= set(r.stdout.split())
        if len(words) > TOKENS:
            return None
    return words


def absent(name, words):
    """True when a name made of words cannot be on main: one of its capitalised words is not (a necessary condition
    only: a name with a character that is not ASCII, and a link or an address, are never ruled out here)."""
    return (
        name.isascii()
        and not name.startswith(('http://', 'https://'))
        and '@' not in name
        and any(w not in words for w in CAPITAL.findall(name))
    )


def piece(root, ref, group, plain, paths, left, call_seconds):
    """git's lines for one pass: `group` over `paths`, or the return code that says it was cut or failed."""
    from sfk.common import run

    with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
        f.write('\n'.join(group) + '\n')
        f.flush()
        # --no-color: with colour git hunts every match of a long line again, and a long line never ends
        cmd = ['git', 'grep', '-h', '-I', '-F', '--no-color', *([] if plain else ['-w'])]
        r = run(
            cmd + ['-f', f.name, ref, '--', *(':(literal)' + x for x in paths)],
            cwd=str(root),
            timeout=min(call_seconds, left),
        )
    return r


def cache(root, commit, group, path):
    """What was found for this commit of main, by the rule that holds now."""
    fresh = {'commit': commit, 'rule': RULE, 'found': [], 'absent': [], 'work': WORK, 'size': group, 'pre': []}
    try:
        got = json.loads(Path(root, path).read_text(encoding='utf-8'))
        if got.get('commit') == commit and got.get('rule') == RULE:
            return dict(fresh, **got)
    except (OSError, ValueError, AttributeError):
        pass
    return fresh


def held(root, ref, words, files, opt):
    """The `words` that git finds in `files` of main, a group at a time over chunks of the files, kept for this commit
    of main so that a second run goes on from them. `opt` is what the caller sets: group, all_seconds, call_seconds,
    clock, judge (what a line holds), groups_of, cache and write. A pass git cannot finish in its time is cut in two
    (the names, then the files) and tried again at once; a run out of time says how far it got and raises: the names
    are never asked by what the clock reached."""
    import sys

    from sfk.common import FactoryError, git

    clock, commit = opt['clock'], git(root, 'rev-parse', ref, check=False).stdout.strip()
    kept = cache(root, commit, opt['group'], opt['cache']) if commit else cache(root, '', opt['group'], '/nonexistent')
    done = set(kept['found']) | set(kept['absent'])
    todo, stop, late = [w for w in words if w not in done], clock() + opt['all_seconds'], False
    todo and print('Looking up %d names on main; a large main takes minutes.' % len(todo), file=sys.stderr)
    runs = chunks(files)

    def keep():
        commit and opt['write'](root, opt['cache'], json.dumps(kept) + '\n')  # after each group: a kill loses none

    fresh = [
        w for w in todo if w not in set(kept['pre'])
    ]  # a go-on does not read main's words again for the same names
    if fresh and clock() < stop and (seen := tokens(root, ref, runs, clock, stop)) is not None:
        gone = [w for w in fresh if absent(w, seen)]  # the prefilter: names whose capitalised words main does not hold
        kept['absent'] += gone
        kept['pre'] += fresh
        done |= set(gone)
        todo = [w for w in todo if w not in set(gone)]
        keep()
    for plain in (False, True):  # a link or an address is looked for as it is; the rest as whole words
        mine = [w for w in todo if (w.startswith(('http://', 'https://')) or '@' in w) == plain]
        size = max(1, min(kept['size'], kept['work'] // max(CHUNK_BYTES, 1)))
        for group in opt['groups_of'](mine, size):
            left = stop - clock()
            if left <= 0:
                late = True
                break
            found, queue = set(), [(group, paths) for paths in runs or [[]]]
            while queue and not late:
                names, paths = queue.pop(0)
                left = stop - clock()
                if left <= 0:
                    late = True
                    break
                r = piece(root, ref, names, plain, paths, left, opt['call_seconds'])
                if r.returncode == 124 and left < opt['call_seconds']:  # the run's own budget ended, not git's patience
                    late = True
                elif r.returncode not in (0, 1):  # too slow (or git failed): half the names, then half the files
                    kept['work'] = max(1, kept['work'] // 2)
                    if len(names) > 1:
                        half = len(names) // 2
                        queue[:0] = [(names[:half], paths), (names[half:], paths)]
                    elif len(paths) > 1:
                        half = len(paths) // 2
                        queue[:0] = [(names, paths[:half]), (names, paths[half:])]
                    else:
                        keep()
                        raise FactoryError(
                            'git could not search %s in %d seconds: %s'
                            % (paths[0], opt['call_seconds'], r.stderr[:80].strip() or 'too slow')
                        )
                else:
                    seen = opt['judge'](r.stdout, stop)  # the lines git found, judged by the rule of the whole read
                    if seen is None:  # the budget ended while the lines were read: the group is not an answer
                        late = True
                    else:
                        found |= seen
            if late:
                break
            kept['found'] += [w for w in group if w in found]
            kept['absent'] += [w for w in group if w not in found]
            done |= set(group)
            print('Looked up %d of %d names on main.' % (len(done & set(words)), len(words)), file=sys.stderr)
            keep()
        if late:
            break
    keep()
    if late:
        raise FactoryError(
            'Main is too large to read at once: %d of %d names are looked up so far, and the kit keeps what it found. '
            'Run the same command again to go on. Nothing is asked until every name is looked up, so that the list you '
            'say yes to is the same each time.' % (len(done & set(words)), len(words))
        )
    return {w for w in words if w in set(kept['found'])}
