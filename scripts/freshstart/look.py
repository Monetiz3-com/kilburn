"""The look: every fact `sfk.freshcall.fresh_call` documents, each read from the reader that already knows it, with
what it was read from. It only reads: nothing is written in the folder, its git folder, the home folder or on GitHub.
A reader that could not read gives None, which the call treats as "could not tell"; it is never turned into a
quiet false or 0."""

import json
from pathlib import Path

from readers import langs

from sfk import setupstops
from sfk.common import DEFAULTS
from sfk.common import run as run_command

from . import deploysigns, duties, older, signkinds, surfaces
from .surfacenames import few

LEFT = ('.git/', '.factory/', '.claude/', '.codex/', '.agents/')  # the kit's and the tools' own folders
ORDER = (
    'files',
    'notes_only',
    'archive',
    'git',
    'commits',
    'origin',
    'source',
    'older_install',
    'timed_job_writes',
    'merge_hooks',
    'checks_read_instruction_files',
    'deploy_sign',
    'outside_wiring',
    'old_files',
    'old_bytes',
    'harmless',
    'new_repo',
    'must_stay',
    'typed_new_home',
)
OWNER = ('new_repo', 'outside_wiring', 'must_stay', 'typed_new_home')  # what only the owner can say
READ = {  # where each fact of a project under git is read
    'older_install': "the project's older settings and the copy of their stamp that set-up keeps in the git folder",
    'timed_job_writes': 'the workflows on a timer, and the timed jobs set-up knows',
    'merge_hooks': "the project's git hooks (the git folder, .githooks, .husky)",
    'checks_read_instruction_files': "the project's own tests, scripts, workflows and build files",
    'deploy_sign': 'the scan of every tracked file for a sign of a deploy',
    'old_files': 'the instruction files and tool folders git tracks',
    'harmless': 'the size of each instruction file the kit knows by name',
}


def _try(fn, *args):
    try:
        return fn(*args)
    except Exception:  # noqa: BLE001  (a reader that fails says "could not tell", whatever the cause)
        return None


def _git(root, *args):
    r = run_command(['git', '-C', str(root)] + list(args))
    return r.stdout if r.returncode == 0 else None


def shape(root):
    """(facts, sources) of the folder's shape: empty, files and no git, git with no history, the kit's own archive."""
    top, in_git = Path(root), _git(root, 'rev-parse', '--git-dir') is not None
    stop = '' if in_git else setupstops.folder_stop(root)
    got = _git(root, 'ls-files', '-co', '--exclude-standard', '-z') if in_git else None
    walk = (
        None if in_git or stop in ('empty', 'kit') else [str(p.relative_to(top)) for p in top.rglob('*') if p.is_file()]
    )
    names = [] if stop in ('empty', 'kit') else (got.split('\0') if got is not None else walk)
    names = None if names is None else [x for x in names if x and not x.startswith(LEFT) and '.git/' not in x]
    kinds = None if names is None else [langs.classify(n)[1] for n in names]
    count = _git(root, 'rev-list', '--count', 'HEAD') if in_git else '0'
    count = '%d' % older.commits(root) if in_git and setupstops.shallow(root) else count  # part of the history: many
    facts = {
        'files': None if names is None else len(names),
        'notes_only': None if kinds is None else bool(kinds) and all(k == 'doc' for k in kinds),
        'archive': stop == 'kit',
        'git': in_git,
        'commits': int(count) if count and count.strip().isdigit() else (0 if in_git and count is None else None),
        'origin': in_git and _git(root, 'remote', 'get-url', 'origin') is not None,
        'source': None if kinds is None else kinds.count('code'),
    }
    return facts, dict.fromkeys(
        facts, 'the folder itself (%s)' % ("git's list of files" if in_git else 'every file in it')
    )


def old_way(root):
    """(how many, how many bytes) of the old instruction files and tool folders."""
    names = sum(surfaces.find(root), [])
    return len(names), sum(Path(root, n).stat().st_size for n in names if Path(root, n).is_file())


def few_and_small(root, keep_lines):
    """True when the project has instruction files, no tool folder or server file, and every file is small."""
    files, other = surfaces.find(root)

    def small(x):
        f = Path(root, x)
        return (
            f.is_file()
            and f.stat().st_size <= surfaces.BIG
            and len(f.read_text(errors='replace', encoding='utf-8').splitlines()) <= keep_lines
        )

    return bool(files) and not other and all(small(x) for x in files)


def unread(signs):
    """The places the scan did not read, said short: files that are not text as a group, the rest five and a count."""
    gone = [x for x in signs if x.startswith('not read: ')]
    pics = [x for x in gone if x.endswith('(not plain text)')]
    rest = [x for x in gone if not x.endswith('(not plain text)')]  # one pass each: a very large project has 60,000
    text = (
        '%d files that are not text were not read' % len(pics)
        if len(pics) > 1
        else '1 file that is not text was not read'
    ) * bool(pics)
    return '; '.join(filter(None, [few(rest), text]))


def installed(root, raw):
    """True when the settings file holds something and is not the kit's own stamped file: an older install."""
    return bool(raw) and not _try(older.stamped, root, raw, Path(root) / '.factory' / 'config.json')


NOT_READ_AGAIN = "not read again: no file changed since set-up's settings landed, but I did not read them, so not sure"


def unchanged_since_setup(root):
    """True only when no tracked file and no file in the folder differs from the commit that landed set-up's settings:
    then, and only then, the long read of every file for a sign of a deploy is left out (and said, never "no")."""
    at = _git(root, 'log', '-1', '--format=%H', '--', '.factory/config.json')
    if not at or not at.strip():
        return False
    changed = _git(root, 'diff', '--name-only', at.strip(), 'HEAD')
    dirty = _git(root, '--no-optional-locks', 'status', '--porcelain')  # a look refreshes nothing
    return changed == '' and dirty == ''


def waiting_pr(root):
    """True when set-up's settings branch is on the origin: the settings wait for their merge."""
    got = run_command(['git', '-C', str(root), 'ls-remote', '--heads', 'origin', 'factory/setup*'], timeout=10)
    return got.returncode == 0 and bool(got.stdout.strip())


FIRST_STEP = (
    'Run `factory fresh --look` first (this folder holds an old way of working; it reads it and writes nothing), then: '
)


def first_step(root, todo):
    """`todo`, led by the look when the folder holds old instruction files or tool folders."""
    return FIRST_STEP + todo[0].lower() + todo[1:] if _try(lambda: sum(surfaces.find(root), [])) else todo


def gather(root, owner=None):
    """(facts, sources, named): every fact of the call, what it was read from, and the files that made a hazard true
    (`named`, for the sentences). `owner` holds the owner's answers (`new_repo` 'yes', 'no' or 'unsure';
    `outside_wiring`, `must_stay`, `typed_new_home`)."""
    root, owner = Path(root), owner or {}
    facts, sources = shape(root)
    named, path = {}, root / '.factory' / 'config.json'
    if facts['git']:
        raw = (_try(lambda: json.loads(path.read_text(encoding='utf-8-sig'))) if path.is_file() else {}) or {}
        cfg, was = dict(DEFAULTS, **raw), installed(root, raw)
        old = _try(older.facts, root, cfg, was)
        current = not was and duties.settled(cfg) and unchanged_since_setup(root)  # nothing to read again
        deploy = None if current else _try(deploysigns.signs, root, cfg, owner.get('project') == 'new')
        small = _try(few_and_small, root, int(cfg.get('keep_file_lines') or 40))
        size = _try(old_way, root) or (None, None)
        got = lambda k: None if old is None else bool(old.get(k))  # noqa: E731
        facts.update(
            older_install=None if old is None else was,
            timed_job_writes=got('timed_job_writes'),
            merge_hooks=got('merge_hooks'),
            checks_read_instruction_files=got('checks_read_instruction_files'),
            deploy_sign=None if deploy is None else bool(deploy),
            old_files=size[0],
            old_bytes=size[1],
            harmless=small,
        )
        sources.update(READ, old_bytes=READ['old_files'])
        sources['deploy_sign'] = READ['deploy_sign'] if not current else NOT_READ_AGAIN
        named = {
            'timed_job_writes': ', '.join(map(str, (old or {}).get('timed_job_writes') or [])),
            'deploy_sign': signkinds.said(deploy or []),
            'outside_wiring': signkinds.wiring(deploy or []),
            'timed_runs': ', '.join((old or {}).get('timed_job_runs') or []),
            'skipped_files': _try(surfaces.skipped, root) or 0,
            'timed_why': '; '.join((old or {}).get('timed_job_why') or []),
            'timed_outside': ', '.join((old or {}).get('timed_outside') or []),
            'deploy_unread': unread(deploy or []),
        }
    else:  # no git: nothing of a history, a timer or a hook exists to be found
        facts.update({k: False for k in ORDER[7:12]}, old_files=0, old_bytes=0, harmless=False)
        sources.update(dict.fromkeys([*READ, 'old_bytes'], 'this folder holds no git, so there is no history to read'))
    for k in OWNER:
        facts[k] = owner.get(k, 'unsure' if k == 'new_repo' else False)
        sources[k] = 'your answer' if k in owner else 'not said: taken as no'
    sources['outside_wiring'] = (
        'your answer' if 'outside_wiring' in owner else 'not asked: no sign of a deploy was found'
    )
    return {k: facts[k] for k in ORDER}, sources, named
