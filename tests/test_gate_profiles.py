"""Gate profiles: the acceptance checks for a project that is not Python, and a gate with its own time limit."""

import copy
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG
from repo_helpers import server
from sfk import common, gateprofile, mergejob
from sfk.common import DEFAULTS, merge

HEAD = ''


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


VITEST_LOAD_FAILURE = """
 FAIL  tests/acceptance/T5/greet.test.ts [ tests/acceptance/T5/greet.test.ts ]
Error: Failed to resolve import "../../../src/greet" from "tests/acceptance/T5/greet.test.ts". Does the file exist?
 Test Files  1 failed (1)
      Tests  no tests
"""
VITEST_REAL_FAILURE = """
 FAIL  tests/acceptance/T5/greet.test.ts > greets > says hi
AssertionError: expected 'x' to be 'hi'
 Test Files  1 failed (1)
      Tests  1 failed | 0 passed (1)
"""
JEST_LOAD_FAILURE = """
FAIL tests/acceptance/T5/greet.test.ts
  Test suite failed to run
    Cannot find module '../../../src/greet' from 'tests/acceptance/T5/greet.test.ts'
Tests:       0 total
"""
JEST_REAL_FAILURE = """
FAIL tests/acceptance/T5/greet.test.ts
  greets
    x says hi
Tests:       1 failed, 1 total
"""


class Profiles(unittest.TestCase):
    def cfg(self, raw):
        return merge(DEFAULTS, common.with_gate_profile(raw))

    def verdict(self, cfg, output):
        lines = output.splitlines()
        norun = mergejob.norun_line(lines, cfg['acceptance_norun_patterns'])
        ran = any(__import__('re').search(p, line) for p in cfg['acceptance_ran_patterns'] for line in lines)
        return norun, ran

    def test_python_unittest_is_the_default_and_nothing_changes(self):
        cfg = self.cfg({})
        self.assertEqual(cfg['acceptance_test_cmd'], DEFAULTS['acceptance_test_cmd'])
        self.assertEqual(cfg['acceptance_norun_patterns'], DEFAULTS['acceptance_norun_patterns'])

    def test_the_four_profiles_fill_the_command_the_files_and_the_patterns(self):
        for name, cmd, tests in (
            ('python-pytest', 'pytest', '.py'),
            ('ts-vitest', 'vitest', '.test.ts'),
            ('ts-jest', 'jest', '.test.ts'),
        ):
            cfg = self.cfg({'gate_profile': name})
            self.assertIn(cmd, cfg['acceptance_test_cmd'], name)
            self.assertTrue(any(tests in g for g in cfg['acceptance_tests']), name)
            self.assertTrue(cfg['acceptance_norun_patterns'] and cfg['acceptance_ran_patterns'], name)

    def test_what_the_config_sets_by_hand_wins_over_the_profile(self):
        cfg = self.cfg({'gate_profile': 'ts-vitest', 'acceptance_test_cmd': 'my-runner {path}'})
        self.assertEqual(cfg['acceptance_test_cmd'], 'my-runner {path}')
        self.assertIn('vitest', self.cfg({'gate_profile': 'ts-vitest'})['acceptance_test_cmd'])

    def test_an_unknown_profile_is_refused_with_the_known_ones(self):
        with self.assertRaises(common.FactoryError) as e:
            self.cfg({'gate_profile': 'cobol'})
        self.assertIn('ts-vitest', str(e.exception))

    def test_a_vitest_file_that_fails_to_load_did_not_run_and_a_real_failure_did(self):
        cfg = self.cfg({'gate_profile': 'ts-vitest'})
        norun, _ = self.verdict(cfg, VITEST_LOAD_FAILURE)
        self.assertIn('Failed to resolve import', norun)
        norun, ran = self.verdict(cfg, VITEST_REAL_FAILURE)
        self.assertEqual((norun, ran), ('', True))

    def test_a_jest_suite_that_fails_to_run_did_not_run_and_a_real_failure_did(self):
        cfg = self.cfg({'gate_profile': 'ts-jest'})
        self.assertIn('Test suite failed to run', self.verdict(cfg, JEST_LOAD_FAILURE)[0])
        self.assertEqual(self.verdict(cfg, JEST_REAL_FAILURE), ('', True))

    def test_the_profile_keys_are_read_from_main_not_the_change(self):
        self.assertIn('gate_profile', mergejob.RULE_KEYS)


class TypeScriptImports(unittest.TestCase):
    def hits(self, text, paths=('src/**',), rel='tests/acceptance/T5/greet.test.ts'):
        return gateprofile.ts_import_hits(text, rel, list(paths))

    def test_each_way_of_loading_the_task_code_is_found_with_its_line(self):
        loads = [
            "import { hello } from '../../../src/greet';",
            'import hello from "../../../src/greet.ts"',
            "const { hello } = require('../../../src/greet')",
            "const m = await import('../../../src/greet')",
            "import '../../../src/greet'",
            "const t = fs.readFileSync('src/greet.ts', 'utf8')",
        ]
        for code in loads:
            with self.subTest(code):
                (line,) = self.hits("import { test } from 'vitest';\n\n" + code + '\n')
                self.assertEqual(line, 3)

    def test_a_test_that_drives_the_product_from_outside_is_accepted(self):
        text = (
            "import { test, expect } from 'vitest';\n"
            "import { execFileSync } from 'node:child_process';\n"
            "import { helper } from '../helpers/run';\n"
        )
        self.assertEqual(self.hits(text), [])

    def test_a_path_outside_the_task_paths_is_accepted(self):
        self.assertEqual(self.hits("import { x } from '../../../lib/other';\n"), [])
        self.assertEqual(self.hits("import { x } from '../../../src/greet';\n", paths=('app/**',)), [])


class Grading(unittest.TestCase):
    """The profile in the merge job: a spec's new acceptance test in TypeScript."""

    def setUp(self):
        from test_mergejob import Project, manifest

        self.manifest = manifest
        self.Project = Project
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def graded(self, test_text, output, code=1, **rules):
        # the stand-in test tool: a test that is the kit's passing stub passes, the added test prints its output
        runner = script('case "$(cat "$1")" in *stub*) exit 0;; esac\ncat <<"EOF"\n%s\nEOF\nexit %d' % (output, code))
        cfg = dict(
            {
                'gate_profile': 'ts-vitest',
                'acceptance_test_cmd': runner + ' {path}',
                'acceptance_tests': ['tests/acceptance/**/*.test.ts'],
            },
            **rules,
        )
        p = self.Project(cfg)
        p.main_commit('code', {'src/greet.ts': 'export const hello = () => "hi";\n'})
        spec = self.manifest('T5', ['src/**'], runner + ' tests/acceptance/T5/greet.test.ts')
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/greet.test.ts': test_text}))
        return p.run()[0][0]

    def test_a_vitest_file_that_fails_to_load_is_refused_as_not_run(self):
        out = self.graded("import { test } from 'vitest';\ntest('x', () => {});\n", VITEST_LOAD_FAILURE)
        self.assertIn('did not run', out)
        self.assertIn('Failed to resolve import', out)

    def test_a_typescript_test_that_imports_from_the_tasks_paths_is_refused_with_its_line(self):
        out = self.graded(
            "import { test } from 'vitest';\nimport { hello } from '../../../src/greet';\n", VITEST_REAL_FAILURE
        )
        self.assertIn('imports or reads code under the paths of task T5', out)
        self.assertIn('line 2', out)

    def test_a_typescript_test_that_fails_by_running_is_accepted(self):
        out = self.graded("import { test } from 'vitest';\ntest('x', () => {});\n", VITEST_REAL_FAILURE)
        self.assertIn('waiting for approvals', out)


class TimeLimit(unittest.TestCase):
    def test_a_gate_slower_than_the_default_limit_is_given_the_measured_one(self):
        self.assertEqual(gateprofile.timeout_minutes({'test_timeout_minutes': 30}), 30)
        self.assertEqual(gateprofile.timeout_minutes({'test_timeout_minutes': 30, 'gate_measured_seconds': 3000}), 100)
        self.assertEqual(gateprofile.timeout_minutes({'test_timeout_minutes': 30, 'gate_measured_seconds': 60}), 30)

    def test_run_cmd_uses_it(self):
        seen = {}

        def fake_run(argv, cwd=None, env=None, timeout=None, **kw):
            seen['timeout'] = timeout
            return mock.Mock(stdout='', stderr='', returncode=0)

        cfg = dict(copy.deepcopy(CFG), gate_measured_seconds=3000, _wrapper=['env'])
        with mock.patch.object(mergejob, 'run', fake_run):
            mergejob.run_cmd('true', '/tmp', cfg, [])
        self.assertEqual(seen['timeout'], 100 * 60)

    def test_adopt_reports_the_measured_limit_from_the_slower_of_two_runs(self):
        self.assertEqual(gateprofile.measured_seconds([{'seconds': 40.0}, {'seconds': 1500.2}]), 1501)


class Services(unittest.TestCase):
    def setUp(self):
        from test_mergejob import FEATURE, Project, manifest

        self.Project, self.FEATURE, self.manifest = Project, FEATURE, manifest
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def pass_(self, files=None, change=None, **rules):
        p = self.Project(dict({'test_cmd': 'true', 'page_issue': 7}, **rules), files=files or self.FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', dict({'src/feature.txt': 'done\n'}, **(change or {})))
        p.gh.review(pr, 'bot-review', 'APPROVED')
        return p, p.run()[0][0]

    def test_servers_start_before_the_grade_and_stop_after_it(self):
        log = Path(tempfile.mkdtemp()) / 'log'
        start, stop = script('echo start >> "%s"; exec sleep 300' % log), script('echo stop >> "%s"' % log)
        p, out = self.pass_(gate_servers=['db'], _servers={'db': server(start, stop, ready='test -s "%s"' % log)})
        self.assertEqual(log.read_text().split(), ['start', 'stop'])
        self.assertIn('merged', out)

    def test_a_change_that_edits_the_start_script_does_not_get_it_run(self):
        log = Path(tempfile.mkdtemp()) / 'log'
        files = dict(self.manifest('T1', ['src/**', 'start.sh'], 'test -f src/feature.txt'))
        files['start.sh'] = 'echo main >> "%s"; exec sleep 300\n' % log
        change = {'start.sh': 'echo the-change >> "%s"\n' % log}
        p, out = self.pass_(
            files=files,
            change=change,
            gate_servers=['db'],
            _servers={'db': server('sh start.sh', ready='test -s "%s"' % log)},
        )
        self.assertEqual(log.read_text().split(), ['main'])  # the start script of main ran, not the change's

    def test_a_server_that_does_not_start_blames_no_change(self):
        stopped = Path(tempfile.mkdtemp()) / 'stopped'
        p, out = self.pass_(
            gate_servers=['db'],
            _servers={
                'db': server(
                    script('echo "no database on port 5432" >&2; exit 3'),
                    script('echo x > "%s"' % stopped),
                    ready='false',
                )
            },
        )
        self.assertIn('not run', out)
        self.assertIn('did not start', out)
        self.assertIn('no database on port 5432', out)
        status = p.gh.status_of(p.gh.open_prs()[0]['head']['sha'], 'factory/grader')
        self.assertEqual(status['state'], 'pending')
        self.assertNotIn('T1', p.landed())
        self.assertTrue(stopped.exists())  # whatever did start is stopped

    def test_a_servers_named_by_a_gate_alone_is_started_around_the_grade(self):
        log = Path(tempfile.mkdtemp()) / 'log'
        start, stop = script('echo start >> "%s"; exec sleep 300' % log), script('echo stop >> "%s"' % log)
        gate = {'name': 'tests', 'paths': ['**'], 'cmd': 'true', 'servers': ['db']}
        p, out = self.pass_(gates=[gate], _servers={'db': server(start, stop, ready='test -s "%s"' % log)})
        self.assertEqual(log.read_text().split(), ['start', 'stop'])
        self.assertIn('merged', out)

    def needs_the_server(self, tail):
        """A test command that needs the server (its flag file is there only while it is up), counts its runs and ends
        with `tail`; the server's stop removes the flag."""
        d = Path(tempfile.mkdtemp())
        flag, count = d / 'flag', d / 'count'
        recipe = server(
            script('touch "%s"; exec sleep 300' % flag), script('rm -f "%s"' % flag), ready='test -f "%s"' % flag
        )
        cmd = 'test -f "%s" || { echo "connection refused"; exit 2; }; echo x >> "%s"; %s' % (
            flag,
            count,
            tail.replace('COUNT', '"%s"' % count),
        )
        return dict(gate_servers=['db'], _servers={'db': recipe}, test_cmd=cmd)

    def test_a_second_look_has_the_servers_the_first_had_so_a_flaky_failure_is_unstable(self):
        # run 1 is the change's grade (it fails), run 2 its second look (it must find the server)
        rules = self.needs_the_server('test $(wc -l < COUNT) -ne 1')
        p, out = self.pass_(**rules)
        self.assertIn('merged', out)
        head = p.gh.open_prs()[0]['head']['sha'] if p.gh.open_prs() else None
        unstable = [s for ss in p.gh.statuses_.values() for s in ss if s.get('context') == mergejob.UNSTABLE]
        self.assertTrue(unstable and 'failed once' in unstable[0]['description'], (head, unstable))

    def test_a_suite_that_fails_twice_says_its_own_failure_and_not_that_the_server_was_missing(self):
        rules = self.needs_the_server('echo "FAIL: test_x the-assertion"; exit 1')
        p, out = self.pass_(**rules)
        said = ' '.join(s.get('description', '') for ss in p.gh.statuses_.values() for s in ss)
        self.assertIn('the-assertion', said)
        self.assertNotIn('connection refused', said)
        self.assertNotIn('merged', out)

    def test_a_garbled_recipe_is_not_run_in_words_and_blames_no_change(self):
        p, out = self.pass_(gate_servers=['db'], _servers={'db': {'start': 'true'}})
        self.assertIn('not run', out)
        self.assertIn('the test servers cannot be started', out)
        self.assertIn('it needs a ready command', out)
        self.assertNotIn('T1', p.landed())

    def test_servers_that_never_start_become_the_first_item_on_the_page_after_the_deadline(self):
        from sfk import page

        p, _ = self.pass_(gate_servers=['db'], _servers={'db': server(script('echo boom >&2; exit 3'), ready='false')})
        head = p.gh.open_prs()[0]['head']['sha']
        p.gh.statuses_[head][0]['created_at'] = '2030-01-01T09:00:00Z'
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T09:30:00Z'}):
            _, early = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T11:00:00Z'}):
            body, late = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in early['notes'] if 'servers' in x], [])  # a quiet wait, for now
        self.assertEqual(late['notes'][0].split(' (since')[0], 'the test servers do not start: db said boom')
        self.assertIn('the test servers do not start: db said boom', body)

    def test_servers_that_never_start_in_the_runners_own_gate_are_the_first_item_after_the_same_deadline(self):
        from sfk import gates, page

        p = self.Project(
            dict(
                {'test_cmd': 'true', 'page_issue': 7, 'merge_mode': 'person', 'gate_servers': ['db']},
                _servers={'db': server(script('echo boom >&2; exit 3'), ready='false')},
            ),
            files=self.FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        head = pr['head']['sha']
        f = {'pr': {'head': head}, 'active': {'head': head}, 'number': 1, 'task': 'T1', 'spec_landed': True}
        gates.run_gates(p.gh, p.cfg(), p.root, f)  # the runner's gate: "not run", pending, no attempt
        test = [s for s in p.gh.statuses_[head] if s['context'] == 'factory/test'][0]
        self.assertEqual(test['state'], 'pending')
        test['created_at'] = '2030-01-01T09:00:00Z'
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T09:30:00Z'}):
            _, early = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T11:00:00Z'}):
            _, late = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in early['notes'] if 'servers' in x], [])  # a quiet wait, for now
        self.assertEqual(late['notes'][0].split(' (since')[0], 'the test servers do not start: db said boom')

    def test_the_server_names_are_rules_from_main(self):
        self.assertIn('gate_servers', mergejob.RULE_KEYS)


if __name__ == '__main__':
    unittest.main()
