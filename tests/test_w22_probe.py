"""The model probe (scripts/modelchoice/probe.py): four plain answers, a sentence fails closed, no key is needed or
passed, and only a level that answered `works` is listed. A stand-in tool answers; nothing here uses an account."""

import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from modelchoice import probe

KEYS = (  # what could bill another account than the subscription, listed in agent_env as a project may
    'ANTHROPIC_API_KEY',
    'OPENAI_API_KEY',
    'AWS_SECRET_ACCESS_KEY',
    'CLAUDE_CODE_USE_BEDROCK',
    'ANTHROPIC_BASE_URL',
    'GOOGLE_APPLICATION_CREDENTIALS',
)
TOOL = str(Path(__file__).with_name('standin_model_tool.py'))


def spec(**tiers):
    return {
        'command': [TOOL],
        'model_flag': ['--model', '{model}'],
        'tiers': {t: [{'name': n} for n in names] for t, names in tiers.items()},
    }


class ProbeTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(__import__('shutil').rmtree, self.root, True)
        patch = mock.patch.object(probe, 'TIMEOUT', 2)  # the stand-in that never answers is waited for 2 seconds
        patch.start()
        self.addCleanup(patch.stop)

    def ask(self, name, cfg=None, env=None):
        with mock.patch.dict(os.environ, env or {}):
            return probe.probe(cfg or {'probe_timeout_seconds': 1}, self.root, 'x', spec=spec(quick=[name]))['quick']

    def test_the_four_answers(self):
        self.assertEqual(self.ask('ok')['answer'], 'works')
        self.assertEqual(self.ask('refuse')['answer'], 'not on this plan')
        self.assertEqual(self.ask('slow')['answer'], 'no answer in time')
        self.assertEqual(self.ask('signedout')['answer'], 'tool not installed or not signed in')
        gone = dict(spec(quick=['ok']), command=['no-such-tool-here'])
        got = probe.probe({}, self.root, 'x', spec=gone)['quick']
        self.assertEqual(got['answer'], 'tool not installed or not signed in')

    def test_a_sentence_is_not_a_yes(self):
        self.assertEqual(self.ask('chat')['answer'], 'no answer in time')
        self.assertEqual(probe.working(self.root, 'x'), {})

    def test_no_key_is_needed_or_passed(self):
        keys = {k: 'secret' for k in KEYS}
        cfg = {'agent_env': list(keys), 'probe_timeout_seconds': 5}
        self.assertEqual(self.ask('nokey', cfg, keys)['answer'], 'works')  # the tool saw none of them
        with mock.patch.dict(os.environ, {}, clear=True):
            got = probe.probe({}, self.root, 'x', spec=dict(spec(quick=['ok']), command=[TOOL]))
        self.assertEqual(got['quick']['answer'], 'works')  # an empty environment is enough

    def test_only_what_works_is_listed_with_the_day(self):
        s = spec(quick=['refuse', 'ok'], standard=['refuse'], strongest=['chat'])
        probe.probe({'probe_timeout_seconds': 5}, self.root, 'x', spec=s, today=date(2026, 11, 27))
        self.assertEqual(
            probe.working(self.root, 'x', date(2026, 11, 28)), {'quick': 'ok'}
        )  # the first that works settles a tier
        saved = json.loads((Path(self.root) / '.factory/state/model-probe.json').read_text())
        self.assertEqual(saved['day'], '2026-11-27')
        self.assertEqual(probe.working(self.root, 'other'), {})

    def test_due_only_for_levels_in_use_and_not_asked_today(self):
        probe.probe({}, self.root, 'x', spec=spec(quick=['ok']), today=date(2026, 11, 27))
        use = [('x', 'quick'), ('x', 'strongest')]
        self.assertEqual(probe.due(self.root, use, date(2026, 11, 27)), [('x', 'strongest')])
        self.assertEqual(probe.due(self.root, use, date(2026, 11, 28)), use)
        self.assertEqual(probe.due(self.root, [], date(2026, 11, 28)), [])

    def test_a_tool_with_no_selectors_uses_its_default_and_asks_nothing(self):
        with mock.patch.object(probe.adapters, 'for_model') as made:
            self.assertEqual(probe.probe({}, self.root, 'codex'), {})
        made.assert_not_called()
        self.assertFalse(Path(self.root, probe.FILE).exists())
        self.assertEqual(probe.working(self.root, 'codex'), {})
        self.assertIn('no requests', probe.cost_sentence('codex'))

    def test_a_level_with_no_entry_is_never_tried(self):
        with mock.patch.object(probe.adapters, 'for_model') as made:
            got = probe.probe({}, self.root, 'x', tiers=['strongest'], spec=spec(quick=['ok']))
        made.assert_not_called()
        self.assertNotEqual(got['strongest']['answer'], 'works')
        self.assertEqual(probe.working(self.root, 'x'), {})

    def test_cost_is_told_first_and_the_data_rows_are_marked(self):
        self.assertIn('up to 3 tiny requests', probe.cost_sentence('claude'))
        for rows in probe._spec('claude')['tiers'].values():
            self.assertTrue(all(r['note'] == 'starting guess, not measured' for r in rows))

    def test_a_broken_state_file_means_nothing_is_used(self):
        p = Path(self.root, probe.FILE)
        p.parent.mkdir(parents=True)
        p.write_text('[1, 2')
        self.assertEqual(probe.working(self.root, 'x'), {})
        p.write_text('{"tools": {"x": {"quick": "works"}}}')
        self.assertEqual(probe.working(self.root, 'x'), {})


if __name__ == '__main__':
    unittest.main()
