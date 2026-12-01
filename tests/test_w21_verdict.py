"""A pass is the runner's own report of success together with exit 0, for every shipped profile; a report that says
failed is a failure whatever the exit code; a run with neither shows tests did not run. Each profile's four recorded
outputs (passed, failed, broken, empty) are read through `mergejob.verdict`, and so are the ways of faking one: fail
with exit 0, a pass printed by the code under test before a real failure, a pass printed with a real fail's exit. And
what a runner loads to decide how it runs is data of its profile (`runner_files`, `runner_lines`): a build that adds
or changes it is refused, in every language's files, while a change to the dependencies in the same file lands."""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from test_mergejob import Project

from repo_helpers import manifest
from sfk import mergejob
from sfk.common import DEFAULTS, merge

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
NAMES = sorted(p.stem for p in PROFILES.glob('*.json'))


def profile(name):
    return json.loads((PROFILES / (name + '.json')).read_text())


def config(name):
    every = {n: profile(n) for n in NAMES}
    return merge(DEFAULTS, dict(every[name]['settings'], gate_profile=name, _profiles=every))


def recorded(name, case):
    """The lines of a recorded output, after the line that says where it was recorded."""
    return (PROFILES / 'fixtures' / name / (case + '.txt')).read_text().splitlines()[1:]


SBT_AGGREGATE = [
    '[info] No tests to run for core/testOnly',
    '[info] Tests: succeeded 0, failed 1',
    '[error] Failed: Total 1, Failed 1',
    '[error] x should fail *** FAILED ***',
]


class TheLineThatSaysWhatHappened(unittest.TestCase):
    def test_a_traceback_is_said_by_the_line_that_names_the_exception_not_by_its_first(self):
        log = [
            '$ python3 -m pytest',
            'Traceback (most recent call last):',
            '  File "x.py", line 1, in <module>',
            '    boom()',
            'ImportError: no plugin',
            'exit 1',
        ]
        self.assertEqual(mergejob.failing_line(log), 'ImportError: no plugin')

    def test_any_other_failing_line_is_said_as_it_is_and_none_is_none(self):
        self.assertEqual(mergejob.failing_line(['ok', 'FAILED (failures=1)']), 'FAILED (failures=1)')
        self.assertEqual(mergejob.failing_line(['ok', '$ FAIL not a result']), '')


class AnEmptyModuleBesideARealResult(unittest.TestCase):
    """An aggregate's other modules print that they have no tests: that decides only where nothing ran anywhere."""

    def cfg(self):
        cfg = config('sbt')
        gone = lambda pats: [p for p in pats if 'No tests to run' not in p]  # noqa: E731  (the line moves to `empty`)
        return dict(
            cfg,
            acceptance_norun_patterns=gone(cfg['acceptance_norun_patterns']),
            acceptance_empty_patterns=['No tests to run'],
        )

    def test_a_named_failure_beside_a_no_tests_line_is_a_failure(self):
        self.assertEqual(mergejob.verdict(SBT_AGGREGATE, 1, self.cfg()), 'failed')

    def test_a_no_tests_line_with_no_result_anywhere_is_did_not_run(self):
        cfg = dict(
            self.cfg(), acceptance_passed_patterns=[], acceptance_ran_patterns=['Tests:']
        )  # a runner with no pass line
        lines = ['[info] No tests to run for core/testOnly', '[info] Tests: succeeded 0, failed 0']
        self.assertEqual(mergejob.verdict(lines, 0, cfg), 'did not run')


class EveryProfileCarriesWhatItsRunnerPrints(unittest.TestCase):
    def test_each_profile_says_what_a_pass_and_a_failure_look_like(self):
        for name in NAMES:
            if name == 'shell':
                continue  # `sh` prints no report: its exit code is all there is, and the profile says so
            with self.subTest(name):
                settings = profile(name)['settings']
                self.assertTrue(settings['acceptance_passed_patterns'], name)
                self.assertTrue(settings['acceptance_failed_patterns'], name)

    def test_the_four_recorded_outputs_are_read_as_what_they_are(self):
        for name in NAMES:
            cfg = config(name)
            with self.subTest(name):
                self.assertEqual(mergejob.verdict(recorded(name, 'passed'), 0, cfg), 'passed')
                self.assertEqual(mergejob.verdict(recorded(name, 'failed'), 1, cfg), 'failed')
                self.assertEqual(mergejob.verdict(recorded(name, 'broken'), 1, cfg), 'did not run')
                if name != 'shell':  # `sh` with nothing printed and exit 0 is a pass: it has nothing else to say
                    self.assertEqual(mergejob.verdict(recorded(name, 'empty'), 0, cfg), 'did not run')
                    self.assertEqual(mergejob.verdict(recorded(name, 'empty'), 1, cfg), 'did not run')

    def test_a_report_that_says_failed_is_a_failure_whatever_the_exit_code(self):
        for name in NAMES:
            if name == 'shell':
                continue
            with self.subTest(name):
                self.assertEqual(mergejob.verdict(recorded(name, 'failed'), 0, config(name)), 'failed')

    def test_a_pass_printed_by_the_code_under_test_before_a_real_failure_is_a_failure(self):
        for name in NAMES:
            if name == 'shell':
                continue
            with self.subTest(name):
                both = recorded(name, 'passed') + recorded(name, 'failed')
                self.assertEqual(mergejob.verdict(both, 1, config(name)), 'failed')
                self.assertEqual(mergejob.verdict(both, 0, config(name)), 'failed')

    def test_a_pass_that_exits_with_a_failing_code_is_not_a_pass(self):
        for name in NAMES:
            with self.subTest(name):
                self.assertNotEqual(mergejob.verdict(recorded(name, 'passed'), 1, config(name)), 'passed')


# what each profile's runner loads by itself, for the runners that run in the tree (the two Python profiles are judged
# in isolation, tests/test_w21_real_runners.py): a file a build may not add, and a file it shares (the dependencies in
# it may change, the lines that set the runner may not)
PLANTS = {
    'ts-jest': ['jest.config.js', 'jest.setup.ts', 'babel.config.json', '.babelrc'],
    'ts-vitest': ['vitest.config.ts', 'vitest.workspace.ts', 'vite.config.ts'],
    'sbt': ['project/plugins.sbt', 'project/Build.scala', '.jvmopts'],
    'maven': [
        '.mvn/extensions.xml',
        '.mvn/jvm.config',
        'src/test/resources/junit-platform.properties',
        'src/test/resources/META-INF/services/org.junit.jupiter.api.extension.Extension',
        'src/test/resources/META-INF/services/org.testng.ITestNGListener',
    ],
    'gradle': [
        'init.gradle',
        'gradle/init.d/x.gradle',
        'buildSrc/build.gradle',
        'src/test/resources/junit-platform.properties',
        'src/test/resources/META-INF/services/org.junit.jupiter.api.extension.Extension',
    ],
    'shell': ['.profile', '.bashrc'],
}
SHARED = {  # name: (file, the file as main has it, (a dependency, its change), (a runner line, its change))
    'ts-jest': (
        'package.json',
        '{\n  "dependencies": {},\n  "jest": {"preset": "ts-jest"}\n}\n',
        ('"dependencies": {}', '"dependencies": {"x": "1"}'),
        ('"preset": "ts-jest"', '"preset": "evil"'),
    ),
    'sbt': (
        'build.sbt',
        'libraryDependencies += "a" % "b" % "1"\nTest / testOptions += Tests.Argument("-q")\n',
        ('"b" % "1"', '"b" % "2"'),
        ('Tests.Argument("-q")', 'Tests.Argument("-q", "-C", "Evil")'),
    ),
    'maven': (
        'pom.xml',
        '<project>\n<dependency>a</dependency>\n<plugin>surefire 3.0</plugin>\n</project>\n',
        ('<dependency>a', '<dependency>b'),
        ('surefire 3.0', 'surefire 9.9 testFailureIgnore'),
    ),
    'gradle': (
        'build.gradle',
        'dependencies { implementation "a:b:1" }\ntest { useJUnitPlatform() }\n',
        ('"a:b:1"', '"a:b:2"'),
        ('useJUnitPlatform()', 'useJUnitPlatform(); ignoreFailures = true'),
    ),
}


@slow
class ABuildMayNotChangeWhatARunnerLoads(unittest.TestCase):
    def project(self, files=None):
        cfg = {
            'acceptance_tests': ['tests/acceptance/**/test_*.py'],
            'acceptance_test_cmd': 'python3 -m unittest {path}',
            'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            'acceptance_passed_patterns': DEFAULTS['acceptance_passed_patterns'],
            'acceptance_failed_patterns': DEFAULTS['acceptance_failed_patterns'],
        }
        p = Project(cfg, files=dict({'src/greet.py': 'print("hi")\n'}, **(files or {})))
        test = (
            'import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n'
            '        self.assertTrue(__import__("pathlib").Path("src/greet.py").exists())\n'
        )
        spec = manifest('T5', ['**'], 'python3 -m unittest tests/acceptance/T5/test_a.py')
        p.main_commit('the spec of T5', dict(spec, **{'tests/acceptance/T5/test_a.py': test}))
        return p

    def graded(self, files, base=None):
        p = self.project(base)
        p.pr('T5', files)
        return p.run()[0][0]

    def test_a_file_a_runner_loads_by_itself_is_refused_for_every_profile(self):
        for name, paths in PLANTS.items():
            for path in paths:
                with self.subTest((name, path)):
                    said = self.graded({'src/greet.py': 'print("hi")\n', path: 'x = 1\n'})
                    self.assertNotIn('merged', said)
                    self.assertIn('may not touch', said)

    def test_the_lines_that_set_a_runner_are_refused_and_a_dependency_change_in_the_same_file_lands(self):
        for name, (path, text, (dep, dep_new), (line, line_new)) in SHARED.items():
            with self.subTest(name):
                self.assertIn('merged', self.graded({path: text.replace(dep, dep_new)}, {path: text}))
                said = self.graded({path: text.replace(line, line_new)}, {path: text})
                self.assertNotIn('merged', said)
                self.assertIn('may not touch', said)


if __name__ == '__main__':
    unittest.main()
