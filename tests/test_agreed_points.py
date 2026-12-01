"""G13: three agreed points that lived only in a skill or nowhere: the security look in a risky review, the sections a
risky spec must fill, and the guard that is not built."""

import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from prompting import build
from test_setup import commit

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG
from helpers import repo_with_origin, sh
from sfk import agents, gates, tasks

ROOT = Path(__file__).resolve().parent.parent
ISSUE = {'number': 3, 'title': 't', 'body': 'b'}
FACTS = {'pr': {'number': 9, 'head': 'abc'}}


class SecurityLookInTheRiskyReview(unittest.TestCase):
    """The primary side's reviewer is the one who reads a risky build: its prompt must carry the security look."""

    def prompt(self, role, skills):
        return agents.prompt(role, CFG, ISSUE, FACTS, skills=skills)

    def test_the_risky_reviewers_prompt_carries_the_security_look(self):
        tmp, root = repo_with_origin()
        for role in ('reviewer', 'reviewer2'):
            text = self.prompt(role, agents.skills(root, CFG, role))
            self.assertIn('Add a security look: sign-in, secrets, money, data, migrations, deploy files', text, role)
            self.assertIn('The security look is recorded as done', text, role)

    def test_without_the_review_skill_the_prompt_lacks_it(self):
        tmp, root = repo_with_origin()
        trimmed = dict(agents.ROLE_SKILLS, reviewer=('evidence',))
        with mock.patch.object(agents, 'ROLE_SKILLS', trimmed):
            text = self.prompt('reviewer', agents.skills(root, CFG, 'reviewer'))
        self.assertNotIn('Add a security look: sign-in', text)

    def test_the_finishing_rules_name_the_security_look_for_a_risky_build(self):
        self.assertIn('security look', build.FINISH['reviewer'])


def spec_pr(contract, risk):
    """A spec pull request for task 1: manifest, contract and one failing acceptance test, on its own branch."""
    tmp, root = repo_with_origin()
    sh('git', '-C', str(root), 'checkout', '-q', '-b', 'task/1.s')
    m = {
        'id': '1',
        'kind': 'behaviour',
        'paths': ['src/**'],
        'accept': 'python3 -m unittest tests/acceptance/1/test_a.py',
        'risk': risk,
    }
    files = {
        'docs/tasks/1/task.json': json.dumps(m),
        'docs/tasks/1/contract.md': contract,
        'tests/acceptance/1/test_a.py': 'import unittest\n\n\nclass T(unittest.TestCase):\n'
        '    def test_x(self):\n        self.assertTrue(False)\n',
    }
    return root, commit(root, files, 'spec')


FILLED = (
    '# Task 1\n\nThe export is written.\n\n## Who can use it\nOnly a signed-in owner.\n\n'
    '## What could go wrong\nA stranger reads a report.\n\n## How it is undone\nRevert the pull request.\n'
)
EMPTY = FILLED.replace('Only a signed-in owner.\n', '\n')


class RiskySpecSections(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def test_a_risky_spec_with_an_empty_required_section_is_refused_by_the_grade(self):
        root, head = spec_pr(EMPTY, ['risk/security'])
        ok, why = gates.test_head(root, CFG, head, '1.s')
        self.assertFalse(ok)
        self.assertIn('task-lint', why)

    def test_the_refusal_names_the_section(self):
        root, _ = spec_pr(EMPTY, ['risk/security'])
        problems = tasks.lint_dir(root / 'docs' / 'tasks' / '1')
        self.assertTrue(any('Who can use it' in p for p in problems), problems)

    def test_a_risky_spec_with_every_section_filled_passes(self):
        root, head = spec_pr(FILLED, ['risk/security'])
        self.assertEqual(gates.test_head(root, CFG, head, '1.s'), (True, 'passed on main %s' % self.main(root)))

    def test_a_missing_section_is_refused_like_an_empty_one(self):
        root, _ = spec_pr('# Task 1\n\nThe export is written.\n', ['risk/security'])
        problems = tasks.lint_dir(root / 'docs' / 'tasks' / '1')
        self.assertEqual(len([p for p in problems if 'section' in p]), 3, problems)

    def test_a_plain_spec_needs_none_of_them(self):
        root, head = spec_pr('# Task 1\n\nThe export is written.\n', [])
        ok, why = gates.test_head(root, CFG, head, '1.s')
        self.assertTrue(ok, why)

    def test_the_spec_skill_lists_the_same_sections(self):
        skill = (ROOT / 'skills' / 'flow' / 'spec.md').read_text()
        for name in tasks.RISKY_SECTIONS:
            self.assertIn(name, skill)

    def main(self, root):
        return sh('git', '-C', str(root), 'rev-parse', 'origin/main')[:12]


class RiskIsNotTheChangesOwnWord(unittest.TestCase):
    """The sections a risky spec must fill are judged from what main says, never from the manifest the spec itself
    writes: `risk: []` on a card that is risky anyway does not skip them."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def spec(self, paths, contract='# Task 1\n\nThe export is written.\n'):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'checkout', '-q', '-b', 'task/1.s')
        m = {
            'id': '1',
            'kind': 'behaviour',
            'paths': paths,
            'accept': 'python3 -m unittest tests/acceptance/1/test_a.py',
            'risk': [],
        }
        files = {
            'docs/tasks/1/task.json': json.dumps(m),
            'docs/tasks/1/contract.md': contract,
            'tests/acceptance/1/test_a.py': 'import unittest\n\n\nclass T(unittest.TestCase):\n'
            '    def test_x(self):\n        self.assertTrue(False)\n',
        }
        return root, commit(root, files, 'spec')

    def test_a_risk_labelled_card_with_an_empty_manifest_risk_is_refused_by_the_grade(self):
        root, head = self.spec(['src/**'])
        self.assertTrue(gates.test_head(root, CFG, head, '1.s')[0])  # a plain card: no sections needed
        ok, why = gates.test_head(root, CFG, head, '1.s', risky=True)  # the card carries a risk label
        self.assertFalse(ok)
        self.assertIn('task-lint', why)

    def test_a_task_whose_paths_hit_the_risk_paths_on_main_is_refused_without_any_label(self):
        root, head = self.spec(['src/auth/**'])  # **/auth/** is a risk path in the settings
        ok, why = gates.test_head(root, CFG, head, '1.s')
        self.assertFalse(ok)
        self.assertIn('task-lint', why)

    def test_the_runner_gate_passes_the_cards_risk_to_the_grade(self):
        from sfk import flow

        root, head = self.spec(['src/**'])
        gh = fake.FakeGitHub()
        f = {'pr': {'head': head}, 'active': {'head': head}, 'number': 1, 'task': '1', 'risky': True}
        gates.run_gates(gh, CFG, root, f)
        mine = [s for s in gh.statuses(head) if s['context'] == 'factory/test']
        self.assertEqual(mine[0]['state'], 'failure')
        self.assertIsNotNone(flow)

    def test_the_merge_job_reads_the_cards_labels_too(self):
        from repo_helpers import Project, manifest

        p = Project()
        spec = dict(manifest('5', ['src/**'], 'sh tests/acceptance/5/test_a.sh'))
        p.gh.add_issue(5, '## Goal\nx\n\n## Acceptance\n- y\n', labels=('factory', 'risk/security'))
        p.pr(
            '5.s',
            dict(
                spec, **{'tests/acceptance/5/test_a.sh': 'test -f src/t5\n', 'docs/tasks/5/contract.md': '# 5\n\nx\n'}
            ),
        )
        lines, _ = p.run()
        self.assertIn('task-lint', lines[0])


class TheGuardIsNotBuilt(unittest.TestCase):
    def test_the_prd_records_it_as_not_built_with_the_reason(self):
        text = (ROOT / 'docs' / 'program' / 'PRD.md').read_text()
        decisions = text.split('## Decisions')[1]
        self.assertRegex(decisions, r'fact-forcing guard is not built')
        self.assertRegex(decisions, r'trial it came from showed no effect')
        self.assertIsNone(re.search(r'guard runs in observe mode', text))


if __name__ == '__main__':
    unittest.main()
