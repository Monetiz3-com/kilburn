"""The command guessed for a JVM project's own tests is one table (`readers.buildtools.JVM_TOOLS`) that the gate's guess
(`gates.find_test_cmd`) and set-up's offer (`buildtools.build_tool`) both read: they cannot differ, and a change in the
one place is a change in both. Nothing here runs in a real account."""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from readers import buildtools

from sfk import gates

FILES = {'sbt': 'build.sbt', 'maven': 'pom.xml', 'gradle': 'build.gradle'}


MADE = []


def made(folder):
    """A folder a case made, removed when the module's cases are done."""
    MADE.append(folder)
    return Path(folder)


def tearDownModule():
    for folder in MADE:
        shutil.rmtree(folder, ignore_errors=True)


def project(tool, wrapper=False):
    root = made(tempfile.mkdtemp())
    (root / FILES[tool]).write_text('')
    if wrapper:
        name = buildtools.LAUNCHERS[tool][0]
        (root / name).write_text('#!/bin/sh\n')
        (root / name).chmod(0o755)
    return root


class TheGatesGuessAndSetUpsOfferAreOne(unittest.TestCase):
    def test_for_each_tool_with_and_without_a_wrapper_the_two_say_the_same(self):
        for tool in FILES:
            for wrapper in (False, True):
                with self.subTest((tool, wrapper)):
                    root = project(tool, wrapper)
                    self.assertEqual(gates.find_test_cmd(root), buildtools.build_tool(root)[1])
                    self.assertEqual(gates.find_test_cmd(root).startswith('./'), wrapper)

    def test_the_ways_a_build_is_found_are_set_ups_own_and_each_is_pinned_here(self):
        """What the gate's guess found before it read the one table, and what it finds now: three things changed, all
        of them what set-up's offer already did (a build file other than the first four, and a launcher in bin/)."""
        sbt_only = made(tempfile.mkdtemp())
        (sbt_only / 'project').mkdir()
        (sbt_only / 'project' / 'build.properties').write_text('sbt.version=1.10.7\n')
        gradle_settings = made(tempfile.mkdtemp())
        (gradle_settings / 'settings.gradle').write_text("rootProject.name = 'x'\n")
        in_bin = project('gradle')
        (in_bin / 'bin').mkdir()
        (in_bin / 'bin' / 'gradle').write_text('#!/bin/sh\n')
        (in_bin / 'bin' / 'gradle').chmod(0o755)
        unusable = project('gradle')  # a wrapper that is not an executable file is not the project's launcher
        (unusable / 'gradlew').write_text('#!/bin/sh\n')
        for root, said in (
            (sbt_only, 'sbt test'),  # a build seen by project/build.properties alone
            (gradle_settings, 'gradle test --rerun-tasks'),  # a build seen by settings.gradle alone
            (in_bin, './bin/gradle test --rerun-tasks'),  # a launcher kept in bin/
            (unusable, 'gradle test --rerun-tasks'),
        ):
            with self.subTest(said):
                self.assertEqual(gates.find_test_cmd(root), said)
                self.assertEqual(buildtools.build_tool(root)[1], said)

    def test_a_change_of_the_table_is_a_change_of_both(self):
        root = project('gradle')
        changed = tuple((t, c + ' --info' if t == 'gradle' else c) for t, c in buildtools.JVM_TOOLS)
        with mock.patch.object(buildtools, 'JVM_TOOLS', changed):
            self.assertTrue(gates.find_test_cmd(root).endswith('--rerun-tasks --info'), gates.find_test_cmd(root))
            self.assertEqual(gates.find_test_cmd(root), buildtools.build_tool(root)[1])

    def test_a_folder_with_no_jvm_build_has_no_guess_from_it(self):
        self.assertEqual(gates.find_test_cmd(made(tempfile.mkdtemp())), '')


if __name__ == '__main__':
    unittest.main()
