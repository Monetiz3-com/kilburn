"""A model's malformed answer never ends the runner's loop: an area paragraph whose `files` holds a list instead of a
path is dropped as listing no file it was given, and any other fault of the analysis's step is said, never raised (the
runner's after_pass catches only the factory's own errors)."""

import copy
import json
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import tick, writer
from test_analysis_store import Project, sh

from fake import CFG


def answering(paragraph):
    def launch(cfg, role, text, cwd, log_dir):
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        log = Path(log_dir) / 'agent.log'
        log.write_text('$ x\nexit 0\n--- prompt\n%s\n--- stdout\n%s\n--- stderr\n' % (text, json.dumps(paragraph)))
        return True, log

    return launch


class MalformedAnswer(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.p.areas()
        sh(self.p.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        self.cfg = dict(copy.deepcopy(CFG), analysis='on', analysis_runs_per_day=100)

    def test_a_list_where_a_path_belongs_is_dropped_not_raised(self):
        self.assertEqual(
            writer.problem(self.p.root, 'HEAD', {'text': 'x', 'files': [['a.py']]}, {'a.py'}, {}),
            'it lists no file, or a file that was not given',
        )
        q = {'text': 'x', 'files': ['a.py'], 'quotes': [{'path': ['a.py'], 'quote': 'x'}]}
        self.assertEqual(
            writer.problem(self.p.root, 'HEAD', q, {'a.py'}, {}), 'a quote is of a file the paragraph does not list'
        )
        said = []
        bad = {'paragraphs': [{'text': 'x', 'files': [['a.py']], 'quotes': []}]}
        tick.maybe(self.p.root, self.cfg, said.append, launch=answering(bad))
        self.assertFalse(any('TypeError' in line for line in said), said)

    def test_any_other_fault_of_the_step_is_said(self):
        said = []
        with mock.patch.object(tick.run, 'refresh', side_effect=KeyError('areas')):
            got = tick.maybe(self.p.root, self.cfg, said.append, launch=answering({'paragraphs': []}))
        self.assertIsNone(got)
        self.assertTrue(any(line.startswith('analysis not refreshed: KeyError') for line in said), said)


if __name__ == '__main__':
    unittest.main()
