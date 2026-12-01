"""The analysis through the REAL `agents.launch` with a stand-in model tool, in the empty folder its asker makes: what
`task_scope` and `project_of` do for a folder that is no git folder is known here and not guessed (they need none),
and the answer is read from the log the real launch writes."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import model

from fake import CFG
from sfk import agents

# the tool: one line, then the start of the prompt it was given
SAYS = "import sys; print('post_entry\\n' + open(sys.argv[1]).read()[:5].upper())"


class TheRealLaunchRunsTheAsker(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.cfg = json.loads(json.dumps(CFG))
        for side in self.cfg['models']:
            self.cfg['models'][side] = {
                'family': 'scripted',
                'runtime': 'command',
                'command': [sys.executable, '-c', SAYS, '{prompt_file}'],
                'prompt': 'file',
            }
        env = {'FACTORY_BUILDER_TOKEN': 'b', 'FACTORY_REVIEWER_TOKEN': 'r', 'FACTORY_MERGER_TOKEN': 'm'}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_answer_the_tool_printed_comes_back_through_the_real_launch_in_an_empty_folder(self):
        run = model.asker(agents.launch, self.cfg, 'spec_writer', self.folder)
        self.assertEqual(run('hello there').strip().splitlines(), ['post_entry', 'HELLO'])

    def test_every_role_the_analysis_uses_is_started_by_the_real_launch_in_that_folder(self):
        for role in ('spec_writer', 'builder'):
            run = model.asker(agents.launch, self.cfg, role, self.folder)
            self.assertIn('post_entry', run('x' * 10), role)

    def test_a_tool_that_exits_with_an_error_is_an_error_not_an_empty_answer(self):
        self.cfg['models']['primary']['command'] = [sys.executable, '-c', 'import sys; sys.exit(3)', '{prompt_file}']
        self.cfg['models']['secondary']['command'] = [sys.executable, '-c', 'import sys; sys.exit(3)', '{prompt_file}']
        run = model.asker(agents.launch, self.cfg, 'spec_writer', self.folder)
        with self.assertRaises(Exception) as e:
            run('x')
        self.assertIn('did not finish', str(e.exception))


if __name__ == '__main__':
    unittest.main()
