"""The command the kit guesses for a Gradle project's own tests carries `--rerun-tasks`, as the profile's commands do:
a second run of `gradle test` prints `> Task :test UP-TO-DATE` and runs no test, which the gate would take for a
build whose tests did not run. Maven's and sbt's guesses run their tests every time and do not change. Nothing here
runs in a real account."""

import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from readers import buildtools

from sfk import gates

MADE = []


def made(folder):
    """A folder a case made, removed when the module's cases are done."""
    MADE.append(folder)
    return Path(folder)


def tearDownModule():
    for folder in MADE:
        shutil.rmtree(folder, ignore_errors=True)


def folder(*names):
    root = made(tempfile.mkdtemp())
    for name in names:
        (root / name).write_text('')
        if name.endswith('w'):  # a wrapper is an executable file: one that cannot run is not the project's launcher
            (root / name).chmod(0o755)
    return root


class TheGuessedGradleCommandRerunsTheTests(unittest.TestCase):
    def test_a_gradle_project_with_or_without_a_wrapper_is_guessed_with_the_flag(self):
        self.assertEqual(gates.find_test_cmd(folder('build.gradle')), 'gradle test --rerun-tasks')
        self.assertEqual(gates.find_test_cmd(folder('build.gradle.kts')), 'gradle test --rerun-tasks')
        self.assertEqual(gates.find_test_cmd(folder('build.gradle', 'gradlew')), './gradlew test --rerun-tasks')

    def test_the_command_set_up_offers_for_a_gradle_folder_carries_it_too(self):
        self.assertEqual(buildtools.build_tool(folder('build.gradle'))[1], 'gradle test --rerun-tasks')

    def test_the_other_jvm_build_tools_are_guessed_as_they_were(self):
        self.assertEqual(gates.find_test_cmd(folder('pom.xml')), 'mvn -B verify')
        self.assertEqual(gates.find_test_cmd(folder('build.sbt')), 'sbt test')


if __name__ == '__main__':
    unittest.main()
