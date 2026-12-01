"""AD7, AD8, AD22, AD24, AD25, each through the entry a person uses (page, doctor, set-up)."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_page
import test_wizard
from adoption import adopt
from onboarding import install, publish

from fake import FakeGitHub
from sfk import page
from sfk.common import FactoryError

CLEAN = {'failing': [], 'ok': True}


class TheAsIsFacts(unittest.TestCase):
    """AD7 and AD22: what adoption found reaches the page, in words, from the as-is file on main."""

    setUp = test_page.Page.setUp

    def page_with(self, **facts):
        test_page.commit(self.root, adopt.AS_IS, json.dumps(facts), 1_700_000_100)
        return self.body_()

    def body_(self):
        page.post(self.root, self.cfg, self.gh, out=lambda *_: None, readings=CLEAN)
        return self.gh.issues_[test_page.PAGE]['body']

    def test_the_ten_that_matter_are_a_short_list_by_a_stated_rule_not_the_file(self):
        checks = [{'check': 'task %d' % i, 'command': 'true', 'class': 'scripted'} for i in range(12)]
        body = self.page_with(gate={}, landed=['1'], checks=checks)
        self.assertIn('## What adoption found: the ten that matter', body)
        self.assertIn('Chosen by one rule', body)
        self.assertIn('- task 0 only looks for a file', body)
        self.assertIn('- task 9 only looks for a file', body)
        self.assertNotIn('task 10 only', body)  # ten, not the whole file
        self.assertIn('and 2 more in the project', body)

    def test_each_kind_of_finding_the_real_writer_makes_reads_right_on_the_page(self):
        for rel, text, when in (
            ('docs/plan.md', '| T4 | open |\nsee `src/gone.py`\n', 1_700_000_050),
            ('docs/status.md', '| T4 | done |\n', 1_700_000_060),
        ):
            test_page.commit(self.root, rel, text, when)
        mock.patch.object(adopt, 'must_keep', lambda *a: {'tests': [], 'note': ''}).start()
        self.addCleanup(mock.patch.stopall)
        adopt.write(self.root, dict(self.cfg, test_cmd='true'), self.gh)  # what adopt really writes
        test_page.commit(self.root, adopt.AS_IS, (self.root / adopt.AS_IS).read_text(), 1_700_000_100)
        body = self.body_()
        self.assertIn('documents docs/plan.md vs docs/status.md disagree: T4: open vs done', body)
        self.assertIn('docs/plan.md names src/gone.py, which is not there', body)
        self.assertNotIn('names T4', body)

    def test_a_project_whose_checks_prove_something_has_no_such_item(self):
        checks = [{'check': 'gate', 'command': 'pytest', 'class': 'runs something'}]  # 'real' is an older label: marked
        self.assertNotIn('the ten that matter', self.page_with(gate={}, landed=['1'], checks=checks))

    def raw_page(self, text):
        test_page.commit(self.root, adopt.AS_IS, text, 1_700_000_100)
        return self.body_()

    def test_an_odd_shape_of_the_as_is_file_never_fails_the_page_and_is_said(self):
        good = {'check': 'gate', 'command': 'pytest', 'class': 'runs something'}
        for shape, said in (
            ({'checks': [dict(good, **{'class': ['real']})], 'landed': ['1']}, 'gate is an older record'),
            ({'checks': [dict(good, **{'class': {'a': 1}})], 'landed': ['1']}, 'gate is an older record'),
            ({'checks': {'gate': good}, 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'checks': ['gate', good], 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'checks': 7, 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'checks': [{'command': 'x', 'class': 'real'}], 'landed': ['1']}, 'a check with no name is an older'),
            ({'checks': [good], 'disagreements': ['x', 3], 'landed': ['1']}, '2 records in the as-is file'),
            ({'checks': [good], 'disagreements': [{'kind': 'conflict'}], 'landed': ['1']}, '1 record in the as-is'),
            (['a', 'list'], 'the as-is file could not be read'),
            ({'gate': 'unstable', 'checks': [good], 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'gate': ['unstable'], 'checks': [good], 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'gate': 5, 'checks': [good], 'landed': ['1']}, '1 record in the as-is file could not be read'),
            ({'gate': {'runs': 'x'}, 'checks': [good], 'landed': ['1']}, '1 record in the as-is file'),
            ({'gate': {'runs': [1, 2]}, 'checks': [good], 'landed': ['1']}, '1 record in the as-is file'),
            ({'gate': {'runs': [{'tail': 'x'}]}, 'checks': [good], 'landed': ['1']}, '1 record in the as-is file'),
        ):
            with self.subTest(shape=shape):
                self.assertIn(said, self.raw_page(json.dumps(shape)))
        self.assertIn('the as-is file could not be read', self.raw_page('{not json'))
        self.assertNotIn(
            'None is an older', self.raw_page(json.dumps({'checks': [{'class': 'real'}], 'landed': ['1']}))
        )

    def test_requirements_of_another_shape_in_the_as_is_file_never_fail_the_page(self):
        from sfk import plan

        prd = '%s\n- R-1: users can export a report\n%s\n' % (plan.REQ_BEGIN, plan.REQ_END)
        test_page.commit(self.root, plan.PRD, prd, 1_700_000_050)
        self.cfg['id_pattern'] = 'R-[0-9]+'
        for text in ('["a list"]', json.dumps({'requirements': 7}), json.dumps({'requirements': {'R-1': 1}})):
            with self.subTest(text=text):
                self.assertIn('Kilburn status page', self.raw_page(text))

    def test_an_unstable_gate_and_nothing_landed_are_on_the_page(self):
        body = self.page_with(gate={'unstable': True}, landed=[])
        self.assertIn('passed once and failed once', body)
        self.assertIn('Nothing has landed through the factory yet', body)

    def test_a_steady_gate_with_landed_work_says_neither(self):
        body = self.page_with(gate={'unstable': False}, landed=['1'])
        self.assertNotIn('passed once and failed once', body)
        self.assertNotIn('Nothing has landed through the factory yet', body)


class TheOtherToolsFolder(unittest.TestCase):
    """AD8: doctor finds an older kit's skill in a project folder the second tool may read."""

    def test_an_older_skill_in_the_second_tools_project_folder_is_a_problem(self):
        root, home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)  # install acts in a project's own folder
        with mock.patch.dict(os.environ, {'HOME': str(home)}):
            os.environ.pop('CODEX_HOME', None)
            install.install(root, {}, 'claude-code', out=lambda *_: None)
            src = next((root / '.claude' / 'skills').glob('*/SKILL.md'))
            skill = src.parent.name
            old = root / '.codex' / 'skills' / skill / 'SKILL.md'
            old.parent.mkdir(parents=True)
            old.write_text(src.read_text().replace('factory-kit %s' % install.__version__, 'factory-kit 0.0.1'))
            said = []
            bad = install.doctor(root, {}, out=said.append)
        mine = [x for x in said if x.startswith('PROBLEM') and 'codex' in x and skill in x]
        self.assertTrue(mine, said)
        self.assertGreaterEqual(bad, 1)


class AfterACorrectSetUp(unittest.TestCase):
    """AD24 and AD25: doctor at the end of set-up names no step it just printed as a problem, and the page exists from
    the moment its issue is made."""

    setUp = test_wizard.NineQuestions.setUp

    def run_set_up(self, builder, **answers):
        lines, runner = [], FakeGitHub()
        test_wizard.wizard.run(
            self.root,
            out=lines.append,
            answers=dict(test_wizard.NINE, project='new', checks_on='computer', publish='y', **answers),
            env={},
            prove=lambda *a: [],
            gh=(runner, builder),
        )
        return lines, runner

    def test_secrets_the_owner_stores_later_are_not_a_problem_at_the_end_of_set_up(self):
        builder = FakeGitHub()
        builder.create_branch('main', 'x')
        lines, _ = self.run_set_up(builder, doctor='y')
        self.assertTrue([x for x in lines if x.startswith('to do   Outside services are named')], lines)
        self.assertFalse([x for x in lines if x.startswith('PROBLEM Outside services')], lines)

    def test_a_set_up_that_stops_leaves_a_page_with_the_steps_left_not_a_blank_one(self):
        builder = FakeGitHub()
        with mock.patch.object(publish, 'open_settings_pr', side_effect=FactoryError('cannot open it')):
            _, runner = self.run_set_up(builder)
        body = runner.issues_[runner.page_number]['body']
        self.assertIn('## Steps left, in order', body)
        self.assertIn('Set-up has not finished', body)


if __name__ == '__main__':
    unittest.main()
