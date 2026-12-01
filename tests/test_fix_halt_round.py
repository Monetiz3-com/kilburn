"""The owner's halt and `resume`, as a person types them: the halt holds from the moment it is typed, `resume` ends it
once for every loop and account, says what it ended and what is still paused and the word that ends that; the help lists
every form."""

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from management import command, controls, roster
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import approvals, common, halts, mergejob, runner


class Halt(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project(
            {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.outside / 'records'), 'owners': ['olive']},
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.cfg, self.root, self.gh = self.p.cfg(), self.p.root, self.p.gh
        self.runner_gh = lambda cfg: self.gh

    def type(self, cmd, *words, who=''):
        a = SimpleNamespace(cmd=cmd, words=list(words), who=who)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch('commandline.refusals.no_settings', lambda: 'x'):
            command.run(a, self.root, self.cfg, lambda cfg: cfg, self.runner_gh, None)
        return out.getvalue()

    def pause(self, scope='team', at='2030-01-01T08:00:00Z'):
        approvals.Store(self.outside / 'records').put(
            {'item': 'control/' + scope, 'version': '1', 'value': 'pause', 'who': 'olive', 'at': at, 'via': 'practice'}
        )

    def test_the_halt_holds_from_the_moment_it_is_typed_before_any_pass(self):
        said = self.type('halt')
        self.assertIn('It is in force now', said)
        self.assertTrue(common.halt_file(self.root).exists())  # not waiting for a pass to find the record
        self.assertTrue(common.merge_halt_file(self.root).exists())

    def test_resume_right_after_halt_ends_it_and_no_loop_raises_it_again(self):
        self.type('halt')
        said = self.type('resume')
        self.assertIn('resumed; the team was halted because', said)
        self.assertIn("The owner's halt is ended for every runner and checks machine", said)
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())
        lines = runner.tick(self.gh, self.cfg, self.root, launch=lambda *a: (False, None))
        self.assertFalse(any('halted' in x for x in lines), lines)
        mergejob.machine_once(self.gh, self.cfg, self.root, out=lambda *_: None)
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())
        self.assertEqual(controls.in_force(self.cfg, self.root), {})  # and the roster no longer says it is set

    def test_the_other_loops_own_account_does_not_raise_it_again_after_resume(self):
        self.type('halt')  # applied under the runner's account (the mark is kept per account)
        self.type('resume')
        self.gh.me = 'machine-account'  # the checks machine reads with an account of its own
        halts.sync(self.gh, self.cfg, self.root)
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())

    def test_a_plain_resume_with_several_things_held_lists_each_with_the_word_that_ends_it(self):
        self.pause()
        self.pause('role:builder', at='2030-01-01T08:01:00Z')
        said = self.type('resume')
        self.assertIn('Still paused: the whole team is paused', said)
        self.assertIn('`factory resume everything`', said)
        self.assertIn('`factory resume role builder`', said)
        self.assertEqual(controls.in_force(self.cfg, self.root), {'team': 'pause', 'role:builder': 'pause'})
        self.type('resume', 'everything')
        self.assertEqual(controls.in_force(self.cfg, self.root), {'role:builder': 'pause'})

    def test_a_plain_resume_ends_a_bare_pause_when_it_is_the_only_thing_held(self):
        self.pause()
        said = self.type('resume')
        self.assertIn("The whole team's pause is ended", said)
        self.assertNotIn('Still paused', said)
        self.assertEqual(controls.in_force(self.cfg, self.root), {})

    def test_an_order_about_a_card_that_is_not_there_is_refused_and_one_about_a_card_that_is_there_is_not(self):
        from sfk.common import FactoryError

        for cmd in ('first', 'other', 'pause'):
            words = ('card', '3') if cmd == 'pause' else ('3',)
            with self.assertRaises(FactoryError, msg=cmd) as why:
                self.type(cmd, *words)
            self.assertIn('There is no card #3 here', str(why.exception))
        self.assertEqual(controls.in_force(self.cfg, self.root), {})  # nothing was written
        self.gh.add_issue(3, '## Goal\nx\n', labels=(self.cfg['label'],))
        self.assertIn('Card 3 takes the next free place', self.type('first', '3'))
        self.gh.close_issue(3)
        self.type('pause', 'card', '3')  # a closed card is still a card
        self.gh.issues_.pop(3)
        self.assertIn('Resumed', self.type('resume', 'card', '3'))  # and an order about a card gone can still be ended

    def test_the_help_lists_every_form_of_resume(self):
        shown = []

        class Sub:
            def add_parser(self, name, **k):
                parser = mock.Mock()
                parser.add_argument = lambda *a, **kw: shown.append((name, kw.get('help', '')))
                return parser

        command.add(Sub())
        text = ' '.join(h for n, h in shown if n == 'resume')
        for word in ('everything', 'card 3', 'role builder', 'side primary', 'after a stop'):
            self.assertIn(word, text)

    def test_the_roster_keeps_no_halt_after_resume(self):
        self.type('halt')
        self.assertEqual(controls.in_force(self.cfg, self.root), {'halt': 'halt'})
        self.type('resume')
        self.assertNotIn('halt', controls.in_force(self.cfg, self.root))
        self.assertTrue(callable(roster.rows))

    def test_a_halt_typed_twice_is_one_halt_and_one_resume_ends_it(self):
        self.type('halt')
        self.type('halt')
        self.assertTrue(common.halt_file(self.root).exists() and common.merge_halt_file(self.root).exists())
        self.type('resume')
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())
        runner.tick(self.gh, self.cfg, self.root, launch=lambda *a: (False, None))
        mergejob.machine_once(self.gh, self.cfg, self.root, out=lambda *_: None)
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())

    def test_a_resume_while_github_cannot_be_reached_says_so_and_the_halt_does_not_come_back_by_itself(self):
        self.type('halt')
        down = common.FactoryError('GitHub did not carry out a request')
        with (
            mock.patch.object(self.gh, 'comments', side_effect=down),
            mock.patch.object(self.gh, 'issues', side_effect=down),
        ):
            said = self.type('resume')
        self.assertIn('resumed', said)
        self.assertFalse(common.halt_file(self.root).exists() or common.merge_halt_file(self.root).exists())
        self.assertEqual(controls.in_force(self.cfg, self.root), {})


if __name__ == '__main__':
    unittest.main()
