"""Every agent run has a name and a record (the runner's tick, against the in-memory GitHub).

A run is written when it starts and again when it ends (`.factory/runs/<card>/<run>/run.json`), and its end is one more
comment on the card, so the roster is rebuilt from GitHub with this computer's records gone. A run cut off leaves a
record with no end: it is read as "ended without a result". The old `Factory use:` line is left as it was."""

import copy
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from management import runs

from fake import CFG, FakeGitHub
from sfk import agents, runner, use

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'
NAME = re.compile(r'^acme/widgets/1/[a-z_]+/(primary|secondary)-\w+/try\d+$')


class Crash(BaseException):
    """What a power cut or a kill is to the runner: nothing after the launch ever runs."""


def no_gate(gh, cfg, root, f):
    return False


class RunRecords(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, CARD)

    def tick(self, launch):
        return runner.tick(self.gh, self.cfg, self.root, launch=launch, gate=no_gate)

    def reported(self):
        log = Path(tempfile.mkdtemp()) / 'out.json'
        log.write_text(json.dumps({'usage': {'input_tokens': 5, 'output_tokens': 7}}))
        return lambda *a: (True, str(log))

    def fails(self, *a):
        return False, None

    def dies(self, *a):
        raise Crash()

    def bodies(self):
        return [c['body'] for c in self.gh.comments(1)]

    def test_each_agent_run_leaves_one_named_record_and_one_comment(self):
        self.tick(self.fails)
        self.tick(self.fails)
        found = runs.read(self.root, 1)
        self.assertEqual(len(found), 2)
        for rec in found:
            self.assertRegex(rec['name'], NAME)
            self.assertTrue(rec['started'] and rec['finished'])
            self.assertEqual(rec['result'], 'failed')
        self.assertEqual([r['attempt'] for r in found], [1, 2])  # the next try of the same role is the next number
        self.assertEqual(len(runs.ended(self.gh.comments(1), self.gh.login())), 2)

    def test_a_run_on_a_card_that_came_from_an_inbox_item_names_the_item(self):
        from inbox import store

        self.cfg['accounts']['merger'] = self.gh.me  # the machine's own account closes the item
        n = store.write(self.gh, self.cfg, 'Let me export a report', 'a person', root=self.root)
        store.close_with(self.gh, n, 'card:1')  # the item became card 1
        self.tick(self.fails)
        self.assertEqual([r['inbox'] for r in runs.read(self.root, 1)], ['inbox/%d' % n])

    def test_a_run_on_a_card_no_inbox_item_became_names_none(self):
        self.tick(self.fails)
        self.assertEqual([r['inbox'] for r in runs.read(self.root, 1)], [''])

    def test_a_run_cut_off_in_the_middle_is_a_record_with_no_end_and_no_comment(self):
        with self.assertRaises(Crash):
            self.tick(self.dies)
        (rec,) = runs.read(self.root, 1)
        self.assertEqual(rec['finished'], '')
        self.assertEqual(runs.NONE, 'ended without a result')
        self.assertEqual(runs.ended(self.gh.comments(1), self.gh.login()), [])

    def test_the_old_use_line_is_untouched_and_the_new_line_parses_beside_it(self):
        self.tick(self.reported())
        use_lines = [b for b in self.bodies() if b.startswith('Factory use:')]
        run_lines = [b for b in self.bodies() if b.startswith('Factory run:')]
        self.assertEqual((len(use_lines), len(run_lines)), (1, 1))
        self.assertTrue(use.LINE.match(use_lines[0]), use_lines)  # the old reader still reads its own line
        self.assertEqual(use.LINE.match(use_lines[0]).group(2), '12')
        self.assertIsNone(use.LINE.match(run_lines[0]))  # and the new line is not taken for a use line
        (row,) = runs.ended(self.gh.comments(1), self.gh.login())
        self.assertEqual((row['result'], row['tokens']), ('ok', 12))

    def test_the_runs_are_read_again_from_github_when_this_computers_records_are_gone(self):
        self.tick(self.fails)
        before = runs.ended(self.gh.comments(1), self.gh.login())
        shutil.rmtree(self.root / '.factory' / 'runs' / '1' / 'x', True)
        for p in (self.root / '.factory' / 'runs').glob('1/*/run.json'):
            p.unlink()
        self.assertEqual(runs.read(self.root, 1), [])
        self.assertEqual(runs.ended(self.gh.comments(1), self.gh.login()), before)
        self.assertEqual(len(before), 1)

    def test_a_comment_in_the_form_written_by_anyone_else_enters_nothing(self):
        self.tick(self.fails)
        before = runs.ended(self.gh.comments(1), self.gh.login())
        forged = {
            'user': {'login': 'mallory'},
            'body': 'Factory run: acme/widgets/1/builder/primary-gpt/try1 ok 5 tokens 1.0 min',
        }
        self.assertEqual(
            runs.ended(self.gh.comments(1) + [forged], self.gh.login()), before
        )  # not the runner's account
        self.assertEqual(runs.attempt_of(self.gh.comments(1) + [forged], 'builder', self.gh.login()), 1)  # nor a try

    def test_the_model_level_rides_as_one_optional_word_and_an_old_line_is_unchanged(self):
        run = runs.start(self.root, self.cfg, 1, 'builder', 'primary', 'gpt', 1, level='strongest')
        line = runs.finish(run, 'ok', 3, 0.5)
        self.assertEqual(
            line, 'Factory run: acme/widgets/1/builder/primary-gpt/try1 ok 3 tokens 0.5 min level strongest'
        )
        self.assertTrue(runs.LINE.match(line))
        plain = runs.finish(runs.start(self.root, self.cfg, 1, 'builder', 'primary', 'gpt', 2), 'ok', 3, 0.5)
        self.assertTrue(plain.endswith(' 0.5 min'))  # no level named: the line is what it was

    def test_a_run_that_is_started_is_written_down_for_the_next_runner(self):
        from sfk import leftovers

        leftovers.DIR[0] = self.root / '.factory' / 'agents'
        self.addCleanup(leftovers.DIR.__setitem__, 0, None)
        seen = []

        def look(*a):
            seen.append(sorted(p.name for p in leftovers.DIR[0].glob('run-*.json')))
            return False, None

        self.tick(look)
        self.assertEqual(len(seen[0]), 1)  # while the run is on
        self.assertEqual(sorted(leftovers.DIR[0].glob('run-*.json')), [])  # and struck out when it ended

    def test_without_the_record_a_run_leaves_none(self):
        case = RunRecords('test_each_agent_run_leaves_one_named_record_and_one_comment')
        quiet = lambda root, cfg, card, role, side, tool, attempt: {  # noqa: E731
            'name': 'x/1/%s/s-t/try1' % role,
            'tool': tool,
            'finished': '',
            'path': str(Path(tempfile.mkdtemp()) / 'none' / 'run.json'),
        }
        suite = unittest.TestSuite([case])
        with mock.patch.object(runs, 'start', quiet), mock.patch.object(runs, 'read', lambda root, card: []):
            result = unittest.TextTestRunner(stream=__import__('io').StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())


if __name__ == '__main__':
    unittest.main()
