"""A gate carries its own launcher (a wrapper script of the project) and its module (a sub-project): the profile's
command puts them in the way its tool names them, the shipped profiles say in their own text what they assume, and
set-up (doctor) says in plain words when the files show the assumption does not hold."""

import os
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import toolprofile
from readers import buildtools
from test_gate_profiles import script

from repo_helpers import Project, manifest
from sfk import common, gateprofile

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'


def cfg(profile, **gate):
    gates = [dict({'name': 'jvm', 'paths': ['svc/**'], 'profile': profile, 'cmd': 'x'}, **gate)]
    return common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': profile, 'gates': gates}))


class Command(unittest.TestCase):
    def test_the_launcher_and_the_module_are_put_the_way_each_tool_names_a_module(self):
        for profile, test, words in (
            (
                'sbt',
                'svc/src/test/scala/acceptance/T5/GreetSpec.scala',
                ['./w/sbt', '-Dsbt.color=false', '-Dsbt.supershell=false', 'core/testOnly acceptance.T5.GreetSpec'],
            ),
            (
                'maven',
                'svc/src/test/java/acceptance/T5/GreetTest.java',
                ['./w/mvn', '-B', '-ntp', '-pl', 'core', '-Dtest=acceptance.T5.GreetTest', 'test'],
            ),
            (
                'gradle',
                'svc/src/test/java/acceptance/T5/GreetTest.java',
                [
                    './w/gradle',
                    '--no-daemon',
                    '--console=plain',
                    '--rerun-tasks',
                    ':core:test',
                    '--tests',
                    'acceptance.T5.GreetTest',
                ],
            ),
        ):
            got = gateprofile.test_command(cfg(profile, launcher='./w/' + words[0].split('/')[-1], module='core'), test)
            self.assertEqual(shlex.split(got), words, profile)

    def test_the_class_follows_the_source_set_the_projects_tests_are_in_not_one_the_profile_assumes(self):
        for profile, folder, ext in (('sbt', 'scala', 'Spec.scala'), ('maven', 'java', 'Test.java')):
            c = common.merge(
                common.DEFAULTS,
                common.with_gate_profile(
                    {
                        'gate_profile': profile,
                        'acceptance_tests': ['**/src/it/%s/**/*%s' % (folder, ext)],  # the project's setting
                        'gates': [{'name': 'jvm', 'paths': ['svc/**'], 'profile': profile, 'cmd': 'x'}],
                    }
                ),
            )
            got = gateprofile.test_command(c, 'svc/src/it/%s/acceptance/T5/Greet%s' % (folder, ext))
            self.assertIn('acceptance.T5.Greet%s' % ext.split('.')[0], got, profile)
            self.assertNotIn('svc.src', got, profile)  # not the whole path as a class name

    def test_without_them_the_profiles_bare_tool_is_run_and_a_multi_word_launcher_stays_its_words(self):
        bare = gateprofile.test_command(cfg('maven'), 'svc/src/test/java/acceptance/T5/GreetTest.java')
        self.assertEqual(shlex.split(bare)[:3], ['mvn', '-B', '-ntp'])
        two = gateprofile.test_command(
            cfg('sbt', launcher='bin/sbt -J-Xmx2g'), 'svc/src/test/scala/acceptance/T5/GreetSpec.scala'
        )
        self.assertEqual(shlex.split(two)[:2], ['bin/sbt', '-J-Xmx2g'])

    def test_a_launcher_or_a_module_that_could_carry_a_command_is_refused(self):
        for key, bad in (('launcher', 'sbt; rm -rf /'), ('module', 'a b'), ('module', '$(x)'), ('launcher', 5)):
            gates = [{'name': 'jvm', 'paths': ['svc/**'], 'profile': 'sbt', 'cmd': 'x', key: bad}]
            self.assertTrue(any(key in p for p in gateprofile.gate_problems({'gates': gates})), (key, bad))

    def test_the_shipped_profiles_say_what_they_assume(self):
        import json

        for name in ('sbt', 'maven', 'gradle'):
            about = json.loads((PROFILES / (name + '.json')).read_text())['about']
            self.assertIn("gate's `launcher`", about, name)
            self.assertIn("gate's `module`", about, name)
        self.assertIn('Surefire runs JUnit tests only', json.loads((PROFILES / 'maven.json').read_text())['about'])


class Grading(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def test_the_merge_job_runs_the_gates_wrapper_with_its_module_prefix(self):
        seen = Path(tempfile.mkdtemp()) / 'argv'
        wrapper = script(
            'echo "$@" >> %s\ncat <<"EOF"\n[info] Total number of tests run: 1\n'
            '[info] Tests: succeeded 0, failed 1\nEOF\nexit 1' % seen
        )
        data = common.gate_profiles()['sbt']
        rules = dict(data['settings'], gate_profile='sbt', acceptance_paths=['svc/src/test/**'])
        rules['acceptance_tests'] = ['svc/src/test/scala/acceptance/**/*Spec.scala']
        rules['gates'] = [
            {'name': 'jvm', 'paths': ['svc/**'], 'profile': 'sbt', 'cmd': 'true', 'launcher': wrapper, 'module': 'core'}
        ]
        p = Project(rules)
        test = 'svc/src/test/scala/acceptance/T5/GreetSpec.scala'
        spec = manifest('T5', ['svc/src/main/scala/**'], wrapper + ' "core/testOnly acceptance.T5.GreetSpec"')
        body = (
            'package acceptance.T5\n\nimport org.scalatest.funsuite.AnyFunSuite\nclass GreetSpec extends AnyFunSuite\n'
        )
        p.pr('T5.s', dict(spec, **{test: body}))
        p.run()
        lines = seen.read_text().splitlines()  # the judge's own command has no tool options: the test command has
        self.assertTrue([x for x in lines if '-Dsbt.color=false' in x and 'core/testOnly acceptance.T5.GreetSpec' in x])


class SetUp(unittest.TestCase):
    def check(self, files, profile='sbt', **gate):
        root = Path(tempfile.mkdtemp())
        for f in files:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text('x')
            if f.split('/')[-1] in ('sbt', 'sbtw', 'mvn', 'mvnw', 'gradle', 'gradlew'):
                (root / f).chmod(0o755)  # a launcher is an executable file
        gates = [dict({'name': 'jvm', 'paths': ['**'], 'profile': profile, 'cmd': 'x'}, **gate)]
        c = common.merge(common.DEFAULTS, common.with_gate_profile({'gate_profile': profile, 'gates': gates}))
        return toolprofile.assumptions(c, root)

    def test_a_build_with_its_file_and_no_wrapper_has_nothing_to_say(self):
        self.assertEqual(self.check(['build.sbt']), [])

    def test_no_build_file_where_the_profile_expects_one_is_said_in_plain_words(self):
        said = ' '.join(self.check(['src/Main.scala']))
        self.assertIn('expects build.sbt or project/build.properties', said)
        self.assertIn("set the gate's `paths` to the folder that holds the build", said)

    def test_a_wrapper_the_bare_launcher_passes_over_is_said_unless_the_gate_names_it(self):
        said = ' '.join(self.check(['build.sbt', 'sbt']))
        self.assertIn('has its own wrapper script (./sbt)', said)
        self.assertIn("set the gate's `launcher` to it", said)
        self.assertEqual(self.check(['build.sbt', 'sbt'], launcher='./sbt'), [])
        self.assertIn('wrapper script (./mvnw)', ' '.join(self.check(['pom.xml', 'mvnw'], 'maven')))
        self.assertIn('wrapper script (./gradlew)', ' '.join(self.check(['build.gradle', 'gradlew'], 'gradle')))

    def test_an_sbt_build_defined_under_project_alone_is_a_build(self):
        for f in ('project/build.properties', 'project/Build.scala', 'project/plugins.sbt'):
            self.assertEqual(self.check([f, 'src/Main.scala']), [], f)  # the profile expects no root build.sbt
            tmp = Path(tempfile.mkdtemp())
            (tmp / f).parent.mkdir(parents=True)
            (tmp / f).write_text('x')
            self.assertEqual(toolprofile.detect_profile(tmp), 'sbt', f)


class TheLauncherIsFoundByWhatTheRepositoryHolds(unittest.TestCase):
    def repo(self, *files):
        root = Path(tempfile.mkdtemp())
        for f in files:
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text('#!/bin/sh\n')
            (root / f).chmod(0o755)
        return root

    def test_an_executable_named_for_the_tool_at_the_root_or_under_bin_or_build(self):
        for tool, names in (('sbt', ('sbtw', 'sbt')), ('maven', ('mvnw', 'mvn')), ('gradle', ('gradlew', 'gradle'))):
            for name in names:
                for place in ('', 'bin/', 'build/'):
                    root = self.repo(place + name)
                    got = buildtools.launcher(root, tool, root)
                    self.assertEqual(got, './' + place + name, (tool, name, place))

    def test_the_projects_wrapper_comes_before_the_bare_name_and_its_own_folder_before_the_root(self):
        root = self.repo('mvn', 'mvnw', 'svc/mvnw')
        self.assertEqual(buildtools.launcher(root / 'svc', 'maven', root), './svc/mvnw')
        self.assertEqual(buildtools.launcher(root, 'maven', root), './mvnw')
        root = self.repo('mvn', 'bin/mvn')
        self.assertEqual(buildtools.launcher(root, 'maven', root), './mvn')

    def test_a_file_that_is_not_executable_or_not_named_for_the_tool_is_not_a_launcher(self):
        root = self.repo('mvnw')
        (root / 'mvnw').chmod(0o644)
        self.assertEqual(buildtools.launcher(root, 'maven', root), '')
        self.assertEqual(buildtools.launcher(self.repo('run-maven.sh', 'gradlew'), 'maven'), '')
        self.assertEqual(buildtools.launcher(self.repo(), 'maven'), '')  # nothing held: the bare name stays


if __name__ == '__main__':
    unittest.main()
