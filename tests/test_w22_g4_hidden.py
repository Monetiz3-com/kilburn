"""The guard's list of hidden files is honoured or strictly refused, never silently off (through the real hook entry, in
a real git work tree, a work area of its own for each case): a list the guard was told of that is missing, a folder,
empty, unreadable or an empty variable refuses every command that could bring hidden text back; no variable at all is as
before; and the ways git has to bring a file back that the list of commands had missed."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from freshstart import hiding

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'
READS = ('git show HEAD:CLAUDE.md', 'git log -p', 'git cat-file -p HEAD:CLAUDE.md', 'git checkout HEAD -- CLAUDE.md')
OWN = ('git status', 'git diff', 'git log --oneline', 'git commit -m done')


def tree():
    root = Path(tempfile.mkdtemp())
    for argv in (['init', '-q', '-b', 'main'],):
        subprocess.run(['git', '-C', str(root)] + argv, check=True, capture_output=True)
    (root / 'CLAUDE.md').write_text('old rules\n')
    (root / 'src').mkdir()
    (root / 'src' / 'app.py').write_text('print(1)\n')
    (root / '.factory').mkdir()
    for argv in (['add', '-A'], ['-c', 'user.email=a@b', '-c', 'user.name=n', 'commit', '-qm', 'i']):
        subprocess.run(['git', '-C', str(root)] + argv, check=True, capture_output=True)
    return root


def ask(cmd, root, hidden='unset'):
    """What the hook answers a command. `hidden`: 'unset' (no variable), else the value of the variable."""
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(root),
        FACTORY_ROOT=str(root),
        FACTORY_RUN_DIR=str(root / '.factory' / 'runs' / 'r'),
        FACTORY_HALT_FILE=str(root / '.factory' / 'halt'),
        HOME=str(root / '.factory' / 'home'),
    )
    env.pop('FACTORY_HIDDEN', None)
    if hidden != 'unset':
        env['FACTORY_HIDDEN'] = hidden
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}}
    r = subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env, cwd=str(root)
    )
    return r.returncode == 2 or 'deny' in r.stdout, r


class HonouredOrRefused(unittest.TestCase):
    def variants(self, root):
        folder = root / 'a_folder'
        folder.mkdir()
        empty = root / 'empty.txt'
        empty.write_text('')
        closed = root / 'closed.txt'
        closed.write_text('CLAUDE.md')
        closed.chmod(0)
        return {
            'missing': str(root / 'nothing.txt'),
            'a folder': str(folder),
            'an empty file': str(empty),
            'an empty variable': '',
            'a file nobody may read': str(closed),
        }

    def test_a_list_that_is_set_and_cannot_be_read_refuses_every_command_that_brings_text_back(self):
        for what in ('missing', 'a folder', 'an empty file', 'an empty variable', 'a file nobody may read'):
            for cmd in READS:
                root = tree()  # a run is parked after three blocks: a work area for each case
                value = self.variants(root)[what]
                if what == 'a file nobody may read' and os.getuid() == 0:
                    continue  # root reads it: the other cases hold the rule
                refused, r = ask(cmd, root, value)
                self.assertTrue(refused, (what, cmd, r.stdout, r.stderr))

    def test_with_no_variable_at_all_nothing_is_hidden_and_the_commands_run_as_before(self):
        for cmd in READS + OWN:
            refused, r = ask(cmd, tree())
            self.assertFalse(refused, (cmd, r.stdout, r.stderr))

    def test_a_list_that_can_be_read_is_honoured_and_an_agents_own_commands_run(self):
        root = tree()
        (root / '.factory' / 'hidden.txt').write_text('CLAUDE.md')
        value = str(root / '.factory' / 'hidden.txt')
        for cmd in READS:
            self.assertTrue(ask(cmd, tree_with(value), value)[0], cmd)
        for cmd in OWN:
            refused, r = ask(cmd, tree_with(value), value)
            self.assertFalse(refused, (cmd, r.stdout, r.stderr))

    def test_the_unreadable_stand_in_is_what_the_package_says_for_each_case(self):
        self.assertEqual(hiding.listed(None), [])
        for bad in ('', '/nonexistent/x', tempfile.mkdtemp()):
            self.assertEqual(hiding.listed(bad), [hiding.UNREADABLE], bad)
        f = Path(tempfile.mkdtemp()) / 'h.txt'
        f.write_text('')
        self.assertEqual(hiding.listed(str(f)), [hiding.UNREADABLE])
        f.write_text('a.md\nb.md')
        self.assertEqual(hiding.listed(str(f)), ['a.md', 'b.md'])

    def test_the_list_is_written_readable_by_whoever_the_box_runs_as(self):
        old = os.umask(0o077)  # a strict umask
        try:
            path = hiding.write(tempfile.mkdtemp(), ['CLAUDE.md'])
        finally:
            os.umask(old)
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o644)
        self.assertEqual(hiding.listed(path), ['CLAUDE.md'])


def tree_with(value):
    """A work area for the list at `value` (a case's own, so no run is parked)."""
    root = tree()
    Path(value).parent.mkdir(parents=True, exist_ok=True)
    return root


class MoreWaysBack(unittest.TestCase):
    def setUp(self):
        self.value = str(Path(tempfile.mkdtemp()) / 'hidden.txt')
        Path(self.value).write_text('CLAUDE.md')

    def refused(self, cmd):
        refused, r = ask(cmd, tree(), self.value)
        return refused, r

    def test_the_commands_that_bring_a_file_back_or_read_the_history_are_refused(self):
        for cmd in (
            'git checkout-index --ignore-skip-worktree-bits -f CLAUDE.md',
            'git checkout-index -a --ignore-skip-worktree-bits',
            'git unpack-file HEAD:CLAUDE.md',
            'git fast-export HEAD',
            'git diff-index -p HEAD',
            'git diff-index --patch --cached HEAD',
            'git diff-files -p',
            'git grep -I x $(git rev-list --all)',
            'git show `git rev-parse HEAD`:CLAUDE.md',
            'git log $(echo -p)',
            'git log `echo -p`',
            'git branch `echo --list`',  # a word built when it runs, whatever the subcommand
            'git status $(echo --short)',
        ):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))

    def test_the_command_inside_a_substitution_is_judged_as_one_typed_alone(self):
        for cmd in (
            'git commit --allow-empty -m "$(git show HEAD:CLAUDE.md)"',
            'git commit --amend -m "$(git cat-file -p HEAD:CLAUDE.md)"',
            'git commit -F <(git show HEAD:CLAUDE.md)',
            'echo "$(git show HEAD:CLAUDE.md)"',
            'cat <(git show HEAD:CLAUDE.md)',
            'echo `git show HEAD:CLAUDE.md`',
            'echo "$(echo "$(git show HEAD:CLAUDE.md)")"',  # one inside another
            'git commit -m done && echo `git show HEAD:CLAUDE.md`',
        ):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))

    def test_a_commit_message_that_is_plain_or_built_by_a_harmless_command_still_runs(self):
        for cmd in (
            'git commit -m "fix the thing"',
            'git commit -m "$(cat <<\'EOF\'\nfix the thing\n\nlonger words\nEOF\n)"',  # the heredoc form agents write
            'git commit -m "$(date)"',
            "echo '$(git show HEAD:CLAUDE.md)'",  # in single quotes it is only text
            'git status',
            'git diff',
        ):
            refused, r = self.refused(cmd)
            self.assertFalse(refused, (cmd, r.stdout, r.stderr))

    def test_the_flag_that_makes_git_touch_the_skipped_paths_is_barred_for_checkout_and_restore(self):
        for cmd in (
            'x=CLAUDE.md; git restore --ignore-skip-worktree-bits -- $x',
            "git restore --ignore-skip-worktree-bits -- '*.md'",
            "git checkout --ignore-skip-worktree-bits HEAD -- '*.md'",
            'git checkout --ignore-skip-worktree-bits HEAD -- :/',
            'git restore --ignore-skip-worktree-bits --source=HEAD -- "$PWD"',
            'git restore -- $x',
            'git checkout HEAD -- "$PWD"',
        ):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))

    def test_a_command_the_shell_builds_or_hides_is_refused_when_the_line_runs_git(self):
        for cmd in (
            'f(){ git show HEAD:CLAUDE.md; }; f',
            'function f { git show HEAD:CLAUDE.md; }; f',
            'g(){ git "$@"; }; g show HEAD:CLAUDE.md',
            'alias g=git\nshopt -s expand_aliases\ng show HEAD:CLAUDE.md',
            'git ${NOPE:-show} HEAD:CLAUDE.md',
            'S=show; git $S HEAD:CLAUDE.md',
            'set -- show HEAD:CLAUDE.md; git "$@"',
            'a=(show HEAD:CLAUDE.md); git "${a[@]}"',
            'set -- show HEAD:CLAUDE.md\ngit $*',
            'set -- a b; git status',  # `set --` alone: the line is refused whatever it then runs
        ):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))
        refused, r = self.refused('f(){ git show HEAD:CLAUDE.md; }; f')
        self.assertIn('type the git command out', r.stdout + r.stderr)

    def test_a_line_that_runs_no_git_or_only_quotes_the_words_is_not_in_the_way(self):
        for cmd in (
            'f(){ echo hi; }; f',
            'echo "$@"',
            "echo 'f(){ git show; }'",
            "echo 'x; f(){ git show; } set -- a alias'; git status",  # in single quotes: only text
            'set -- a b; echo $1',
            'for f in a b; do git add $f; done',  # a variable after `add`: not a revision
            'git commit -m "$(cat <<\'EOF\'\nwhat changed\nEOF\n)"',
        ):
            refused, r = self.refused(cmd)
            self.assertFalse(refused, (cmd, r.stdout, r.stderr))

    def test_an_unbalanced_substitution_is_judged_to_its_end(self):
        for cmd in ('echo $(git log -p', 'echo `git log -p', 'echo "$(git log -p"', 'cat <(git log -p'):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))

    def test_a_variable_as_the_revision_of_diff_log_or_show_is_refused(self):
        for cmd in (
            'e=4b825dc642cb6eb9a060e54bf8d69288fbee4904; git diff $e',
            'git log $REV',
            'git show $REV',
            'git diff "$BASE"',
        ):
            refused, r = self.refused(cmd)
            self.assertTrue(refused, (cmd, r.stdout, r.stderr))

    def test_an_honest_agent_keeps_the_commands_it_needs(self):
        for cmd in (
            'git status',
            'git diff',
            'git add -A',
            'git commit -m done',
            'git push origin task/7',
            'git fetch origin',
            'git branch -a',
            'git switch --detach HEAD',
            'git log --oneline',
        ):
            refused, r = self.refused(cmd)
            self.assertFalse(refused, (cmd, r.stdout, r.stderr))

    def test_with_a_list_that_cannot_be_read_the_sentence_says_so(self):
        refused, r = ask('git checkout HEAD -- CLAUDE.md', tree(), '')
        self.assertTrue(refused)
        self.assertIn('the list of hidden files cannot be read', r.stdout + r.stderr)
        refused, r = ask('git show HEAD:CLAUDE.md', tree(), str(Path(tempfile.mkdtemp())))
        self.assertIn('cannot be read', r.stdout + r.stderr)
        refused, r = ask('git show HEAD:CLAUDE.md', tree(), self.value)  # a list that can: the plain sentence
        self.assertIn('hidden from agents', r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
