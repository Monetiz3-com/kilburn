"""A refused attempt by an agent to change files outside its task, another task's tests or the factory's own
settings leaves one plain line on the card and on the page. Through the runner step and the page's card rows."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from sfk import agents, page, runner


class ARefusedChange(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root / ('review-%d' % pr)),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)
        self.gh.land_spec(1)

    def tick_with_refusals(self, rows):
        w = World(self.gh)

        def launch(cfg, role, text, cwd, log_dir):
            Path(log_dir).mkdir(parents=True, exist_ok=True)
            (Path(log_dir) / 'events.jsonl').write_text(''.join(json.dumps({'decision': r}) + '\n' for r in rows))
            (Path(log_dir) / 'agent.log').write_text('$ x\nexit 0\n--- prompt\np\n--- stdout\nok\n--- stderr\n')
            return w.launch(cfg, role, text, cwd, log_dir)[0], Path(log_dir) / 'agent.log'

        runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)

    def test_each_refusal_is_one_plain_line_on_the_card_and_the_page_shows_it(self):
        self.tick_with_refusals(
            [
                {
                    'decision': 'block',
                    'rule': 'task-paths',
                    'reason': "docs/other.md is outside this task's paths (src/**)",
                },
                {
                    'decision': 'block',
                    'rule': 'acceptance',
                    'reason': 'acceptance tests are fixed for a behaviour task (tests/acceptance/2/test_x.py)',
                },
                {'decision': 'allow', 'rule': '', 'reason': ''},
            ]
        )
        said = [c['body'] for c in self.gh.comments_[1] if c['body'].startswith('Factory: A change was refused')]
        self.assertEqual(len(said), 2, said)  # one line for each refusal
        self.assertIn('docs/other.md', said[0])
        self.assertIn('tests/acceptance/2/test_x.py', said[1])
        self.assertNotIn(str(self.root), '\n'.join(said))
        row = next(r for r in page.cards(self.root, self.cfg, self.gh, {}) if r['n'] == 1)
        self.assertIn('tests/acceptance/2/test_x.py', row['refused'])

    def test_a_refusal_of_a_place_outside_the_task_carries_no_local_path(self):
        rows = [
            {'decision': 'block', 'rule': 'kit', 'reason': 'the kit is not editable by agents (/opt/kit/x.py)'},
            {
                'decision': 'block',
                'rule': 'factory-files',
                'reason': "the runner's files and other agents' worktrees are closed (/opt/runner/.factory/a)",
            },
            {
                'decision': 'block',
                'rule': 'outside-worktree',
                'reason': 'write outside your own worktree (/opt/elsewhere/b)',
            },
            {
                'decision': 'block',
                'rule': 'unknown-target',
                'reason': 'cannot tell where this writes (/opt/some/$X/c); use a plain path',
            },
        ]
        self.tick_with_refusals(rows)
        said = [c['body'] for c in self.gh.comments_[1] if c['body'].startswith('Factory: A change was refused')]
        self.assertEqual(len(said), 4, said)
        self.assertNotIn('/opt/', '\n'.join(said))
        row = next(r for r in page.cards(self.root, self.cfg, self.gh, {}) if r['n'] == 1)
        self.assertNotIn('/opt/', row['refused'])

    def test_the_card_row_keeps_every_refused_change_not_only_the_last(self):
        self.tick_with_refusals(
            [
                {'decision': 'block', 'rule': 'task-paths', 'reason': "a.md is outside this task's paths (src/**)"},
                {'decision': 'block', 'rule': 'task-paths', 'reason': "b.md is outside this task's paths (src/**)"},
            ]
        )
        row = next(r for r in page.cards(self.root, self.cfg, self.gh, {}) if r['n'] == 1)
        self.assertIn('a.md', row['refused'])
        self.assertIn('b.md', row['refused'])


if __name__ == '__main__':
    unittest.main()
