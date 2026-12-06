"""The guidance the skills and pages give about the spec, the plain-build check and the card: each sentence is held
by the code it speaks of."""

import copy
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import common, tasks

ROOT = Path(__file__).resolve().parent.parent


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class TheSpecSkills(unittest.TestCase):
    def test_data_change_is_told_to_the_spec_writer_and_the_checker_and_is_a_key_the_manifest_holds(self):
        self.assertIn('data_change', tasks.FIELDS)
        for rel in ('skills/flow/spec.md', 'skills/flow/spec-check.md'):
            self.assertIn('"data_change": true', flat(rel), rel)
        self.assertIn('the release then does not roll back by itself', flat('skills/flow/spec.md'))

    def test_a_remediation_lists_its_places_and_an_unknown_one_is_an_open_item(self):
        text = flat('skills/flow/spec.md')
        self.assertIn('every entry point and every place the output goes', text)
        self.assertIn('written as an open item, never as covered', text)

    def test_a_reuse_claim_asks_for_a_second_use_and_a_boundary_case(self):
        self.assertIn('a second use and a boundary case', flat('skills/flow/plan-tasks.md'))
        self.assertIn('a second use of the pattern on main', flat('skills/flow/spec.md'))


class TheLedgerNamesTheCommitTheExpectedFailuresWereWrittenAgainst(unittest.TestCase):
    def test_it_names_the_0_9_1_release_commit_and_the_0_9_0_landing_before_it(self):
        import subprocess

        text = flat('docs/program/BUILD-LEDGER.md')
        self.assertIn('written against `df414f9f2`, the release commit of 0.9.1', text)
        self.assertIn('`8cda22d` (Landing 5, above)', text)
        shown = subprocess.run(  # both commits, when the history is there, are what the ledger says they are
            ['git', 'log', '-1', '--format=%s', 'df414f9f2'], cwd=str(ROOT), capture_output=True, text=True
        )
        if shown.returncode == 0:
            self.assertIn('Release 0.9.1', shown.stdout)


class TheResearchAmendmentAskForASecondCase(unittest.TestCase):
    def test_the_amendment_says_it_is_built_with_the_research_step_and_for_now_is_the_record_and_a_test(self):
        text = flat('docs/program/AMENDMENT-W23-A1.md')
        self.assertIn(
            'Testing reuse on a second case is added to the research design. It is built when that research step is '
            'built; for 0.9.2 it is this amendment plus one test case.',
            text,
        )
        self.assertIn('Its status is proposed', text)
        self.assertIn("It answers the outside audit's item A1", text)

    def test_each_of_the_six_parts_of_the_audits_item_is_in_the_record(self):
        text = flat('docs/program/AMENDMENT-W23-A1.md')
        for part in (
            # (a) one new field on R6, the assumption that decides how the task is cut
            'The spike card gains one field naming the assumption that determines how the task is decomposed',
            # (b) a second case chosen before the result is seen, with the changes it required recorded
            'the card names a second case in advance, and records the code or mapping changes that case required',
            'must be shown on a second, independent case before it counts',
            'The second case is one that was not used to choose the piece',
            # (c) the independent reader tries a contrary case
            'The independent reader tries a contrary case',
            # (d) the result feeds R7's existing decision record; no second case, no reuse counted
            "is fed into R7's existing decision record",
            'names no second case does not count the reuse',
            # (e) the acceptance: two fixtures, and a routine task may skip it
            'one favours the shared method and another favours the conventional method, '
            'once setup and marginal work are counted',
            'A routine task may skip the experiment',
            # (f) no new dispatcher
            'creates no new dispatcher',
        ):
            self.assertIn(part, text)

    def test_the_sentences_that_are_not_the_audits_are_tagged_and_the_earlier_amendment_is_said_to_stand(self):
        text = flat('docs/program/AMENDMENT-W23-A1.md')
        self.assertEqual(text.count('(added here'), 2)
        self.assertIn("(added here: these two sentences are not the audit's)", text)
        self.assertIn("(added here: this sentence is not the audit's)", text)
        self.assertIn(
            'For the first and third parts, [the earlier amendment](AMENDMENT-W23-R6-R7.md) already stands; '
            'this record adds the second part, the rule in the fourth for a record that names no second case, '
            'the fifth and the sixth.',
            text,
        )

    def test_the_audits_item_is_quoted_whole_and_the_design_pages_are_not_edited_here(self):
        text = flat('docs/program/AMENDMENT-W23-A1.md')
        self.assertIn('"A1. Test whether a design is reusable on another case.', text)
        self.assertIn('Deliver with W23 research, without creating a new dispatcher."', text)
        for skill in ('plan-tasks', 'spec'):
            self.assertIn('second use', flat('skills/flow/%s.md' % skill), skill)
        design = flat('docs/program/DESIGN-W23-libraries-research-reading.md')
        self.assertNotIn('second, independent case', design)


class ThePlanTasksSkill(unittest.TestCase):
    def test_a_task_that_changes_a_shared_api_event_or_schema_lists_the_task_that_uses_it_in_depends(self):
        text = flat('skills/flow/plan-tasks.md')
        self.assertIn(
            'A task that changes an API, an event or a stored schema that another task in the wave uses lists '
            'that other task in `depends`, so the one that uses it waits for it.',
            text,
        )
        self.assertIn('depends', tasks.FIELDS)  # the key the sentence names is one the task manifest holds


class ThePlainBuildCheck(unittest.TestCase):
    def side(self, cfg):
        return common.side_of(cfg, 'build_checker')

    def test_neither_the_setting_nor_the_profile_moves_the_check_of_a_plain_build(self):
        plain = copy.deepcopy(common.DEFAULTS)
        two = copy.deepcopy(common.DEFAULTS)
        two['require_two_families'] = True
        crossed = copy.deepcopy(common.DEFAULTS)
        crossed.update(common.PROFILES['cross-family'])
        for cfg in (plain, two, crossed):
            self.assertEqual(self.side(cfg), 'secondary')
        self.assertNotIn('jobs', common.PROFILES['cross-family'])

    def test_the_checker_job_moves_it_and_the_page_says_so(self):
        cfg = copy.deepcopy(common.DEFAULTS)
        cfg['jobs'] = dict(cfg['jobs'], checker={'side': 'primary', 'model': ''})
        self.assertEqual(self.side(cfg), 'primary')
        self.assertEqual(common.side_of(cfg, 'spec_checker'), 'primary')  # the checks of specs move with it
        row = flat('docs/KNOWN-ISSUES.md')
        self.assertIn('do not make the other family check a plain build', row)
        self.assertIn('set `plain_builds_checked_by_other_family` to true', row)  # the plain setting of K-1
        self.assertIn('Setting `jobs.checker.side` to `primary` does it too', row)  # and what the job setting does


class TheCardHeadings(unittest.TestCase):
    def test_only_a_goal_or_acceptance_heading_counts(self):
        from sfk import flow

        got = flow.sections('## Goal\nx\n### Acceptance\ny\n## acceptance\nz\n')
        self.assertEqual(got, {'goal': 'x\n### Acceptance\ny', 'acceptance': 'z'})
        self.assertIn('capitals do not matter', flat('docs/RUNNER.md'))


if __name__ == '__main__':
    unittest.main()
