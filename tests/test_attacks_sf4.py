"""One reviewer account and two model families is one rule, for the spec stage and the build stage alike: a risky
card is checked by the building side and reviewed by the planning side, on both. Through the runner."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, flow, runner


class OneAccountTwoFamilies(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['accounts']['reviewer2'] = ''
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)

    def ticks(self, w, k=14):
        for _ in range(k):
            runner.tick(self.gh, self.cfg, self.root, launch=w.launch, gate=no_gate)
            for sp in self.gh.prs_for_branch(flow.spec_branch(1)):  # a person merges the spec (merge_mode person)
                if sp['state'] == 'open':
                    last = (self.gh.comments_[1] or [{}])[-1].get('body', '')
                    if 'waiting for a person to merge PR #%d' % sp['number'] in last:
                        self.gh.merge(sp, 'a-person')

    def test_a_risky_card_goes_through_both_stages_with_one_reviewer_account_and_two_families(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'risk/security'))
        w = World(self.gh)
        self.ticks(w)
        self.assertEqual(w.ran[:3], ['spec_writer', 'spec_checker', 'spec_reviewer'], w.ran)  # the spec stage goes on
        self.assertIn('builder', w.ran)  # and the build stage too: no refusal at either
        self.assertEqual(w.ran[-2:], ['build_checker', 'reviewer'], w.ran)
        self.assertNotIn('two reviewer accounts', '\n'.join(c['body'] for c in self.gh.comments_[1]))

    def test_with_one_family_both_stages_refuse_in_the_same_words(self):
        self.cfg['models']['secondary']['family'] = self.cfg['models']['primary']['family']
        self.gh.add_issue(1, CARD, labels=('factory', 'risk/security'))
        w = World(self.gh)
        self.ticks(w, 4)
        said = '\n'.join(c['body'] for c in self.gh.comments_[1])
        self.assertIn('two reviewer accounts, or one account and two different model families', said)
        self.assertEqual(self.gh.stage(1), ['stage/human'])


if __name__ == '__main__':
    unittest.main()
