"""H8: nothing that decides lives only in a local file.

Each test is an attack that got through (BUILD-W11), driven through the real entry; it fails without the code
that closes it."""

import copy
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from fake import CFG, FakeGitHub
from sfk import agents, mergejob, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class LocalState(unittest.TestCase):
    """H8: nothing that decides lives only in a local file. Each test deletes the runner's whole local folder between
    passes and expects the decision it would have had."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T12:00:00Z'}),
        ):
            p.start()
            self.addCleanup(p.stop)

    def wipe(self):
        shutil.rmtree(self.root / '.factory', ignore_errors=True)

    def at(self, t):
        mock.patch.dict(os.environ, {'FACTORY_NOW': t}).start()

    def test_a_step_that_keeps_raising_waits_even_when_the_local_folder_is_deleted_each_pass(self):
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        calls = []

        def step(*a, **kw):
            calls.append(1)
            raise RuntimeError('boom')

        out = []
        with mock.patch.object(runner, 'step', step):
            for _ in range(8):
                self.wipe()
                out += runner.tick(self.gh, self.cfg, self.root, gate=no_gate)
        self.assertEqual(len(calls), runner.STEP_ERRORS_BEFORE_WAIT, out)  # then it waits: no endless repeat
        self.assertTrue(any('waiting' in x for x in out), out)

    def test_a_side_wide_wait_holds_the_other_card_even_when_the_local_folder_is_deleted(self):
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.gh.add_issue(2, CARD, labels=[self.cfg['label']])
        ran = []

        def limit(cfg, role, text, cwd, log_dir):
            ran.append(role)
            log = Path(self.root) / 'agent.log'
            log.write_text('$ x\nexit 1\n--- prompt\n%s\n--- stdout\n\n--- stderr\nClaude usage limit reached\n' % text)
            return False, log

        def fine(cfg, role, text, cwd, log_dir):
            ran.append(role)
            return True, None

        runner.tick(self.gh, self.cfg, self.root, launch=limit, gate=no_gate, card=1)
        self.assertEqual(len(ran), 1)
        self.wipe()
        self.at('2026-11-22T12:05:00Z')
        lines = runner.tick(self.gh, self.cfg, self.root, launch=fine, gate=no_gate)
        self.assertEqual(len(ran), 1, lines)  # card 2 does not start: the side is held, from GitHub
        self.assertTrue(any('usage limit' in x and 'waiting' in x for x in lines), lines)

    def test_one_cards_failure_to_be_written_never_stops_the_other_cards(self):
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.gh.add_issue(2, CARD, labels=[self.cfg['label']])

        def step(gh, cfg, root, issue, me, **kw):
            if issue['number'] == 2:
                raise RuntimeError('boom on card 2')
            return '#1 stepped'

        real_comment, real_comments = self.gh.comment, self.gh.comments

        def comment(n, body):
            if n == 2:
                raise RuntimeError('GitHub 502 on card 2')
            return real_comment(n, body)

        def comments(n):
            if n == 2 and self.gh_down:
                raise RuntimeError('GitHub 502 on card 2')
            return real_comments(n)

        for down in (False, True):
            self.gh_down = down
            with (
                mock.patch.object(runner, 'step', step),
                mock.patch.object(self.gh, 'comment', comment),
                mock.patch.object(self.gh, 'comments', comments),
            ):
                lines = runner.tick(self.gh, self.cfg, self.root, gate=no_gate)
            self.assertEqual(len(lines), 2, lines)  # both cards answered
            self.assertIn('#1 stepped', lines)
            self.assertTrue(lines[1].startswith('#2 error'), lines)


@slow  # a whole walk of two minutes: the full set runs it; the fast set has the cases above and the half-built walk
class TheWalkWithoutItsLocalState(unittest.TestCase):
    """H8, whole: the end-to-end walk gives the same result when the runner's local folder is deleted before every
    pass of the runner and of the machine."""

    # the project's own config and the owner's records are inputs; so is the infrastructure plan the owner approved by
    # its hash, kept for the apply (a deleted one is refused safely, "the saved plan is gone", not guessed again)
    KEEP = {'config.json', 'approvals', 'applied', 'infra'}

    @staticmethod
    def wipe(root):
        folder = Path(root) / '.factory'
        if not folder.is_dir():
            return
        for item in folder.iterdir():
            if item.name in TheWalkWithoutItsLocalState.KEEP or item.suffix == '.lock':
                continue
            shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink()

    def test_the_walk_gives_the_same_result_with_the_local_state_deleted_between_passes(self):
        from walk import Walk

        real_tick, real_machine = runner.tick, mergejob.machine_once

        def tick(gh, cfg, root, *a, **kw):
            self.wipe(root)
            return real_tick(gh, cfg, root, *a, **kw)

        def machine(gh, cfg, root, *a, **kw):
            self.wipe(root)
            return real_machine(gh, cfg, root, *a, **kw)

        with mock.patch.object(runner, 'tick', tick), mock.patch.object(mergejob, 'machine_once', machine):
            results = Walk().run()
        self.assertEqual([r for r in results if r[1] != 'done' and not r[1].startswith('waits for')], [], results)


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))  # the approval function's own folder


if __name__ == '__main__':
    unittest.main()
