"""H4: attempts are counted from history, before the run.

Each test is an attack that got through (BUILD-W11), driven through the real entry; it fails without the code
that closes it."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG, FakeGitHub
from sfk import agents, flow, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class Attempts(unittest.TestCase):
    """H4: attempts are counted from history, before the run."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.launched = 0
        self.kill = False

    def launch(self, cfg, role, text, cwd, log_dir):
        self.launched += 1
        if self.kill:
            raise KeyboardInterrupt  # the runner is killed mid-run: nothing after the launch ever runs
        return True, None  # an agent that finishes and changes nothing on GitHub

    def tick(self, k=1):
        out = []
        for _ in range(k):
            out += runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate)
        return out

    def state(self):
        cid, st = flow.read_state(self.gh.comments(1), self.cfg['accounts']['runner'])
        return cid, st

    def test_editing_the_state_comment_to_zero_changes_nothing(self):
        self.tick(2)
        cid, st = self.state()
        self.assertEqual(st['spec_fails'], 2)
        self.gh.edit_comment(cid, runner.state_body(dict(st, spec_fails=0, spec_rounds=0)))  # the attack: one edit
        self.assertEqual(self.state()[1]['spec_fails'], 2)  # read from the history, not from the number in the comment
        self.tick()
        self.assertEqual(self.state()[1]['spec_fails'], 3)

    def test_a_run_killed_after_launch_still_counts_and_the_loop_ends(self):
        self.kill = True
        for _ in range(12):
            try:
                self.tick()
            except KeyboardInterrupt:
                pass
        # three attempts, the other family's one run, the planning side's one look: then a person
        # and the runs given back because the run died (flow.DIED_KEPT in a row), which are not attempts
        self.assertLessEqual(self.launched, self.cfg['max_failures'] + 2 + flow.DIED_KEPT)
        self.assertGreaterEqual(self.state()[1].get('spec_fails', 0), self.cfg['max_failures'])

    def test_a_state_comment_edited_by_a_builder_account_parks_the_card_in_words(self):
        self.tick()
        cid, _ = self.state()
        self.gh.edits[cid] = ['bot-build']
        ran = self.launched
        out = self.tick(2)
        self.assertEqual(self.launched, ran)  # nothing ran on a state nobody can trust
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('bot-build', said)
        self.assertIn('edited', said)
        self.assertTrue(any('edited' in x for x in out), out)

    def test_a_person_clears_a_tampered_state_and_the_count_is_kept(self):
        self.tick(2)
        cid, before = self.state()
        self.gh.edits[cid] = ['bot-build']
        self.gh.edit_comment(cid, runner.state_body(dict(before, spec_fails=0)))
        self.tick()
        runner.release(self.gh, self.cfg, 1, 'retry')
        new_cid, after = self.state()
        self.assertNotEqual(new_cid, cid)  # a new state comment: the edited one is left behind
        self.assertEqual(self.gh.edits.get(new_cid, []), [])
        self.assertEqual(after['spec_fails'], 2)  # the attempts were in the history all along
        self.tick()
        self.assertEqual(self.state()[1]['spec_fails'], 3)


class Removed(Attempts):
    """What a person can still do to the record: delete comments. A deleted attempt must never buy another."""

    def remove(self, keep):
        self.gh.comments_[1] = [c for c in self.gh.comments_[1] if keep(c)]

    def parked_in_words(self, ran):
        out = self.tick(2)
        self.assertEqual(self.launched, ran, out)  # nothing ran on a record with a part missing
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn("part of this card's record was removed", said)

    def test_one_deleted_attempt_comment_parks_the_card_in_words(self):
        self.tick(2)
        first = next(c['id'] for c in self.gh.comments(1) if c['body'].startswith('Factory attempt:'))
        self.remove(lambda c: c['id'] != first)
        self.parked_in_words(self.launched)

    def test_the_runners_own_note_that_it_opened_a_pull_request_is_not_a_deleted_record(self):
        note = {
            'id': 1,
            'user': {'login': 'runner'},
            'body': 'Factory: opened pull request #3.\n\n<!-- factory-opened 3 -->',
        }
        self.assertEqual(flow.removed_record([note], 'runner', True), [])  # a fresh card the runner just opened
        said = dict(note, id=2, body='Factory: something else it said before its state was deleted')
        self.assertEqual(flow.removed_record([note, said], 'runner', True), ['the state comment'])

    def test_a_card_held_for_a_cut_record_offers_retry_and_drop_and_drop_closes_it(self):
        self.tick(2)
        first = next(c['id'] for c in self.gh.comments(1) if c['body'].startswith('Factory attempt:'))
        self.remove(lambda c: c['id'] != first)
        self.parked_in_words(self.launched)
        self.assertEqual(flow.allowed_choices(self.state()[1]), ['drop', 'retry'])  # the park's own two choices
        runner.release(self.gh, self.cfg, 1, 'drop')
        self.assertEqual(self.gh.issue(1)['state'], 'closed')
        self.assertIn('dropped', [x['name'] for x in self.gh.issue(1)['labels']])

    def test_every_attempt_comment_deleted_parks_the_card_too(self):
        self.tick(2)
        self.remove(lambda c: not c['body'].startswith('Factory attempt:'))
        self.parked_in_words(self.launched)

    def test_a_deleted_state_comment_on_a_card_with_a_pull_request_parks_it(self):
        pr = self.gh.open_pr(1, spec=True, head='%040x' % 7)
        self.gh.set_checks(pr['head']['sha'])
        self.tick()
        self.assertTrue(self.state()[0])
        self.remove(lambda c: 'factory-state' not in c['body'])
        self.parked_in_words(self.launched)

    def test_deleting_the_state_comment_every_pass_does_not_free_a_card_to_run_for_ever(self):
        self.kill = True
        for _ in range(30):
            self.remove(lambda c: 'factory-state' not in c['body'])  # the one comment a person may delete each pass
            try:
                self.tick()
            except KeyboardInterrupt:
                pass
        # and the runs given back because the run died (flow.DIED_KEPT in a row), which are not attempts
        self.assertLessEqual(self.launched, self.cfg['max_failures'] + 2 + flow.DIED_KEPT)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')

    def test_a_person_clears_a_card_with_a_missing_record_and_the_count_that_is_left_is_kept(self):
        self.tick(2)
        first = next(c['id'] for c in self.gh.comments(1) if c['body'].startswith('Factory attempt:'))
        self.remove(lambda c: c['id'] != first)
        self.tick()
        runner.release(self.gh, self.cfg, 1, 'retry')
        self.assertEqual(self.state()[1]['spec_fails'], 2)  # the larger of the two counts is the one kept
        self.tick()
        self.assertEqual(self.state()[1]['spec_fails'], 3)


if __name__ == '__main__':
    unittest.main()
