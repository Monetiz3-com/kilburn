"""An edit to a planned card by an outsider or by an agent account is flagged at every stage, not only at intake,
and the card waits for a person. Through the runner step."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, flow, runner

PLANNED = CARD + '\nWave task: wave-1/A\n'


class AnEditedCard(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.object(runner, 'reqs_reader', lambda root, cfg: lambda issue: None),
        ):
            p.start()
            self.addCleanup(p.stop)

    def card_at(self, stage):
        self.gh.add_issue(1, PLANNED, labels=('factory', 'stage/' + stage))
        if stage in ('build', 'gate', 'review'):
            self.gh.land_spec(1)

    def edited_by(self, who):
        self.gh.writers[1].append((who, self.gh.tick()))

    def tick(self):
        w = World(self.gh)
        runner.tick(self.gh, self.cfg, self.root, launch=w.launch, gate=no_gate)
        return w.ran

    def test_an_outsiders_or_an_agents_edit_stops_a_planned_card_at_every_stage(self):
        for stage in ('spec', 'build', 'gate'):
            for who in ('drive-by', 'bot-build'):
                with self.subTest(stage=stage, who=who):
                    self.setUp()
                    self.card_at(stage)
                    self.edited_by(who)
                    ran = self.tick()
                    self.assertEqual(ran, [], (stage, who))
                    self.assertEqual(self.gh.stage(1), ['stage/human'])
                    said = '\n'.join(c['body'] for c in self.gh.comments_[1])
                    self.assertIn(who, said)

    def test_a_card_waiting_for_a_person_is_flagged_too(self):
        self.setUp()
        self.card_at('human')
        self.edited_by('drive-by')
        self.tick()
        said = '\n'.join(c['body'] for c in self.gh.comments_[1])
        self.assertIn('drive-by', said)
        _ = flow

    def test_a_card_the_machine_wrote_itself_is_not_flagged(self):
        self.setUp()
        self.gh.add_issue(1, PLANNED, labels=('factory', 'stage/build'), author='bot-merge')
        self.gh.land_spec(1)
        self.assertEqual(self.tick(), ['builder'])


if __name__ == '__main__':
    unittest.main()
