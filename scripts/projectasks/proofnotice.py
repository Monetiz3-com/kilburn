"""The proof that the project's tests notice a fault, in the parts that read and say (the proof is `sfk/gates.py`):
which files are broken one at a time, how many the tests noticed, a thin suite said as a problem the owner can act
on, the copy the proof runs on, the warning about unsaved work and the time question from the measured run."""

import math

from sfk.common import git

SAMPLE = 10  # files broken one at a time


def sample(files, cfg):
    """At most `proof_sample_files` of `files`, spread evenly over the sorted list, so the same project gives the same
    sample every time (the whole list when it is that short)."""
    files, n = sorted(files), max(1, int(cfg.get('proof_sample_files') or SAMPLE))
    return files if len(files) <= n else [files[i * len(files) // n] for i in range(n)]


def notice(gcfg, clean, files):
    """(files whose fault the tests noticed, files broken, files that take a fault, files whose run did not finish):
    each sampled file alone is broken, the gate's command run and the file put back. Only a test that failed counts as
    noticing: a run that timed out or whose tool did not start is counted as broken and not noticed, and said apart. A
    failing run counts when it shows the fault (any failure does, where a broken file cannot fail the build instead)."""
    from sfk import gates

    hit = tried = unrun = 0
    able = [f for f in files if gates.with_fault(f, gates.tree_read(clean, f.relative_to(clean))) is not None]
    for p in sample(able, gcfg):
        text = gates.tree_read(clean, p.relative_to(clean))
        gates.tree_write(clean, p.relative_to(clean), gates.with_fault(p, text))
        try:
            code, _, said = gates._run_tests(gcfg, clean)
        finally:
            gates.tree_write(clean, p.relative_to(clean), text)
        ran = code not in (124, 127)
        tried, unrun = tried + 1, unrun + (not ran)
        hit += ran and code != 0 and ('planted fault' in said or p.suffix not in gates.JVM)
    return hit, tried, len(able), unrun


def noticed(hit, tried, total, unrun=0):
    """The line printed after a proof: how many of the files broken the tests noticed, what a sample was a sample of,
    and how many could not be run (too slow, or the test tool did not start: never counted as noticed)."""
    of = ' (a sample of %d of the %d source files in the first part of your project where they noticed one)'
    more = (
        ' %d could not be run (too slow, or the test tool did not start) and are not counted.' % unrun if unrun else ''
    )
    return 'The tests noticed a fault in %d of %d files%s.%s' % (
        hit,
        tried,
        of % (tried, total) if tried < total else '',
        more,
    )


def thin(hit, tried, gate, many=False, unrun=0):
    """The problem for a suite that notices a fault in too few of the files broken one at a time; the owner may accept
    it by naming the gate in `gates_unproven_ok`. When every run could not finish the cause is the time or the tool,
    not the tests, and the sentence says so."""
    from sfk import gates, words

    whose = 'the tests of the %s gate' % gate if many else 'the tests'
    if unrun and unrun >= tried:
        parts = (
            '%s could not finish in the time allowed, or the test tool did not start, when I broke your code on purpose'
            % whose.capitalize(),
            'So I cannot show whether they would catch a fault',
            'Raise the time allowed (%s) or fix the test command, then run set-up again'
            % ('`timeout_minutes` of the %s gate in `gates`' % gate if many else '`test_timeout_minutes`'),
        )
    else:
        parts = (
            '%s noticed a fault in only %d of the %d files I broke on purpose, one at a time'
            % (whose.capitalize(), hit, tried),
            'That means a bad change to the other %d would be let through' % (tried - hit),
            'Add a test that uses them, or accept it by naming the gate in `gates_unproven_ok`, then run set-up again',
        )
    said = gates.Unproven(words.say(*parts))
    said.gate = gate
    return said


def clean(dest, main):
    """The scratch copy as the default branch holds it: the edits of the folder are undone and the files git does not
    track are removed (the linked dependency folders stay), so an untracked helper
    file does not make the proof pass."""
    for ref in ('refs/heads/' + main, 'refs/remotes/origin/' + main):
        if git(dest, 'rev-parse', '-q', '--verify', ref, check=False).returncode == 0:
            git(dest, 'checkout', '-q', '-f', '--detach', ref, check=False)
            break
    from sfk.gates import DEPENDENCY_DIRS

    git(dest, 'clean', '-qfd', *(a for d in DEPENDENCY_DIRS for a in ('-e', d)), check=False)


def unsaved(root):
    """The warning when the folder holds work that git does not (edits, new files), '' when it does not."""
    mine = ('.factory', 'docs/plan', 'docs/program', '.gitignore')  # what set-up itself has just written
    names = [
        x for x in git(root, 'status', '--porcelain', check=False).stdout.splitlines() if not x[3:].startswith(mine)
    ]
    if not names:
        return ''
    return (
        'You have %d unsaved or untracked file%s here. I prove your tests on a clean copy of the default branch, so '
        'they are not part of it: commit them first if the tests need them.'
        % (len(names), '' if len(names) == 1 else 's')
    )


def time_question(seconds, current):
    """(the allowance to offer in minutes, the sentence): twice the measured run, at least 5 minutes and a whole number;
    `current` is the setting now."""
    took = max(1, math.ceil(seconds / 60))
    allow = max(5, 2 * took)
    return (
        allow,
        'Your tests took %d minute%s on this computer. Allow up to %d minutes before they count as stuck? (now %s)'
        % (
            took,
            '' if took == 1 else 's',
            allow,
            current,
        ),
    )
