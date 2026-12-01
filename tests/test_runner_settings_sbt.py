"""In a build with several modules a line that says the judged module had no test beside another module's "All tests
passed." reads as a pass, which is only wrong if the judged test was filtered out of its module. So a change to what
sbt loads by itself that could filter it out (a setting in any `*.sbt` file, in either of sbt's syntaxes, or a file of
`project/`) is refused, and a change that only adds a dependency lands."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import common, mergejob

BASE = 'scalaVersion := "2.13.14"\nlibraryDependencies += "org.scalatest" %% "scalatest" % "3.2.18" % Test\n'


def changed(old, new, f):
    """Whether the sbt profile's runner-settings check refuses a change that turns `old` into `new` at `f`."""
    cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': 'sbt'}))
    d = tempfile.mkdtemp()
    git = lambda *a: subprocess.run(['git', *a], cwd=d, check=True, capture_output=True, text=True).stdout  # noqa: E731
    git('init', '-q', '-b', 'main')
    git('config', 'user.email', 'a@b.c')
    git('config', 'user.name', 'a')
    for k, v in old.items():
        (Path(d) / k).parent.mkdir(parents=True, exist_ok=True)
        (Path(d) / k).write_text(v)
    git('add', '-A')
    git('commit', '-qm', 'x')
    sha = git('rev-parse', 'HEAD').strip()
    for k, v in new.items():
        (Path(d) / k).parent.mkdir(parents=True, exist_ok=True)
        (Path(d) / k).write_text(v)
    return mergejob.runner_settings_changed(d, sha, f, cfg)


class RunnerSettings(unittest.TestCase):
    def test_a_setting_that_could_drop_the_judged_test_is_refused_in_either_syntax(self):
        for what, line in (
            ('a testOptions filter', 'Test / testOptions += Tests.Filter(!_.contains("Acceptance"))'),
            ('the old testOptions form', 'testOptions in Test += Tests.Filter(_ => false)'),
            ('the old test task form', 'test in Test := {}'),
            ('an exclude filter of the old form', 'excludeFilter in Test := "*Acceptance*"'),
            ('a skip of the old form', 'skip in Test := true'),
            ('an exclude filter of the new form', 'Test / unmanagedSources / excludeFilter := "*Spec.scala"'),
            ('a sub-project with its own settings', 'lazy val x = project.settings(Test / test := {})'),
        ):
            with self.subTest(what):
                self.assertTrue(changed({'build.sbt': BASE}, {'build.sbt': BASE + line + '\n'}, 'build.sbt'), what)

    def test_every_sbt_file_of_the_root_and_of_a_module_counts_not_only_build_sbt(self):
        self.assertTrue(changed({'build.sbt': BASE}, {'extra.sbt': 'Test / test := {}\n'}, 'extra.sbt'))
        self.assertTrue(
            changed({'core/build.sbt': BASE}, {'core/build.sbt': BASE + 'test in Test := {}\n'}, 'core/build.sbt')
        )
        self.assertTrue(changed({'build.sbt': BASE}, {'project/Filters.scala': 'object F\n'}, 'project/Filters.scala'))

    def test_a_dependency_added_or_a_file_that_is_no_runner_setting_lands(self):
        dep = BASE + 'libraryDependencies += "org.typelevel" %% "cats-core" % "2.10.0"\n'
        self.assertFalse(changed({'build.sbt': BASE}, {'build.sbt': dep}, 'build.sbt'))
        self.assertFalse(
            changed({'build.sbt': BASE}, {'src/main/scala/A.scala': 'object A\n'}, 'src/main/scala/A.scala')
        )


class AnotherModulesPass(unittest.TestCase):
    def test_no_tests_in_the_judged_module_beside_another_modules_pass_reads_as_a_pass(self):
        cfg = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': 'sbt'}))
        lines = [
            '[info] No tests to run for core / Test / testOnly',
            '[info] ApiSpec:',
            '[info] - says hi',
            '[info] Total number of tests run: 1',
            '[info] All tests passed.',
        ]
        self.assertEqual(mergejob.verdict(lines, 0, cfg, 'api/src/test/scala/acceptance/T5/ApiSpec.scala'), 'passed')
        # nothing at all ran: not a pass
        self.assertEqual(
            mergejob.verdict(lines[:1], 0, cfg, 'api/src/test/scala/acceptance/T5/ApiSpec.scala'), 'did not run'
        )


if __name__ == '__main__':
    unittest.main()
