"""A test command with quotes (the natural form for sbt) is read, never a traceback. `{path}` and `{class}`
may stand inside quotes, a value with a space or a quote is still one word, and a command whose quotes are never closed
is a plain refusal of the settings, at the check and at the grade."""

import json
import os
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_gate_profiles import script

from repo_helpers import Project, manifest
from sfk import common, gateprofile, mergejob, tasks

FIXTURES = Path(__file__).resolve().parent.parent / 'profiles' / 'fixtures'


def real(name, case):
    """What the tool really printed (its first line says which tool and when), as lines."""
    return (FIXTURES / name / (case + '.txt')).read_text().split('\n', 1)[1]


def config(cmd, profile='python-unittest'):
    cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': profile}))
    return dict(cfg, acceptance_test_cmd=cmd)


class Quoting(unittest.TestCase):
    def test_a_judging_command_is_read_when_the_setting_has_quotes_round_its_placeholder(self):
        cfg = config('sbt -batch "testOnly *AcceptanceSpec -- -Dspec={path}"')
        self.assertEqual(
            mergejob.judge_runner_problem('sbt -batch "testOnly *AcceptanceSpec -- -Dspec=a/b.scala"', cfg), ''
        )
        self.assertEqual(mergejob.judge_runner_problem('rm -rf "x y"', cfg), 'rm')

    def test_a_setting_whose_quotes_are_never_closed_is_refused_not_crashed_on(self):
        cfg = config('sbt "testOnly {path}')
        self.assertEqual(mergejob.judge_runner_problem('sbt "testOnly x"', cfg), '')
        for check in (common.rule_problems, common.config_problems):  # at the settings check, for owner and job alike
            self.assertTrue(any('cannot be read as a command' in p for p in check(cfg)), check.__name__)

    def test_the_placeholders_are_one_word_in_every_kind_of_quote(self):
        cfg = dict(config('x'), _profiles=common.gate_profiles(), gate_profile='sbt')
        rel = 'src/test/scala/a b/it\'s "Spec".scala'
        for template, words in (
            ('sbt "testOnly -Dspec={path}"', ['sbt', 'testOnly -Dspec=' + rel]),
            ("sbt 'testOnly {path}'", ['sbt', 'testOnly ' + rel]),
            ('sbt testOnly {path}', ['sbt', 'testOnly', rel]),
            ('sbt "testOnly {class}" {path}', ['sbt', 'testOnly a b.it\'s "Spec"', rel]),
        ):
            got = gateprofile.test_command(dict(cfg, acceptance_test_cmd=template), rel)
            self.assertEqual(shlex.split(got), words, template)


class TheJudgingCommandIsTheWholeTemplate(unittest.TestCase):
    """With the launcher filled in, the words before the test are the tool's own options, so the judging command must be
    the setting's whole command: only {class}, {path} and {module} vary, and no word more. A task of the tool, an option
    or a second command inside a word runs code, not the tests."""

    def refusal(self, profile, accept):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': profile}))
        with tempfile.TemporaryDirectory() as work:
            for rel, text in manifest('T5', ['src/**'], accept).items():
                Path(work, rel).parent.mkdir(parents=True, exist_ok=True)
                Path(work, rel).write_text(text if isinstance(text, str) else json.dumps(text))
            return mergejob.judge_problem(work, {'target': 'T5'}, cfg, [], [])

    def test_the_tools_own_command_is_not_refused_for_its_words(self):
        sbt = 'sbt -Dsbt.color=false -Dsbt.supershell=false '
        for profile, accept in (
            ('sbt', sbt + '"testOnly ledger.ReopenSpec"'),
            ('sbt', sbt + '"api/testOnly ledger.*"'),
            ('maven', 'mvn -B -ntp -Dtest=ReopenTest test'),
            ('maven', 'mvn -B -ntp -pl api -Dtest=ReopenTest test'),
            ('gradle', 'gradle --no-daemon --console=plain --rerun-tasks :api:test --tests ReopenTest'),
        ):
            self.assertNotIn('is not the project', self.refusal(profile, accept), accept)

    def test_a_command_that_runs_code_or_adds_a_word_is_refused(self):
        sbt = 'sbt -Dsbt.color=false -Dsbt.supershell=false '
        for profile, accept in (
            ('sbt', sbt + '"runMain evil.Main"'),
            ('sbt', sbt + '"eval sys.exit(1)"'),
            ('sbt', sbt + '"; set Test / test := {}; testOnly X"'),
            ('sbt', sbt + '"testOnly X" "runMain evil.Main"'),
            ('sbt', sbt + 'testOnly run'),
            ('sbt', sbt + 'testOnly runMain'),
            ('sbt', 'sbt "testOnly X"'),
            ('maven', 'mvn -B -ntp exec:java -Dexec.mainClass=evil.Main'),
            ('maven', 'mvn -B -ntp -Dtest=X test exec:java'),
            ('gradle', 'gradle --no-daemon --console=plain --rerun-tasks test --tests X --init-script evil.gradle'),
        ):
            self.assertIn('is not the project', self.refusal(profile, accept), accept)


class Grading(unittest.TestCase):
    """Through the merge job: a quoted command grades; one that cannot be read is said, not a traceback."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def graded(self, template, accept=' -batch "run -- -Dspec=tests/acceptance/T5/test_greet.py"'):
        runner = script('cat <<"EOF"\n%s\nEOF\nexit 1' % real('python-unittest', 'failed'))
        p = Project(
            {
                'acceptance_test_cmd': template.replace('RUN', runner),
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_ran_patterns': common.DEFAULTS['acceptance_ran_patterns'],
            }
        )
        p.main_commit('code', {'src/greet.py': 'def hi():\n    return "x"\n'})
        spec = manifest('T5', ['src/**'], runner + accept)
        text = 'import unittest\n\n\nclass G(unittest.TestCase):\n    def test_hi(self):\n        self.fail("x")\n'
        p.pr('T5.s', dict(spec, **{'tests/acceptance/T5/test_greet.py': text}))
        return p.run()[0][0]

    def test_a_quoted_command_with_the_placeholder_inside_the_quotes_grades(self):
        out = self.graded(
            'RUN -batch "run -- -Dspec={path}"'
        )  # the stand-in always fails: the judge ran it and said so
        self.assertIn('the judging command (accept) of task T5 still fails when every test it should run passes', out)
        self.assertNotIn('Traceback', out)

    def test_a_command_whose_quotes_are_never_closed_is_a_refusal_of_the_settings(self):
        with self.assertRaises(common.SettingsRefused) as e:  # what the merge job says on the page, as for any bad rule
            self.graded('RUN -batch "run {path}')
        self.assertIn('acceptance_test_cmd cannot be read as a command', str(e.exception))

    def test_a_judging_command_whose_quotes_are_never_closed_is_refused_by_the_lint_not_raised(self):
        out = self.graded('RUN {path}', accept=' -batch "tests/acceptance/T5/test_greet.py')
        self.assertIn('fails task-lint', out)
        self.assertNotIn('error: ValueError', out)
        bad = manifest('T5', ['src/**'], 'x "y')['docs/tasks/T5/task.json']
        self.assertTrue(any('accept cannot be read as a command' in x for x in tasks.manifest_problems(bad)))
        good = manifest('T5', ['src/**'], 'sbt "testOnly a.B"')['docs/tasks/T5/task.json']
        self.assertEqual(tasks.manifest_problems(good), [])

    def test_run_cmd_says_why_a_judging_command_cannot_run(self):
        log = []
        code = mergejob.run_cmd('x "y', '/tmp', config('x {path}'), log, shell=False)
        self.assertEqual(code, 126)
        self.assertIn('cannot be read as a command', log[-1])
        self.assertEqual(common.command_words('sbt "testOnly a.B" -v'), ['sbt', 'testOnly a.B', '-v'])


if __name__ == '__main__':
    unittest.main()
