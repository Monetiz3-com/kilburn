"""The line a review must start with is built in one place (`sfk.common.review_first_line`) and every user of it takes
the same: the prompt of each reviewing role dictates it, the guard holds the role's review to it, the relay writes it,
the merge job reads it. Each role's prompt-dictated command is fed VERBATIM through the guard (no stand-in adding or
removing anything), and the lines the prompts dictate for a pair of families land a card that needs two."""

import copy
import re
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_hook import Ctx, bash

from fake import CFG
from repo_helpers import RULES, Project, manifest
from sfk import agents, flow, hook
from sfk.common import DEFAULTS, review_first_line

ISSUE = {'number': 7, 'title': 'T', 'body': '## Goal\nx\n\n## Acceptance\n- y\n'}
HEAD = 'a' * 40
FLOW = {'pr': {'number': 12, 'head': HEAD}}
COMMAND = re.compile(r'(gh api repos/\S+/pulls/\d+/reviews -f commit_id=[0-9a-f]{40} -f event=APPROVE -f body="[^"]*")')


def dictated(role, family):
    """The command the role's prompt tells it to run, as written in the prompt, and the first line it dictates."""
    text = agents.prompt(role, copy.deepcopy(CFG), ISSUE, FLOW, family=family)
    found = COMMAND.search(text)
    assert found, 'the prompt of %s dictates no review command' % role
    command = found.group(1)
    return command, re.search(r'body="(.*?)\\n', command).group(1)


class OneLineForEveryRole(unittest.TestCase):
    def test_what_each_roles_prompt_dictates_passes_the_guard_unchanged(self):
        for role in agents.REVIEW_ROLES:
            for family in ('claude', 'gpt', ''):
                command, first = dictated(role, family)
                self.assertEqual(first, review_first_line(role, family), (role, family))
                ctx = Ctx(FACTORY_ROLE=role, FACTORY_FAMILY=family).ctx
                got = hook.check(bash(command), ctx)
                self.assertEqual(got['decision'], 'allow', (role, family, command, got))

    def test_a_line_that_is_not_the_dictated_one_is_still_refused(self):
        for role in ('plan_checker', 'reviewer'):
            command, first = dictated(role, 'claude')
            ctx = Ctx(FACTORY_ROLE=role, FACTORY_FAMILY='claude').ctx
            for wrong in (first.replace(' family=claude', ''), first + ' family=gpt', first.replace(role, 'reviewer2')):
                got = hook.check(bash(command.replace(first, wrong)), ctx)
                self.assertEqual(got.get('rule'), 'review-marker', wrong)

    def test_the_family_in_the_prompt_is_the_one_the_run_is_launched_on(self):
        command, first = dictated('plan_checker', 'gpt')
        self.assertEqual(first, 'Factory check: plan_checker family=gpt')
        self.assertEqual(hook.context({'FACTORY_FAMILY': 'gpt', 'FACTORY_ROLE': 'plan_checker'})['family'], 'gpt')
        tmp = Path(tempfile.mkdtemp())
        env = agents.safety_env(CFG, 'plan_checker', tmp, tmp, tmp)
        self.assertEqual(env['FACTORY_FAMILY'], flow.family(CFG, 'plan_checker'))  # what the runner passes the prompt

    def test_a_prompt_built_with_no_family_takes_the_roles_own(self):
        for role in agents.REVIEW_ROLES:
            text = agents.prompt(role, copy.deepcopy(CFG), ISSUE, FLOW)
            self.assertEqual(
                re.search(r'-f event=APPROVE -f body="(.*?)\\n<why>"', text).group(1),
                review_first_line(role, flow.family(CFG, role)),
                role,
            )

    def test_a_settings_object_with_no_models_has_no_family_and_a_prompt_is_still_built(self):
        self.assertEqual(flow.family({}, 'reviewer'), '')
        self.assertEqual(review_first_line('reviewer', flow.family({}, 'reviewer')), 'Factory review: reviewer')

    def test_no_flow_skill_dictates_a_first_line_of_its_own(self):
        for path in sorted((Path(_paths.__file__).resolve().parent.parent / 'skills' / 'flow').glob('*.md')):
            self.assertIsNone(re.search(r'Factory (?:check|review): <', path.read_text()), path.name)

    def test_the_relay_writes_the_same_line(self):
        for role in ('build_checker', 'reviewer2'):
            self.assertEqual(review_first_line(role, 'gpt'), '%s family=gpt' % flow_line(role))

    def test_a_word_that_is_no_family_is_left_off_by_everyone(self):
        self.assertEqual(review_first_line('reviewer', 'a b'), 'Factory review: reviewer')
        self.assertEqual(review_first_line('reviewer', None), 'Factory review: reviewer')
        self.assertEqual(review_first_line('reviewer', 'GPT'), 'Factory review: reviewer family=gpt')


def flow_line(role):
    return '%s: %s' % ('Factory check' if role in agents.CHECK_ROLES else 'Factory review', role)


class TheMergeJobReadsTheDictatedLines(unittest.TestCase):
    def test_the_lines_the_prompts_dictate_for_two_families_land_a_card_that_needs_two(self):
        feature = manifest('T1', ['src/**'], 'test -f src/feature.txt')
        p = Project(
            {'risk_policy': DEFAULTS['risk_policy'], 'accounts': dict(RULES['accounts'], reviewer2='')}, files=feature
        )
        p.main_commit('manifest', manifest('T1', ['src/**'], 'test -f src/feature.txt', risk=['security']))
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for role, family in (('build_checker', 'claude'), ('reviewer', 'gpt')):
            _, first = dictated(role, family)
            self.assertEqual(flow.review_kind(first)[1], role)
            self.assertEqual(flow.review_family(first), family)
            p.gh.review(pr, 'bot-review', 'APPROVED', first + '\nlooks right')  # the fake's line copies the family
        self.assertIn('merged: Task: T1', p.run()[0][0])


if __name__ == '__main__':
    unittest.main()
