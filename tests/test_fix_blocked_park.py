"""A card parked because the kit's own guard stopped its run (three blocks, or a security block) is not the card's
failing: no attempt is counted, the page and `status` offer its choices (retry or drop), and a choice is accepted."""

import shutil
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_hook import Ctx, bash, edit, run_entry
from test_records import CARD

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import agents, flow, page, runner


class AParkTheGuardCausedHasWaysOn(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.root / '.factory').mkdir(exist_ok=True)
        self.gh = FakeGitHub()
        self.gh.add_issue(1, CARD)
        self.ran = []
        patch = mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root)
        patch.start()
        self.addCleanup(patch.stop)

    def three_blocks(self, cfg, role, text, cwd, log_dir):
        self.ran.append(role)
        run_dir = Path(log_dir) / ('t%d' % len(self.ran))
        env = dict(Ctx(FACTORY_TASK_PATHS='src/**').env, FACTORY_RUN_DIR=str(run_dir))
        env['FACTORY_HALT_FILE'] = str(self.root / '.factory' / 'halt')
        env['FACTORY_ROOT'] = str(self.root)
        for k in range(3):
            run_entry(edit('docs/x%d.md' % k), env)
        return True, run_dir / 'agent.log'

    def state(self):
        return flow.read_state(self.gh.comments(1), self.gh.login())[1]

    def park(self):
        return runner.tick(self.gh, CFG, self.root, launch=self.three_blocks, gate=lambda *a: 0)

    def test_the_park_is_a_blocked_one_and_no_attempt_is_counted(self):
        out = self.park()
        self.assertIn('parked: 3 blocks', out[0])
        st = self.state()
        self.assertEqual((st.get('parked_why'), st.get('fails', 0), st.get('spec_fails', 0)), ('blocked', 0, 0))
        self.assertTrue(st.get('parked') in flow.SIDES and st.get('parked_from'))

    def test_the_choices_are_retry_and_drop_on_the_page_and_in_the_words_on_the_card(self):
        self.park()
        st = self.state()
        self.assertEqual(flow.allowed_choices(st, CFG), ['drop', 'retry'])
        self.assertEqual(page.parked_values(st), ['drop', 'retry'])
        said = [c['body'] for c in self.gh.comments(1) if 'needs a person' in (c.get('body') or '')]
        self.assertTrue(
            said and "The kit's own guard stopped a run of this card" in said[-1] and 'no attempt was used' in said[-1]
        )
        self.assertIn("the kit's own guard stopped its run", flow.park_reason(dict(st, refused_lines=[]), 1, CFG))
        self.assertIn('docs/x2.md is outside this task', flow.park_reason(st, 1, CFG))  # a refusal is said first

    def test_the_page_offers_the_card_with_the_command_to_type_and_retry_among_the_values(self):
        self.park()
        _, data = page.compute(self.root, CFG, self.gh, {'failing': [], 'ok': True})
        item = next(x for x in data['waiting'] if x['item'] == 'card/1')
        self.assertEqual(item['values'], ['drop', 'retry'])
        self.assertIn('approve-local --item card/1', item['sentence'])
        self.assertIn('try again (no attempt was used)', item['sentence'])

    def test_release_retry_is_accepted_and_the_card_runs_again(self):
        self.park()
        said = runner.release(self.gh, CFG, 1, 'retry', None)
        self.assertIn('released', said)
        st = self.state()
        self.assertEqual((st.get('parked'), st.get('fails', 0)), ('', 0))
        runner.tick(self.gh, CFG, self.root, launch=self.three_blocks, gate=lambda *a: 0)
        self.assertEqual(len(self.ran), 2)  # it ran again

    def test_a_security_block_parks_the_card_with_the_same_choices_and_halts(self):
        def push(cfg, role, text, cwd, log_dir):
            run_dir = Path(log_dir) / 't1'
            env = dict(Ctx().env, FACTORY_ROOT=str(self.root), FACTORY_HALT_FILE=str(self.root / '.factory' / 'halt'))
            env['FACTORY_RUN_DIR'] = str(run_dir)
            run_entry(bash('git push origin main'), env)
            return True, run_dir / 'agent.log'

        out = runner.tick(self.gh, CFG, self.root, launch=push, gate=lambda *a: 0)
        self.assertIn('parked: security block', out[0])
        st = self.state()
        self.assertEqual((st.get('parked_why'), st.get('fails', 0)), ('blocked', 0))
        self.assertEqual(flow.allowed_choices(st, CFG), ['drop', 'retry'])


if __name__ == '__main__':
    unittest.main()
