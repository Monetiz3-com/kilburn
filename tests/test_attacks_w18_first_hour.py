"""An owner in practice mode who follows the guide and presses Enter where it says to."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_mergejob
import test_plan_screen
import test_wizard

from sfk import page


class ThePageGivesTheOwnerTheLineForThePlan(test_plan_screen.Screen):
    def test_w18_2_the_plan_screen_carries_the_one_line_the_owner_copies(self):
        self.cfg.update(approval_source='records', checks_on='runner')
        pr = self.reach_owner()
        body, _data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        line = 'approve-local --item plan/%d --version %s --value approve' % (pr['number'], pr['head']['sha'])
        self.assertIn(line, body)


for _name in [n for n in dir(test_plan_screen.Screen) if n.startswith('test_')]:
    setattr(ThePageGivesTheOwnerTheLineForThePlan, _name, None)


class ThePracticeMachinePassGrades(test_mergejob.MachinePass):
    __slow__ = False  # an attack test is never left out of the fast set, whatever the class it borrows from

    def test_w18_1_a_practice_project_is_graded_without_a_container_wrapper(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine(wrapper='')
        self.assertFalse(any('container wrapper' in x or 'not graded' in x for x in lines), lines)
        self.assertTrue(self.p.gh.merges, lines)  # graded, and landed on the owner's approval

    def test_w18_1_a_real_project_is_not_graded_without_one(self):
        self.p = test_mergejob.Project(
            {'mode': 'real', 'test_cmd': 'true', 'page_issue': self.PAGE}, files=test_mergejob.FEATURE
        )
        self.p.gh.add_issue(self.PAGE, 'old', labels=('factory-page',), title='Page')
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines = self.machine(wrapper='')
        self.assertIn('not run: This project is marked as real work, but no container wrapper is set', lines[0])


for _name in [n for n in dir(test_mergejob.MachinePass) if n.startswith('test_') and 'w18' not in n]:
    setattr(ThePracticeMachinePassGrades, _name, None)


class AnInterruptedSetUpLeavesNothingAndTheSameAnswersWorkAgain(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def go(self, runner, builder):
        from unittest import mock

        from _paths import REAL_CLEAN

        from onboarding import wizard

        lines = []
        with mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN):
            code = wizard.run(
                self.root,
                out=lines.append,
                answers=dict(test_wizard.NINE, project='new', checks_on='computer', publish='y'),
                env={},
                prove=lambda *a: [],
                gh=(runner, builder),
            )
        return code, '\n'.join(lines)

    def tree(self):
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob('*')
            if p.is_file() and '.git' not in p.relative_to(self.root).parts and 'handover' not in p.parts
        )

    def test_w18_7_and_43_a_publish_that_failed_leaves_no_file_and_the_same_answers_then_work_and_leave_none(self):
        from unittest import mock

        from fake import FakeGitHub
        from sfk.common import FactoryError

        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        before = self.tree()
        real = builder.create_pr
        builder.create_pr = mock.Mock(side_effect=FactoryError('network lost'))
        code, said = self.go(runner, builder)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.tree(), before, said)  # the failed run left nothing behind
        builder.create_pr = real
        code, said = self.go(runner, builder)  # the same answers, a clean second run
        self.assertEqual(code, 0, said)
        self.assertEqual(self.tree(), before, said)  # and the pull request carries them: none stays here
        self.assertTrue(builder.created_prs)


class EnterWhereTheGuideSaysEnter(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp
    written = test_wizard.NineQuestions.written

    def enter(self, **more):
        from onboarding import wizard

        from fake import FakeGitHub

        answers = {k: v for k, v in test_wizard.ANSWERS.items() if k not in ('logins_in', 'merger')}
        answers.update(project='new', checks_on='computer', publish='n', **more)
        return wizard.run(
            self.root, out=lambda *_: None, answers=answers, env={}, prove=lambda *a: [], gh=(FakeGitHub(),) * 2
        )

    def test_w18_3_and_50_enter_on_the_logins_and_the_landing_account_writes_real_accounts_never_blank_ones(self):
        self.assertEqual(self.enter(mode='practice'), 0)
        accounts = self.written()['accounts']
        self.assertEqual((accounts['builder'], accounts['reviewer']), ('acme-builder', 'acme-reviewer'))
        self.assertEqual(accounts['merger'], 'acme-runner')  # your own login lands the work in practice

    def test_w18_50_real_work_has_no_default_landing_account_and_asks_in_plain_words(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as why:
            self.enter(mode='real', understood='yes')
        self.assertIn('lands work', str(why.exception))


if __name__ == '__main__':
    unittest.main()
