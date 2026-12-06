"""The order the guide gives must work (install, then plan open)."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import REAL_CLEAN

import test_plan
import test_plan_card
import test_wizard
from onboarding import install, setup, wizard

from fake import REQ_MIN, FakeGitHub
from repo_helpers import write
from sfk import plan
from sfk.common import FactoryError


class InstallThenPlanOpen(test_plan_card.PlanOpen):
    def test_w17_1_the_files_install_writes_do_not_stop_the_plan_pull_request(self):
        self.project()
        home = self.tmp / 'home'
        home.mkdir()
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            for tool in ('claude-code', 'codex'):
                install.install(self.root, {'project': 'new'}, tool, out=lambda x: None)
        write(self.root, {'docs/plan/requirement.md': REQ_MIN})
        n, number = plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(n, 1)
        self.assertEqual(self.gh.created_prs[0]['head'], 'task/1.p')

    def test_w17_16_an_interrupted_plan_open_leaves_the_plan_and_the_rerun_opens_it(self):
        self.project()
        write(self.root, {'docs/plan/requirement.md': REQ_MIN})
        real = self.gh.create_pr
        self.gh.create_pr = mock.Mock(side_effect=FactoryError('github: connection reset'))
        with self.assertRaises(FactoryError) as why:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertIn('may or may not have been opened', str(why.exception))
        self.assertEqual((self.root / 'docs/plan/requirement.md').read_text(), REQ_MIN)
        first = [n for n, i in self.gh.issues_.items() if i['title'].startswith('Plan')][0]
        self.assertNotEqual(self.gh.issues_[first].get('state'), 'closed')  # the card is kept: none found may be behind
        self.gh.create_pr = real
        n, number = plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        self.assertEqual(n, first)  # the rerun takes the kept card on
        self.assertEqual(self.gh.created_prs[-1]['head'], 'task/%d.p' % n)


for name in dir(test_plan_card.PlanOpen):
    if name.startswith('test_'):
        setattr(InstallThenPlanOpen, name, None)


class SetUpRunTwice(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp

    def run_set_up(self, runner, builder):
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

    def pair(self):
        runner, builder = FakeGitHub(), FakeGitHub()
        builder.create_branch('main', 'x')
        return runner, builder

    def test_w17_4_after_a_failed_publish_the_next_run_publishes_and_does_not_say_nothing_to_change(self):
        runner, builder = self.pair()
        real = builder.create_pr
        builder.create_pr = mock.Mock(side_effect=FactoryError('github: HTTP 502'))
        code, said = self.run_set_up(runner, builder)
        self.assertNotEqual(code, 0, said)
        builder.create_pr = real
        code, said = self.run_set_up(runner, builder)
        self.assertEqual(code, 0, said)
        self.assertNotIn('nothing to change', said)
        self.assertTrue(builder.created_prs, said)

    def test_w17_4_a_settings_branch_with_something_else_on_it_is_not_reused(self):
        runner, builder = self.pair()
        real = builder.create_pr
        builder.create_pr = mock.Mock(side_effect=FactoryError('github: HTTP 502'))
        self.run_set_up(runner, builder)
        builder.create_pr = real
        branch = next(iter(k for k in builder.pushed if k != 'main'))
        builder.pushed[branch]['src/planted.py'] = 'import os\n'  # something an agent pushed there
        code, said = self.run_set_up(runner, builder)
        self.assertEqual(code, 0, said)  # another name is used; nobody is asked to delete a branch by hand
        self.assertNotIn('Delete that branch', said)
        self.assertNotIn('src/planted.py', builder.pushed[builder.created_prs[0]['head']])
        self.assertEqual(builder.pushed[branch]['src/planted.py'], 'import os\n')

    def test_w17_4_a_settings_branch_that_deletes_a_file_is_not_reused(self):
        runner, builder = self.pair()
        real = builder.create_pr
        builder.create_pr = mock.Mock(side_effect=FactoryError('github: HTTP 502'))
        self.run_set_up(runner, builder)
        builder.create_pr = real
        branch = next(iter(k for k in builder.pushed if k != 'main'))
        builder.removed = {
            branch: ['tests/acceptance/T5/test_a.py']
        }  # main minus a test, as GitHub's comparison lists it
        code, said = self.run_set_up(runner, builder)
        self.assertEqual(code, 0, said)  # another name is used; nobody is asked to delete a branch by hand
        self.assertNotIn('Delete that branch', said)
        self.assertNotEqual(builder.created_prs[0]['head'], branch)  # the branch that misses a file is left alone

    def test_w17_11_a_page_issue_someone_else_made_is_not_adopted(self):
        runner, builder = self.pair()
        runner.add_issue(
            7,
            '<!-- factory-page -->\nnot ours',
            labels=['factory-page'],
            title='Factory status page',
            author='stranger',
        )
        self.run_set_up(runner, builder)
        mine = [
            i
            for i in runner.issues_.values()
            if i['user']['login'] != 'stranger' and i['title'] == 'Factory status page'
        ]
        self.assertEqual(len(mine), 1)

    def test_w17_11_a_second_run_before_the_merge_finds_the_page_issue_again(self):
        runner, builder = self.pair()
        self.run_set_up(runner, builder)
        self.run_set_up(runner, builder)
        pages = [i for i in runner.issues_.values() if i.get('title') == 'Factory status page']
        self.assertEqual(len(pages), 1, [i.get('title') for i in runner.issues_.values()])


class BeforeTheSettingsAreMerged(unittest.TestCase):
    def cli(self, *args):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        folder = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', folder], check=True)
        kit = Path(__file__).resolve().parent.parent
        r = subprocess.run(  # HOME is a folder that is not the project
            [sys.executable, str(kit / 'scripts' / 'factory.py'), *args],
            capture_output=True, text=True, cwd=folder,
            env=dict(os.environ, FACTORY_ROOT=folder, HOME=tempfile.mkdtemp()),
        )  # fmt: skip
        return r.returncode, r.stdout + r.stderr

    def test_w17_13_doctor_and_the_commands_say_to_merge_the_settings_pull_request_first(self):
        for args in (('doctor',), ('protect',), ('run', '--once'), ('machine', '--once')):
            code, said = self.cli(*args)
            self.assertNotEqual(code, 0, args)
            self.assertIn('if its settings pull request is open, merge it and pull main', said, args)  # origin unasked
            self.assertNotIn('Run set-up again and correct that answer', said, args)


class ThePlanCheckIsAsStrictAsTheCard(unittest.TestCase):
    def test_w17_19_a_task_path_that_leaves_the_repository_is_refused_by_plan_check(self):
        for bad in ('../x', '/etc/passwd', 'src/../../x'):
            wave = test_plan.wave([test_plan.task('A', paths=[bad]), test_plan.task('B', ['R-2'])])
            problems = plan.check(test_plan.plan_dir(**{'docs/plan/wave-1.json': wave}))
            self.assertTrue(any('stay inside' in p and bad in p for p in problems), (bad, problems))


class CodeownersTakesAnEmailAsItIs(unittest.TestCase):
    def test_w17_20_an_email_owner_is_written_without_an_at_sign_in_front(self):
        from fake import CFG

        mail = 'me' + '@' + 'host.test'  # built here: no address is written in a tracked file
        cfg = dict(CFG, owners=[mail, 'alice', '@bob'])
        text = setup.codeowners(cfg)
        rule = [x for x in text.splitlines() if x.startswith('/.github/')][0]
        self.assertEqual(rule, '/.github/ %s @alice @bob' % mail)
        self.assertEqual(setup.codeowners_problems(text, cfg), [])


class GitHubsComparisonIsRead(unittest.TestCase):
    def changed(self, answer):
        from sfk.github import GitHub

        gh = GitHub('acme/widgets', 'TOKEN_VAR')
        with mock.patch.object(GitHub, 'api', return_value=answer):
            return gh.changed_files('main', 'factory/setup')

    def test_w17_4_a_rename_lists_both_paths_and_a_cut_list_is_not_trusted(self):
        rows = [{'filename': 'b.py', 'previous_filename': 'a.py', 'status': 'renamed'}, {'filename': 'c.py'}]
        self.assertEqual(self.changed({'files': rows}), ['b.py', 'a.py', 'c.py'])
        self.assertIsNone(self.changed({'files': [{'filename': 'f%d' % i} for i in range(300)]}))
        self.assertIsNone(self.changed(None))


if __name__ == '__main__':
    unittest.main()
