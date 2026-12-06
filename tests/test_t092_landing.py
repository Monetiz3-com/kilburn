"""0.9.2, track T: a landing whose outcome is not known. A merge whose reply is lost, with the read that would say
whether it landed lost as well, is neither "refused" nor "merged": the line says the outcome is unknown, and the tree
check that every landing gets (what reached main against what was graded) is owed and made once, by the next pass."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob
from sfk.common import FactoryError


class TheLandingOutcomeIsUnknown(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FEATURE)
        self.pr = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.checked = []
        real = mergejob.tree_problem
        patch = mock.patch.object(mergejob, 'tree_problem', lambda *a: self.checked.append(a[2]) or real(*a))
        patch.start()
        self.addCleanup(patch.stop)

    def lose_the_read_after_the_merge(self, times=1):
        """The merge is made on GitHub with its reply lost, and the next `times` reads of the pull request fail."""
        gh, real, left = self.p.gh, self.p.gh.pr, [times]

        def pr(n):
            if gh.merges and left[0]:
                left[0] -= 1
                raise FactoryError('HTTP 502 Bad Gateway')
            return real(n)

        gh.fail('merge_pr', 'HTTP 502 Bad Gateway', after=True)
        patch = mock.patch.object(gh, 'pr', pr)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_merge_with_a_lost_reply_and_a_lost_read_is_unknown_not_refused(self):
        self.lose_the_read_after_the_merge()
        line = self.p.run()[0][0]
        self.assertIn('landing outcome unknown', line)
        self.assertNotIn('refused', line)
        self.assertEqual(len(self.p.gh.merges), 1)  # it did land

    def test_the_next_pass_makes_the_tree_check_once_and_a_third_makes_none(self):
        self.lose_the_read_after_the_merge()
        self.p.run()
        self.assertEqual(self.checked, [])  # the first pass did not know: nothing was compared
        second = self.p.run()[0]
        self.assertEqual(len(self.checked), 1, second)
        self.assertTrue(self.checked[0])
        self.assertTrue(any('its tree is the graded one' in x for x in second), second)
        self.p.run()
        self.assertEqual(len(self.checked), 1)  # once
        self.assertEqual(len(self.p.gh.merges), 1)  # and never merged twice

    def test_a_read_that_still_fails_keeps_the_check_owed(self):
        self.lose_the_read_after_the_merge(times=2)
        self.p.run()
        self.p.run()
        self.assertEqual(self.checked, [])
        self.p.run()
        self.assertEqual(len(self.checked), 1)

    def test_an_owed_check_that_finds_another_tree_halts_the_merge_job(self):
        self.lose_the_read_after_the_merge()
        self.p.run()
        with mock.patch.object(mergejob, 'tree_problem', return_value='main has another tree'):
            second = self.p.run()[0]
        self.assertTrue(any('HALTED' in x for x in second), second)
        self.assertIn('HALTED', self.p.run()[0][0])  # and the next pass is halted too

    def test_a_merge_that_did_not_happen_is_still_refused_and_owes_nothing_after_it_lands_later(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway')  # before: nothing happened, and the read says so
        self.assertIn('merge not confirmed', self.p.run()[0][0])  # a 5xx with nothing said about it
        self.assertEqual(self.checked, [])
        self.assertIn('merged: Task: T1', self.p.run()[0][0])  # the next pass lands it, with its own check
        self.assertEqual(len(self.checked), 1)
        self.p.run()
        self.assertEqual(len(self.checked), 1)  # the owed one found it not landed, and forgot it

    def lie_that_it_is_open(self, reads):
        """The merge is made with its reply lost, and the next `reads` reads of the pull request say it is open."""
        gh, real, left = self.p.gh, self.p.gh.pr, [reads]

        def pr(n):
            got = real(n)
            if gh.merges and left[0]:
                left[0] -= 1
                return dict(got, merged_at=None, state='open')
            return got

        gh.fail('merge_pr', 'HTTP 502 Bad Gateway', after=True)
        patch = mock.patch.object(gh, 'pr', pr)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_read_that_stays_behind_for_several_passes_does_not_lose_the_check(self):
        self.lie_that_it_is_open(3)  # the merge pass's own read, then two more passes
        for _ in range(3):  # the merge pass's own read, and two passes after it
            self.p.run()
        self.assertEqual(self.checked, [])
        self.p.run()
        self.assertEqual(len(self.checked), 1)  # the truth comes: one merge on GitHub, one tree check
        self.p.run()
        self.assertEqual((len(self.checked), len(self.p.gh.merges)), (1, 1))

    def test_a_check_owed_after_that_many_answers_of_not_merged_is_given_up_and_said_on_the_pull_request(self):
        self.lie_that_it_is_open(99)  # GitHub answers, and the answer is "not merged"; the fake lists it as not open
        with mock.patch.object(mergejob, 'OWED_PASSES', 3):
            lines = [self.p.run()[0] for _ in range(4)]
        self.assertEqual(self.checked, [])
        gave_up = [x for ls in lines for x in ls if 'did not say in 3 passes' in x]
        self.assertEqual(len(gave_up), 1, lines)
        self.assertIn('git rev-parse origin/main^{tree}', gave_up[0])
        said_on_the_pull_request = [
            c['body'] for c in self.p.gh.comments(self.pr['number']) if 'may have landed' in c['body']
        ]
        self.assertEqual(len(said_on_the_pull_request), 1)
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])

    def test_an_outage_of_any_length_does_not_give_up_the_check(self):
        self.lose_the_read_after_the_merge(times=12)  # GitHub cannot be asked for twelve reads
        with mock.patch.object(mergejob, 'OWED_PASSES', 3):
            lines = [self.p.run()[0] for _ in range(12)]
        self.assertFalse(any('did not say' in x for ls in lines for x in ls), lines)
        self.assertEqual(self.checked, [])
        with mock.patch.object(mergejob, 'OWED_PASSES', 3):
            self.p.run()  # GitHub answers: the change landed, and the check is made
        self.assertEqual(len(self.checked), 1)

    def test_a_4xx_to_the_merge_is_a_definite_no_and_leaves_no_note(self):
        self.p.gh.fail('merge_pr', 'HTTP 409 Conflict')
        self.assertIn('merge refused by GitHub: HTTP 409', self.p.run()[0][0])
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])

    def test_a_refused_pull_request_still_open_leaves_no_note_and_no_given_up_line_on_the_next_pass(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway')  # nothing was made, and GitHub shows it open
        self.assertIn('merge not confirmed', self.p.run()[0][0])
        self.assertEqual(len(list(mergejob.unchecked_dir(self.p.root).glob('*.json'))), 1)
        lines = self.p.run()[0]  # the next pass lands it
        self.assertTrue(any('merged: Task: T1' in x for x in lines), lines)
        self.assertFalse(any('did not say' in x for x in lines), lines)
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])

    def test_a_stop_inside_the_tree_check_leaves_it_owed_for_the_next_pass(self):
        def stopped(*a):
            raise KeyboardInterrupt()

        with mock.patch.object(mergejob, 'tree_problem', stopped), self.assertRaises(KeyboardInterrupt):
            self.p.run()  # the merge was made, then the runner was stopped before the check
        self.assertEqual(len(self.p.gh.merges), 1)
        self.assertEqual(len(list(mergejob.unchecked_dir(self.p.root).glob('*.json'))), 1)
        self.checked.clear()
        self.p.run()
        self.assertEqual(len(self.checked), 1)
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])  # made once, then removed

    def test_a_landing_that_was_checked_leaves_no_note(self):
        self.p.run()
        self.assertEqual(len(self.checked), 1)
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])

    def test_a_note_that_cannot_be_read_is_kept_and_said_not_dropped(self):
        folder = mergejob.unchecked_dir(self.p.root)
        folder.mkdir(parents=True)
        (folder / '7.json').write_text('not json')
        (folder / '8.json').symlink_to('/etc/hostname')  # a link: never followed
        lines = self.p.run()[0]
        said = [x for x in lines if 'could not be read' in x]
        self.assertEqual(len(said), 2, lines)
        self.assertEqual(sorted(f.name for f in folder.glob('*.json')), ['7.json', '8.json'])

    def test_the_note_is_never_written_through_a_link(self):
        import tempfile
        from pathlib import Path

        outside = Path(tempfile.mkdtemp()) / 'keep'
        outside.write_text('mine')
        folder = mergejob.unchecked_dir(self.p.root)
        folder.mkdir(parents=True)
        (folder / ('%d.json' % self.pr['number'])).symlink_to(outside)
        self.p.run()
        self.assertEqual(outside.read_text(), 'mine')

    def test_an_owed_check_for_a_pull_request_shown_open_is_dropped_at_the_start_of_the_pass(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway')
        self.p.run()  # not confirmed: the note stands, and the pull request is open
        self.assertEqual(len(list(mergejob.unchecked_dir(self.p.root).glob('*.json'))), 1)
        w = mergejob.Writer(self.p.gh, False, print, self.p.root)
        self.assertEqual(mergejob.owed_tree_checks(self.p.gh, self.p.cfg(), self.p.root, w), [])
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])

    def test_a_5xx_whose_text_mentions_a_4xx_is_not_a_definite_no(self):
        from sfk.github import refused

        for said, sure in (
            (FactoryError('HTTP 502 Bad Gateway: upstream said HTTP 404'), False),
            (refused('gh: upstream said HTTP 404 here (HTTP 502)'), False),
            (refused('gh: Pull Request is not mergeable (HTTP 405)'), True),
            (FactoryError('HTTP 409 Conflict'), True),
            (FactoryError('HTTP 502 Bad Gateway: upstream said (HTTP 404)'), False),  # the leading status is the answer
            (FactoryError('timed out'), False),
        ):
            with self.subTest(str(said)):
                self.assertEqual(mergejob.refused_for_sure(said), sure)

    def test_such_a_5xx_keeps_the_note_and_the_check_is_made_when_it_landed(self):
        self.p.gh.fail('merge_pr', 'HTTP 502 Bad Gateway: upstream said HTTP 404', after=True)
        self.p.run()
        self.assertEqual(len(self.p.gh.merges), 1)
        self.p.run()
        self.assertEqual(len(self.checked), 1)

    def test_a_give_up_that_cannot_be_posted_keeps_the_note_and_says_it_again_on_the_next_pass(self):
        self.lie_that_it_is_open(99)
        self.p.gh.fail('comment', 'HTTP 502 Bad Gateway', when=lambda *a: 'may have landed' in str(a))
        with mock.patch.object(mergejob, 'OWED_PASSES', 3):
            lines = [self.p.run()[0] for _ in range(4)]
            said = [x for ls in lines for x in ls if 'could not be posted' in x]
            self.assertEqual(len(said), 1, lines)
            self.assertEqual(len(list(mergejob.unchecked_dir(self.p.root).glob('*.json'))), 1)  # kept
            self.assertIn('factory halt', said[0])
            self.p.run()  # the comment goes through now
        self.assertEqual(list(mergejob.unchecked_dir(self.p.root).glob('*.json')), [])
        self.assertEqual(len([c for c in self.p.gh.comments(self.pr['number']) if 'may have landed' in c['body']]), 1)


if __name__ == '__main__':
    unittest.main()
