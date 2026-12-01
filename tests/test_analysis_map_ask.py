"""`factory map ask "<question>"` through the real command line: the project's settings reach the map's command, a
model is run only through the runner's own launch (here a stand-in for the binding), and the answer is the map's own
search."""

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import model
from codemap_helpers import Repo

ON = json.dumps({'analysis': 'on', 'analysis_runs_per_day': 3})
FILES = {
    '.factory/config.json': ON,
    'src/billing/invoice.py': 'def post_entry(account, amount):\n    return 1\n',
    'README.md': '# Shop\n',
}


class MapAsk(unittest.TestCase):
    def setUp(self):
        self.r = Repo()
        self.r.commit(FILES)

    def run_factory(self, *args, binding=None):
        import factory

        out, old = io.StringIO(), os.getcwd()
        try:
            os.chdir(str(self.r.root))
            with (
                mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.r.root)}),
                mock.patch.object(model, 'real', binding or (lambda cfg, root: lambda prompt: 'post_entry\n')),
                redirect_stdout(out),
                redirect_stderr(out),
            ):
                code = factory.main(['map', 'ask', *args])
        finally:
            os.chdir(old)
        return code, out.getvalue()

    def test_the_question_is_answered_with_the_words_the_model_chose_and_the_hits_of_the_map(self):
        code, text = self.run_factory('where are entries posted?')
        self.assertEqual(code, 0, text)
        self.assertIn('Search words used: post_entry.', text)
        self.assertIn('src/billing/invoice.py:1', text)
        self.assertIn('This is approximate', text)

    def test_the_binding_gets_the_projects_settings_and_the_root(self):
        seen = []

        def binding(cfg, root):
            seen.append((cfg.get('main'), str(root)))
            return lambda prompt: 'post_entry\n'

        self.run_factory('q', binding=binding)
        self.assertEqual(seen[0][0], 'main')
        self.assertEqual(os.path.realpath(seen[0][1]), os.path.realpath(self.r.root))  # a link names one folder twice

    def test_a_model_that_cannot_run_gives_no_words_and_a_plain_line_not_a_traceback(self):
        def broken(cfg, root):
            def run(prompt):
                raise OSError('not installed')

            return run

        code, text = self.run_factory('q', binding=broken)
        self.assertEqual(code, 0)
        self.assertIn('no usable search words', text)

    def test_no_model_run_starts_inside_an_agents_run_or_while_a_halt_or_a_pause_stands(self):
        from sfk import runner

        runs = []

        def binding(cfg, root):
            return lambda prompt: runs.append(prompt) or 'post_entry\n'

        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': '1'}):
            code, text = self.run_factory('where?', binding=binding)
        self.assertNotEqual(code, 0, text)
        self.assertEqual(runs, [])  # the owner's command, refused inside an agent's run, with no model run
        runner.halt_file(self.r.root).parent.mkdir(parents=True, exist_ok=True)
        runner.halt_file(self.r.root).write_text('a block that halts the team')
        code, text = self.run_factory('where?', binding=binding)
        self.assertNotEqual(code, 0, text)
        self.assertEqual(runs, [])
        self.assertIn('lifts it', text)  # what is halted and what lifts it, in words

    def test_a_commit_option_without_a_value_is_a_plain_line_and_exit_2_not_a_traceback(self):
        code, text = self.run_factory('where?', '--commit')
        self.assertEqual(code, 2, text)
        self.assertIn('--commit takes a commit, such as HEAD', text)

    def test_the_commit_is_taken_by_its_place_so_the_same_word_in_the_question_stays(self):
        seen = []

        def binding(cfg, root):
            return lambda prompt: seen.append(prompt) or 'post_entry\n'

        code, text = self.run_factory('what', 'calls', 'main', '--commit', 'main', binding=binding)
        self.assertEqual(code, 0, text)
        self.assertIn('what calls main', seen[0])

    def test_with_the_setting_off_it_is_refused_with_the_settings_name_and_no_run_starts(self):
        runs = []
        self.r.commit({'.factory/config.json': json.dumps({'analysis': 'off'})})
        code, text = self.run_factory('where?', binding=lambda cfg, root: lambda prompt: runs.append(prompt) or 'x\n')
        self.assertNotEqual(code, 0, text)
        self.assertEqual(runs, [])
        self.assertIn('`analysis`', text)
        self.assertIn('turn the analysis on', text)

    def test_its_runs_count_in_the_days_total_and_the_one_past_the_limit_is_refused(self):
        from analysis import run

        runs = []

        def binding(cfg, root):
            return lambda prompt: runs.append(prompt) or 'post_entry\n'

        for _ in range(3):  # each question starts two runs at most; the day's limit is three
            self.run_factory('where are entries posted?', binding=binding)
        self.assertEqual(run.runs_today(self.r.root), 3)
        before = len(runs)
        code, text = self.run_factory('once more', binding=binding)
        self.assertNotEqual(code, 0, text)
        self.assertEqual(len(runs), before)
        self.assertIn('analysis_runs_per_day', text)

    def test_the_owners_hook_refuses_ask_inside_an_agent_and_lets_the_words_that_only_read_through(self):
        from sfk import hook

        self.assertTrue(hook.owner_only('map', ['ask', 'where?']))
        for words in ([], ['find', 'x'], ['show'], ['build'], ['check'], ['lines'], ['reach'], ['classes']):
            self.assertFalse(hook.owner_only('map', words), words)


class AnalysisStatus(unittest.TestCase):
    def test_a_commit_option_without_a_value_is_a_plain_line_and_exit_2_not_a_traceback(self):
        import factory

        r = Repo()
        r.commit(FILES)
        out, old = io.StringIO(), os.getcwd()
        try:
            os.chdir(str(r.root))
            with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(r.root)}), redirect_stdout(out):
                code = factory.main(['analysis', 'status', '--commit'])
        finally:
            os.chdir(old)
        self.assertEqual(code, 2, out.getvalue())
        self.assertIn('--commit, which takes a commit', out.getvalue())


if __name__ == '__main__':
    unittest.main()
