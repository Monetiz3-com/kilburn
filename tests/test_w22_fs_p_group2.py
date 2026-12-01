"""What set-up says it will write, and the end of the first day: every path set-up creates outside the project is in
the printed list; the hand-over is written; doctor asks the guard to refuse a push to main and reads "not installed" for
skills only when none of the kit's own is there."""

import copy
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import handoff
from freshstart import hookprobe, outside
from onboarding import install, setup
from test_chat_words_in_setup import Setup, second_tools_guard_shown

from fake import CFG
from helpers import sh
from sfk import agents

GIT_CHURN = ('objects', 'refs', 'logs', 'index', 'FETCH_HEAD', 'ORIG_HEAD', 'HEAD', 'COMMIT_EDITMSG', 'packed-refs')


class WhatSetUpWritesOutsideTheProject(Setup):
    def setUp(self):
        super().setUp()
        second_tools_guard_shown(self)  # this test is about something else than the arrangement of tools

    """Set-up runs with a scratch home folder; the whole home, the whole project (its .git too, but for git's own
    churn, named above) and the records folder are compared before and after against the printed list."""

    def snap(self, home):
        out = {}
        for base in (home, self.root.parent / '.factory-records', self.root):
            for d, ds, fs in os.walk(str(base)):
                rel = os.path.relpath(d, str(self.root)) if base == self.root else ''
                if rel == '.git' or rel.startswith('.git' + os.sep):
                    ds[:] = [x for x in ds if x not in GIT_CHURN]
                    fs = [x for x in fs if x not in GIT_CHURN]
                for n in fs:
                    f = os.path.join(d, n)
                    out[f] = Path(f).read_bytes()
        return out

    def created_outside(self, says, hide=()):
        home = tempfile.mkdtemp()
        before = self.snap(home)
        env = {'HOME': home, 'XDG_CONFIG_HOME': os.path.join(home, '.config')}
        with (
            mock.patch.dict(os.environ, env),
            mock.patch('sfk.common.owner_asks'),
            mock.patch('sys.stdin', mock.Mock(isatty=lambda: True)),
        ):
            self.by_hand(says)
        after = self.snap(home)
        self.home = home
        return sorted(p for p, data in after.items() if before.get(p) != data)

    def printed_block(self):
        out, on = [], False
        for line in self.lines:
            on = on or 'What I would write' in line
            if on:
                out.append(line)
            if on and line.startswith('I leave alone'):
                break
        return '\n'.join(out)

    def named(self, p, block):
        """A folder behind a link is one folder under either name: the list may print one, the walk the other."""
        real = os.path.realpath(p)
        names = {p, real, os.path.relpath(real, os.path.realpath(str(self.root)))}
        folders = [
            os.path.realpath(q) for q in re.findall(r'(/\S+?)(?=\s|$|:|,)', block)
        ]  # a folder holds what is inside
        return any(n in block for n in names) or any(real.startswith(q.rstrip('/') + os.sep) for q in folders)

    def covered(self, made, block=None):
        block = block if block is not None else self.printed_block()
        self.assertIn('What I would write', block, 'the list of what is written is not printed')
        for p in made:
            self.assertTrue(self.named(p, block), '%s is written and is not in the printed list:\n%s' % (p, block))

    def test_every_path_set_up_writes_is_in_the_printed_list(self):
        made = self.created_outside([('Write it', 'y'), ('Send the', 'n')])
        shown = [os.path.relpath(p, str(self.root)) if p.startswith(str(self.root)) else p for p in made]
        for must in ('approval-', 'origins.json', 'project.next.md', 'info/exclude', 'kit-setup-digest'):
            self.assertTrue([x for x in shown if must in x], (must, shown))
        self.covered(made)

    def test_dropping_any_one_path_from_the_list_is_seen(self):
        made = self.created_outside([('Write it', 'y'), ('Send the', 'n')])
        block = self.printed_block()
        for must in ('approval-', 'origins.json', 'project.next.md', 'info/exclude', 'kit-setup-digest'):
            cut = '\n'.join(x for x in block.splitlines() if must not in x)
            cut = cut.replace(must, '')
            with self.assertRaises(AssertionError, msg=must):
                self.covered(made, cut)

    def test_the_same_holds_when_a_typed_deploy_no_is_recorded(self):
        self.deploy_workflow()
        made = self.created_outside([('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertTrue([p for p in made if p.endswith('approvals') or '/approvals/' in p], made)
        self.covered(made)


class TheNoteForTomorrow(Setup):
    def test_the_hand_over_is_written_at_its_one_name_and_its_first_words_are_printed(self):
        self.by_hand([('Write it', 'y'), ('Send the', 'n')])
        note = handoff.where(self.root)
        self.assertTrue(note.is_file())
        self.assertIn('mode: practice', note.read_text())
        self.assertIn('The next steps are in %s.' % note, self.said())

    def test_git_is_told_to_leave_the_note_alone_so_status_stays_as_it_was(self):
        note = handoff.where(self.root)
        note.parent.mkdir(parents=True)
        note.write_text('x\n')
        self.assertIn('.factory/', sh('git', 'status', '--porcelain', cwd=self.root))
        outside.keep_out_of_git(self.root)
        outside.keep_out_of_git(self.root)  # twice: one line
        self.assertEqual(sh('git', 'status', '--porcelain', cwd=self.root).strip(), '')
        self.assertEqual((self.root / '.git' / 'info' / 'exclude').read_text().count('.factory/work/'), 1)

    def test_nothing_is_written_when_set_up_is_not_confirmed(self):
        self.by_hand([('Write it', 'n')])
        self.assertFalse(handoff.where(self.root).exists())


class DoctorAsksTheGuard(unittest.TestCase):
    def doctor(self):
        lines = []
        setup.doctor(copy.deepcopy(CFG), out=lines.append)
        return [x for x in lines if 'did not refuse a push to main' in x]

    def test_the_real_guard_refuses_and_no_problem_is_printed(self):
        self.assertEqual(hookprobe.problem(), '')
        self.assertEqual(self.doctor(), [])

    def test_a_guard_that_allows_is_a_problem_in_doctor(self):
        allows = {'hooks': {'PreToolUse': [{'hooks': [{'command': 'echo "{}"'}]}]}}
        with mock.patch.object(agents, 'hook_settings', return_value=allows):
            self.assertEqual(len(self.doctor()), 1)

    def with_guard(self, command):
        guard = {'hooks': {'PreToolUse': [{'hooks': [{'command': command}]}]}}
        with mock.patch.object(agents, 'hook_settings', return_value=guard):
            return hookprobe.problem()

    def test_exit_2_alone_is_not_the_guards_refusal(self):
        for what, command in (
            ('a guard that is not there', 'python3 /nonexistent_hook.py'),
            ('a guard that dies with a traceback', 'echo "Traceback (most recent call last)" >&2; exit 2'),
            ('a guard that exits 2 and says nothing', 'exit 2'),
            (
                'the wrapper saying the guard did not answer',
                'echo "factory: the guard did not answer, so the call is refused" >&2; exit 2',
            ),
        ):
            self.assertIn('did not refuse a push to main', self.with_guard(command), what)

    def test_the_deny_answer_counts_only_from_a_guard_that_ended_well(self):
        deny = json.dumps({'hookSpecificOutput': {'permissionDecision': 'deny'}})
        self.assertEqual(self.with_guard("echo '%s'" % deny), '')
        self.assertIn('did not refuse a push to main', self.with_guard("echo '%s'; exit 1" % deny))

    def test_the_guards_own_refusal_is_one_in_either_form(self):
        deny = json.dumps({'hookSpecificOutput': {'permissionDecision': 'deny'}})
        self.assertEqual(self.with_guard("echo '%s'" % deny), '')
        self.assertEqual(self.with_guard('echo "factory: a push to main is not allowed" >&2; exit 2'), '')


class SkillsNotInstalled(unittest.TestCase):
    def said(self, files):
        root = Path(tempfile.mkdtemp())
        skills = install.target(root, {}, 'claude-code')[0]
        for name, text in files.items():
            (skills / name).mkdir(parents=True)
            (skills / name / 'SKILL.md').write_text(text)
        lines = []
        install.doctor(root, {}, out=lines.append)
        return [x for x in lines if 'kit skills not installed' in x and 'claude-code' in x]

    def test_a_folder_holding_only_the_owners_own_skill_reads_as_not_installed(self):
        self.assertEqual(len(self.said({'mine': '---\nname: mine\ndescription: x\n---\nmy own\n'})), 1)

    def test_a_folder_with_one_skill_the_kit_wrote_does_not(self):
        stamp = '\n<!-- factory-kit %s sha256:%s -->\n' % ('1.0.0', 'a' * 64)
        self.assertEqual(self.said({'one': '---\nname: one\ndescription: x\n---\nkit text' + stamp}), [])


if __name__ == '__main__':
    unittest.main()
