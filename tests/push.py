"""Push the branch you are on, and only a tree that passed: `python3 tests/push.py`.

It refuses a tree with changes that are not committed (they would be tested and not pushed), fetches main (a copy
that has only its own branch would skip the change-note check without saying so), merges the branch's head, runs the
fast set on the merged tree and pushes if that passed: exactly the commit it tested (a commit or an edit made in the
checkout while the checks ran stops the push, and nothing is uploaded). When someone else pushed in the meantime it
merges again and takes a second look at that tree before it tries once more: the tests either side of the merge
touched, the tests that hold the whole tree (documents, published words, ceilings, the walks) and every closing check.
Two pushes that each passed can fail together, and a red head costs everyone more than the second look does. It
never forces.
Standard library only, and nothing newer than Python 3.9."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRIES = 12  # a second look is short, and on a busy branch most of them lose the race


def sh(*argv):
    """The exit code of a command run at the root of the kit, its output left on the screen."""
    return subprocess.run(list(argv), cwd=str(ROOT)).returncode


def marks_line(path):
    """One closing line: how many known faults of the first-day walk stand in this run, and how many are stale (their
    test passed: the fault is fixed, remove the mark: `python3 tests/firstday_marks.py` names them)."""
    try:
        rows = Path(path).read_text().split('\n')
    except OSError:
        rows = []
    stale = sorted(r.split(' ', 1)[1] for r in rows if r.startswith('stale '))
    return 'first-day walk, known faults marked: %d stand, %d stale%s' % (
        sum(r.startswith('fails ') for r in rows),
        len(stale),
        ' (remove the mark of: %s)' % ', '.join(stale) if stale else '',
    )


def branch():
    r = subprocess.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=str(ROOT), capture_output=True, text=True)
    return r.stdout.strip()


def head(root=ROOT):
    """The commit the checkout is on."""
    return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=str(root), capture_output=True, text=True).stdout.strip()


def unsaved(root=ROOT):
    """What git says is changed or untracked in the tree: a test run would see it and the push would not carry it."""
    try:
        r = subprocess.run(['git', 'status', '--porcelain'], cwd=str(root), capture_output=True, text=True)
    except OSError:
        return 'git status failed'
    return r.stdout.strip() or ('git status failed' if r.returncode else '')


WHOLE = re.compile(r'doc|words|published|ceilings|audit_a3|imports_alone|glossary|walk|end_to_end|push')
WALKS = re.compile(r'walk|end_to_end')  # the whole walks: the slow part of a second look
CODE = ('scripts/', 'tests/', 'skills/', 'templates/', 'cloud/', 'examples/', 'packs/', 'profiles/')


def git_names(root, *argv):
    r = subprocess.run(['git'] + list(argv), cwd=str(root), capture_output=True, text=True, check=False)
    return r.stdout.split() if r.returncode == 0 else None


def touched(root=ROOT):
    """(mine, theirs): the files each side of the merge just made changed since the two last agreed (this copy's work,
    and what the others pushed meanwhile), or None when the last commit is not a merge of two sides."""
    base = git_names(root, 'merge-base', 'HEAD^1', 'HEAD^2')
    if not base:
        return None
    mine = git_names(root, 'diff', '--name-only', base[0], 'HEAD^1')
    theirs = git_names(root, 'diff', '--name-only', base[0], 'HEAD^2')
    return None if mine is None or theirs is None else (mine, theirs)


def second_look(sides, tests):
    """The test files to run after a second merge: every one either side touched, and every one that holds the whole
    tree to something (the documents, the published words, the ceilings, the reach of modules, the walks). The walks
    are left out when one side changed no code, tests, skills or templates (documents only): each side passed them
    alone, and a walk cannot newly fail from what only documents changed. None means all of them: the sides of the
    merge could not be told."""
    if sides is None:
        return None
    mine, theirs = sides
    named = {Path(f).stem for f in mine + theirs if f.startswith('tests/test_') and f.endswith('.py')}
    both_code = all(any(f.startswith(CODE) for f in side) for side in sides)
    return sorted(
        t for t in tests if t in named or (WHOLE.search(t) and (both_code or not WALKS.search(t) or t == 'test_push'))
    )


def again(sh=sh, touched=touched):
    """0 when the tree as merged a second time passes its second look. Two pushes that each passed can fail together (a
    rule one adds and a file the other adds that breaks it), and only the merged tree shows it. The whole fast set
    again would let a busy branch starve a push, so the second look runs the tests either side touched, the tests that
    hold the whole tree, and every closing check (lint, change notes, ceilings)."""
    names = second_look(touched(), sorted(p.stem for p in (ROOT / 'tests').glob('test_*.py')))
    return sh(sys.executable, 'tests/fast.py', *([] if names is None else ['--only', ','.join(names)]))


OLDEST = 'python3.9'  # the oldest Python the kit supports (what a Mac ships)
PATCH = '3.9.6'  # and its oldest patch level, the one that behaves worst: the older look is made on it when it is there


def oldest_python():
    """The oldest supported Python on this computer (its path), or '' when it is not installed: 3.9.6 from `uv python
    find 3.9.6` first, then any `python3.9`."""
    uv = shutil.which('uv')
    try:
        found = (
            subprocess.run([uv, 'python', 'find', PATCH], capture_output=True, text=True, timeout=60).stdout.strip()
            if uv
            else ''
        )
    except subprocess.TimeoutExpired:  # a stuck uv does not hold the push
        found = ''
    return (
        found
        if found and os.access(found, os.X_OK)
        else shutil.which(OLDEST)
        or next((p for p in (os.path.expanduser('~/.local/bin/' + OLDEST),) if os.access(p, os.X_OK)), '')
    )


def named(python):
    """The interpreter as it is said first: its version and its path."""
    code = 'import sys; print("Python %d.%d.%d" % sys.version_info[:3])'
    done = subprocess.run([python, '-c', code], capture_output=True, text=True)
    return '%s (%s)' % (done.stdout.strip() or 'a Python that did not answer', python)


RIGHTS = re.compile(r'chmod|0o4|read-only|os\.link|Permission')  # the words of file rights
LINKED = (  # the modules that failed behind a temporary folder reached through a link (a Mac's /var): kept by name
    'test_a_project_behind_a_link_is_one_folder test_command_exit_codes test_hook test_the_old_plan_of_a_real_project '
    'test_w22_fs_05_names test_w22_fs_10 test_w22_fs_15 test_w22_fs_16 test_w22_fs_21 test_w22_fs_21_core '
    'test_w22_fs_21_round2 test_w22_fs_44 test_w22_fs_45 test_w22_fs_p_group2 test_w22_newhome test_where '
    'test_git_patterns_are_portable test_w22_fs_07_scan test_w22_fs_35_look test_w22_fs_49 '
    'test_w22_uninstall_keeps_yours test_w22_secret_rule'
).split()


def rights_modules(tests=None):
    """The test modules that touch file rights or compare paths (by the words above in their source), and the ones that
    failed behind a link, less the whole walks (slow, and they hold no rights of their own)."""
    found = set(LINKED)
    for path in sorted((ROOT / 'tests').glob('test_*.py')):
        if RIGHTS.search(path.read_text(errors='replace')) and not WALKS.search(path.stem):
            found.add(path.stem)
    return sorted(found if tests is None else found & set(tests))


def not_root(sh=sh, is_root=lambda: os.geteuid() == 0):
    """0 when the rights modules pass as a user that is not root, in a copy of the checkout it owns, with every
    temporary folder behind a link. Root ignores the read-only bit and a link is a Mac's /var: a fault only they show
    passes every test that runs as root. Skipped (0) where this account is not root already: it is the run itself."""
    if not is_root():
        return 0
    return sh(sys.executable, 'tests/fast.py', '--non-root', '--linked-tmp', '--only', ','.join(rights_modules()))


def push(
    sh=sh,
    again=again,
    name=None,
    say=print,
    dirty=None,
    oldest=oldest_python,
    name_of=named,
    head=head,
    is_root=lambda: os.geteuid() == 0,
):
    """0 when the branch was pushed. `sh` and `again` are passed in so that a test can stand in for git."""
    name, dirty = name or branch(), dirty or unsaved
    old = oldest()  # the older look, found once and said first: a run on 3.9.25 is never taken for one on 3.9.6
    say(
        'judged on %s and %s%s'
        % (
            name_of(sys.executable),
            name_of(old) if old else 'no older Python (see below)',
            '; the rights modules also run as a user that is not root, on %s only (that user cannot reach a Python in '
            "root's folder)" % name_of(sys.executable)
            if is_root()
            else '',
        )
    )
    if name in ('', 'HEAD', 'main'):
        say('not pushed: tests/push.py pushes a working branch, and this is %r' % name)
        return 1
    if dirty():
        say('not pushed: commit or put away your changes first: only what is committed is pushed and tested')
        return 1
    if sh('git', 'fetch', '-q', 'origin', '+main:refs/remotes/origin/main') != 0:
        say('not pushed: main could not be fetched, and the change-note check needs it')
        return 1
    os.environ['FACTORY_LINT_REQUIRED'] = '1'  # an upload's checks never close with the lint unrun (tests/fast.py)
    for attempt in range(TRIES):
        if sh('git', 'fetch', '-q', 'origin', name) != 0:
            say('not pushed: the head of %s could not be fetched' % name)
            return 1
        if sh('git', 'merge', '-q', '--no-edit', 'FETCH_HEAD') != 0:
            say('not pushed: the merge with the head of %s needs your hand' % name)
            return 1
        tested = head()  # the merged commit the checks run on, and the one that is uploaded
        marks = os.path.join(tempfile.mkdtemp(), 'marks')  # how the first-day walk's marked faults ended in this run
        os.environ['FIRSTDAY_MARKS_LOG'] = marks
        check = sh(sys.executable, 'tests/fast.py') if attempt == 0 else again()
        if check != 0:
            say('not pushed: the %s failed on the merged tree' % ('fast set' if attempt == 0 else 'second look'))
            return 1
        if attempt == 0:  # a second time, under the oldest supported Python and with it as `python3` for every child
            if not old:
                say('not run on Python 3.9: install it with `uv python install 3.9.6`')
            elif sh(sys.executable, 'tests/fast.py', '--python', old) != 0:
                say('not pushed: the fast set failed under Python 3.9 (%s)' % old)
                return 1
        if attempt == 0 and not_root(sh, is_root) != 0:  # as a user that is not root, behind a link, as a Mac is
            say('not pushed: the rights modules failed as a user that is not root (or behind a temporary link)')
            return 1
        if head() != tested or dirty():  # a commit or an edit made while the checks ran is not what they checked
            say('not pushed: the checkout changed while the checks ran: nothing was uploaded; run it again')
            return 1
        if sh('git', 'push', '-q', 'origin', '%s:refs/heads/%s' % (tested, name)) == 0:  # exactly the commit tested
            if os.path.exists(marks):  # only when a walk wrote to it (a stand-in fast set writes nothing)
                say(marks_line(marks))
            say('pushed %s' % name)
            return 0
    say('not pushed: %s moved %d times while this ran; run it again' % (name, TRIES))
    return 1


if __name__ == '__main__':
    sys.exit(push())
