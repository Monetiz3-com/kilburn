"""`protect --apply` on a private repository of a free GitHub organisation: GitHub answers 403 with an upgrade message
for branch protection. The kit says so in plain words with the two ways out and what it does until then, changes
nothing, and does not fall over."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_protect import RepoGitHub, cfg

from sfk import github
from sfk.common import FactoryError

# the words GitHub gives (the text `gh api` prints), as one 403 for protection, whichever call it came on
UPGRADE = 'gh: Upgrade to GitHub Pro or make this repository public to enable this feature. (HTTP 403)'


def free_plan():
    return github.refused(UPGRADE)


class TheAnswer(unittest.TestCase):
    def test_the_upgrade_answer_is_said_in_plain_words_with_both_ways_out_and_what_the_kit_does(self):
        said = str(free_plan())
        self.assertIn('does not offer branch protection', said)
        self.assertIn('Make the repository public', said)
        self.assertIn('paid GitHub plan', said)
        self.assertIn('merges nothing by itself', said)
        self.assertIn('nothing on GitHub stops anyone merging or pushing to main', said)
        self.assertNotIn('Upgrade to GitHub Pro', said)  # the tool's own text is kept off the message
        self.assertNotIn('Traceback', said)

    def test_other_refusals_are_still_what_they_were(self):
        self.assertIn('not allowed to do this', str(github.refused('HTTP 403: Resource not accessible by integration')))
        self.assertTrue(github.refused('HTTP 404: Not Found').missing)
        self.assertFalse(free_plan().missing)


class Refusing(RepoGitHub):
    """The in-memory GitHub, answering the upgrade message to one call."""

    def __init__(self, call):
        super().__init__('the-owner')
        self.call = call

    def refuse(self, call):
        if call == self.call:
            raise free_plan()

    def protection(self, branch):
        self.refuse('protection')
        return super().protection(branch)

    def branch_rules(self, branch):
        self.refuse('branch_rules')
        return super().branch_rules(branch)

    def protect(self, branch, body):
        self.refuse('protect')
        return super().protect(branch, body)


class ProtectApply(unittest.TestCase):
    def run_protect(self, call):
        gh = Refusing(call)
        lines = []
        with self.assertRaises(FactoryError) as caught:
            setup.protect(cfg(), apply=True, out=lines.append, gh=gh)
        return gh, lines, str(caught.exception)

    def test_each_call_the_upgrade_answer_can_come_on_ends_with_the_sentence_and_changes_nothing(self):
        for call in ('protection', 'branch_rules', 'protect'):
            with self.subTest(call=call):
                gh, lines, said = self.run_protect(call)
                self.assertIn('Make the repository public', said)
                self.assertIn('merges nothing by itself', said)
                self.assertIsNone(gh.prot)  # no protection was set
                self.assertEqual(gh.main_writes, [])  # and nothing was written to main
                self.assertFalse([x for x in lines if x.startswith('protected')], lines)

    def test_a_read_that_is_refused_stops_before_anything_is_opened(self):
        for call in ('protection', 'branch_rules'):
            with self.subTest(call=call):
                gh, _, _ = self.run_protect(call)
                self.assertEqual((gh.prs, gh.commits, gh.branches), ([], [], {}))  # not even the owners' pull request

    def test_any_other_refusal_of_github_is_not_taken_for_the_plan(self):
        gh = Refusing('nothing')

        def refuse(*a, **k):
            raise github.refused('HTTP 403: Resource not accessible by personal access token')

        gh.protect = refuse
        with self.assertRaises(FactoryError) as why:
            setup.protect(cfg(), apply=True, out=lambda *_: None, gh=gh)
        self.assertNotIn('does not offer branch protection', str(why.exception))
        self.assertNotIn('Make the repository public', str(why.exception))

    def test_the_same_run_without_the_refusal_protects_the_branch(self):
        gh = Refusing('nothing')
        lines = []
        setup.protect(cfg(), apply=True, out=lines.append, gh=gh)
        self.assertIsNotNone(gh.prot)
        self.assertTrue(any(x.startswith('protected main') for x in lines), lines)


class TheDoctor(unittest.TestCase):
    def run_doctor(self, error):
        from unittest import mock

        gh, lines = Refusing('nothing'), []
        gh.protection = lambda branch: (_ for _ in ()).throw(error)
        with mock.patch.object(setup, 'GitHub', lambda *a, **k: gh):
            bad = setup.merge_checks(cfg(), lines.append, gh=gh)
        return bad, ' '.join(lines)

    def test_it_says_the_plan_does_not_offer_protection_and_the_way_out_not_a_rights_problem(self):
        bad, said = self.run_doctor(free_plan())
        self.assertIn('protection', bad)
        self.assertIn('is not available', said)
        self.assertIn('Make the repository public', said)
        self.assertIn('paid GitHub plan', said)
        self.assertIn('merges nothing by itself', said)
        self.assertNotIn('admin rights', said)  # the other answer's advice does not belong to this one

    def test_any_other_refusal_keeps_the_rights_advice(self):
        bad, said = self.run_doctor(github.refused('HTTP 403: Resource not accessible by personal access token'))
        self.assertIn('protection', bad)
        self.assertIn('admin rights', said)
        self.assertNotIn('Make the repository public', said)


class WhatTheSentenceSaysTheMergeJobDoes(unittest.TestCase):
    """'Until then the factory merges nothing by itself': held against the merge job, in both merge modes."""

    def setUp(self):
        from test_mergejob import FEATURE

        from repo_helpers import Project

        self.p = Project({}, files=FEATURE)
        self.p.pr('T1', {'src/feature.txt': 'done\n'})

    def test_with_the_job_landing_changes_and_main_unprotected_nothing_is_merged_and_it_says_why(self):
        self.p.gh.protected = False
        lines, _ = self.p.run()
        self.assertIn('main protection is incomplete', lines[0])
        self.assertIn('so the job does not merge', lines[0])
        self.assertEqual(self.p.gh.merges, [])

    def test_where_the_plan_offers_no_protection_the_job_says_what_fits_it_and_not_set_ups_words(self):
        self.p.gh.protection = lambda branch: (_ for _ in ()).throw(free_plan())
        lines, _ = self.p.run()
        self.assertIn('so the job does not merge', lines[0])
        self.assertIn("this repository's GitHub plan offers no branch protection", lines[0])
        self.assertIn('a person merges the change on GitHub, or the plan is changed', lines[0])
        self.assertNotIn('run the command again', lines[0])  # that is set-up's way out, not the job's
        self.assertEqual(self.p.gh.merges, [])

    def test_any_other_refusal_of_the_protection_read_is_not_said_as_the_plan(self):
        self.p.gh.protection = lambda branch: (_ for _ in ()).throw(
            github.refused('HTTP 403: Resource not accessible by personal access token')
        )
        try:
            lines, _ = self.p.run()
        except FactoryError as e:
            lines = [str(e)]
        self.assertNotIn('offers no branch protection', lines[0])
        self.assertEqual(self.p.gh.merges, [])

    def test_with_a_person_merging_the_factory_merges_nothing_either(self):
        from test_mergejob import FEATURE

        from repo_helpers import Project

        p = Project({'merge_mode': 'person'}, files=FEATURE)
        p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.protected = False
        lines, _ = p.run()
        self.assertIn('waiting for a person to merge', lines[0])
        self.assertEqual(p.gh.merges, [])

    def test_with_main_protected_the_job_does_merge(
        self,
    ):  # the control: it is the protection that makes the difference
        lines, _ = self.p.run()
        self.assertIn('merged', lines[0])
        self.assertTrue(self.p.gh.merges)


if __name__ == '__main__':
    unittest.main()
