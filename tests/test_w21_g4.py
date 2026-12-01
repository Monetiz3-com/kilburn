"""The limit on new packages reads the JVM build files; set-up's proof of the gate (G4, below)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_attacks_h12 import a_wave
from test_gate_proof import PY_PROJECT

from fake import CFG
from sfk import gateprofile, gates, limits

POM = (
    '<project xmlns="http://maven.apache.org/POM/4.0.0"><dependencies>%s</dependencies></project>\n'
    % '<dependency><groupId>org.scalatest</groupId><artifactId>scalatest_2.13</artifactId></dependency>'
)
BUILD_PATHS = [
    'src/**',
    'build.sbt',
    'pom.xml',
    'build.gradle.kts',
    'settings.gradle.kts',
    'gradle/libs.versions.toml',
    'project/**',
]


def prove_one(root, gate, cfg):
    """(proven, why) for ONE gate: set-up's own proof of it (`gates.prove_gate`) over the project at `root`."""
    from sfk.common import DEFAULTS, merge

    one = dict(merge(DEFAULTS, cfg or {}), gates=[gate], test_cmd=gate['cmd'], gates_unproven_ok=[])
    problems = gates.prove_gate(root, one, lambda *_: None)
    return not problems, ' '.join(problems)


class JvmPackageLimit(unittest.TestCase):
    """A change that adds a library to a JVM build is seen by the wave's package limit, through the merge job."""

    def project(self, limits_=None, files=None):
        from test_mergejob import FEATURE, Project

        from repo_helpers import manifest

        files = dict(
            FEATURE,
            **{'docs/plan/wave-1.json': a_wave(limits_ or {'new_files': 5, 'new_packages': 0})},
            **(files or {}),
        )
        files.update(manifest('5', BUILD_PATHS, 'true', kind='fix'))
        self.p = Project({'test_cmd': 'true'}, files=files)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p.gh.add_issue(5, 'x\n\nWave task: wave-1/A\n', labels=('factory',), title='Card 5')

    def change(self, files):
        self.p.pr('5', dict({'src/a.py': 'x\n'}, **files))
        return self.p.run()[0][0]

    def refused(self, files, name):
        out = self.change(files)
        self.assertIn('adds 1 new outside packages (%s)' % name, out)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_library_added_to_build_sbt_is_a_new_package(self):
        self.project()
        self.refused(
            {'build.sbt': 'libraryDependencies += "org.typelevel" %% "cats-core" % "2.9.0"\n'},
            'org.typelevel:cats-core',
        )

    def test_a_library_added_to_an_sbt_file_under_project_is_a_new_package(self):
        self.project()
        self.refused(
            {'project/Dependencies.scala': 'val cats = "org.typelevel" %% "cats-core" % "2.9.0"\n'},
            'org.typelevel:cats-core',
        )

    def test_a_dependency_added_to_a_pom_is_a_new_package(self):
        self.project()
        self.refused({'pom.xml': POM}, 'org.scalatest:scalatest_2.13')

    def test_a_library_added_to_gradle_is_a_new_package(self):
        self.project()
        self.refused(
            {'build.gradle.kts': 'dependencies {\n    implementation("com.google.guava:guava:32.0")\n}\n'},
            'com.google.guava:guava',
        )

    def test_a_library_added_to_a_gradle_version_catalog_is_a_new_package(self):
        self.project()
        catalog = '[libraries]\nguava = { module = "com.google.guava:guava", version = "1" }\n'
        self.refused({'gradle/libs.versions.toml': catalog}, 'com.google.guava:guava')

    def test_a_library_that_was_already_in_the_build_is_not_new(self):
        self.project(files={'build.sbt': 'libraryDependencies += "org.typelevel" %% "cats-core" % "2.9.0"\n'})
        out = self.change({'build.sbt': 'libraryDependencies += "org.typelevel" %% "cats-core" % "2.10.0"\n'})
        self.assertIn('merged', out)

    def test_a_pom_that_is_not_xml_is_refused_never_passed(self):
        self.project()
        out = self.change({'pom.xml': '<project><dependencies>\n'})
        self.assertIn('the package limit cannot be checked', out)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_build_plugin_is_a_new_package_in_gradle_maven_and_a_catalog(self):
        shadow = 'plugins {\n    id("com.x.shadow") version "8.1"\n}\n'
        catalog = '[plugins]\nshadow = { id = "com.x.shadow", version = "8" }\n'
        plugin = '<plugin><groupId>io.x</groupId><artifactId>y</artifactId></plugin>'
        parent = '<parent><groupId>io.p</groupId><artifactId>q</artifactId></parent>'
        for files, name in (
            ({'build.gradle.kts': shadow}, 'plugin:com.x.shadow'),
            ({'gradle/libs.versions.toml': catalog}, 'plugin:com.x.shadow'),
            ({'pom.xml': '<project><build><plugins>%s</plugins></build></project>' % plugin}, 'io.x:y'),
            ({'pom.xml': '<project>%s</project>' % parent}, 'io.p:q'),
            ({'settings.gradle.kts': 'versionCatalogs { create("l") { library("x", "g:art:1") } }'}, 'g:art'),
        ):
            with self.subTest(name=name):
                self.project()
                self.refused(files, name)

    def test_a_gradle_dependency_split_over_lines_and_a_settings_catalog_library_are_seen(self):
        self.assertEqual(
            limits.names_in('build.gradle.kts', 'dependencies {\n  implementation(\n    "g:a:1"\n  )\n}'), {'g:a'}
        )
        settings = 'versionCatalogs { create("l") { library("x", "g:art:1"); library("y", "g2", "art2") } }'
        self.assertEqual(limits.names_in('settings.gradle.kts', settings), {'g:art', 'g2:art2'})

    def test_an_sbt_dependency_with_a_val_for_its_group_is_not_read_as_a_version(self):
        sbt = 'val org = "o"\nlibraryDependencies += org %% "pkg" % "1.0"\n'
        self.assertEqual(limits.names_in('build.sbt', sbt), {'org:pkg'})  # a version bump is the same name

    def test_the_names_are_read_the_same_whatever_the_build_tool_writes(self):
        gradle = "dependencies {\n  api 'a.b:c:1'\n  compile group: 'd', name: 'e'\n}"
        self.assertEqual(limits.names_in('b/build.gradle', gradle), {'a.b:c', 'd:e'})
        self.assertEqual(limits.names_in('build.sbt', 'x += "g" %%% "a" % "1" % Test'), {'g:a'})


SCALA = 'object Greeter {\n  def hi = "hi"\n}\n'
SBT = {
    'build.sbt': 'name := "app"\n',
    'src/main/scala/Greeter.scala': 'package app\n\n' + SCALA,
    'src/test/scala/GreeterSpec.scala': 'class GreeterSpec { Greeter.hi }\n',
}
# stand-ins for the build tools: the "scala build" fails when a planted fault is in a source file, as a test that
# loads the class would; one that never touches the code (`true`) is a test command that cannot catch anything
# (the planted line is `"planted " + "fault"`: the stand-in finds `planted`, prints what the JVM would at run time)
SCALA_RUNS = 'grep -rq planted src/main && { echo "java.lang.RuntimeException: planted fault"; exit 1; }; exit 0'
SCALA_RUNS_THE_CODE = "sh -c '%s'" % SCALA_RUNS
BOTH_RUN_THE_CODE = "sh -c 'python3 -m unittest discover -s tests && { %s; }'" % SCALA_RUNS
DOES_NOT_COMPILE = (
    'sh -c \'grep -rq planted src/main && { echo "error: illegal start of expression"; exit 1; }; exit 0\''
)
ONLY_PYTHON_RUNS_THE_CODE = 'python3 -m unittest discover -s tests'
SCALA_NAME = 'Scala, Java and Kotlin code'


class SetUpProvesEveryGate(unittest.TestCase):
    """G4: set-up plants a fault in JVM code too, proves each gate alone, and a mixed project is proven only when every
    gate was; a file no gate guards is said, never asked about."""

    def project(self, files, test_cmd, **more):
        d = Path(tempfile.mkdtemp())
        for name, text in files.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)
        return d, dict(CFG, test_cmd=test_cmd, test_timeout_minutes=2, **more)

    def test_a_scala_only_project_is_proved_when_its_tests_catch_a_planted_fault(self):
        d, cfg = self.project(SBT, SCALA_RUNS_THE_CODE)
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])
        self.assertEqual((d / 'src/main/scala/Greeter.scala').read_text(), 'package app\n\n' + SCALA)

    def test_a_scala_project_whose_tests_never_use_the_code_is_not_proved(self):
        d, cfg = self.project(SBT, 'true')
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('on purpose', problem)
        self.assertIn('different test command', problem)

    def two_gates(self, python_cmd, sbt_cmd, **more):
        gates_ = [
            {'name': 'python', 'paths': ['src/greet.py', 'tests/**'], 'cmd': python_cmd},
            {'name': 'sbt', 'paths': ['src/main/**', 'src/test/**', 'build.sbt'], 'cmd': sbt_cmd},
        ]
        return self.project(dict(PY_PROJECT, **SBT), 'true', gates=gates_, **more)

    def test_a_mixed_project_proved_in_python_alone_is_not_called_proved(self):
        d, cfg = self.two_gates(ONLY_PYTHON_RUNS_THE_CODE, 'true')
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('the sbt gate', problem)  # it was python's fault that was caught, never scala's
        self.assertNotIn('python gate', problem)

    def test_a_mixed_project_is_proved_when_every_gate_is(self):
        d, cfg = self.two_gates(ONLY_PYTHON_RUNS_THE_CODE, SCALA_RUNS_THE_CODE)
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])

    def test_a_gate_is_proved_only_by_a_fault_in_what_it_guards(self):
        d, cfg = self.two_gates(ONLY_PYTHON_RUNS_THE_CODE, ONLY_PYTHON_RUNS_THE_CODE)  # sbt's command only runs python
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('the sbt gate', problem)

    def test_a_package_runner_never_stands_in_for_the_command_of_a_named_gate(self):
        service = {
            'svc/pyproject.toml': '[project]\nname = "svc"\n',
            'svc/Makefile': 'test:\n\tpython3 -m unittest discover -s tests\n',
            'svc/app.py': 'def f():\n    return 1\n',
            'svc/tests/test_app.py': 'import sys\nimport unittest\nsys.path.insert(0, "svc")\nimport app\n\n\n'
            'class T(unittest.TestCase):\n    def test_f(self):\n        self.assertEqual(app.f(), 1)\n',
        }
        gates_ = [
            {'name': 'python', 'paths': ['src/greet.py', 'tests/**'], 'cmd': ONLY_PYTHON_RUNS_THE_CODE},
            {
                'name': 'svc',
                'paths': ['svc/**'],
                'cmd': 'true',
            },  # the folder's Makefile would catch a fault; this does not
        ]
        d, cfg = self.project(dict(PY_PROJECT, **service), 'true', gates=gates_)
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('the svc gate', problem)

    def test_an_unproven_gate_the_owner_accepted_by_name_is_not_a_problem(self):
        d, cfg = self.two_gates(ONLY_PYTHON_RUNS_THE_CODE, 'true', gates_unproven_ok=['sbt'])
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])

    def test_a_file_no_gate_guards_is_said_with_its_count_and_asks_nothing(self):
        gates_ = [{'name': 'python', 'paths': ['src/greet.py', 'tests/**'], 'cmd': ONLY_PYTHON_RUNS_THE_CODE}]
        d, cfg = self.project(dict(PY_PROJECT, **SBT), 'true', gates=gates_)
        self.assertEqual(
            gates.prove_gate(d, cfg, out=lambda *_: None), []
        )  # the python gate is proved; scala is not asked
        said = gates.uncovered_note(d, cfg)
        self.assertIn('1 source file is not covered by any test gate (src/main/scala/Greeter.scala)', said)

    def test_doctor_lists_every_file_no_gate_guards(self):
        from onboarding import setup

        gates_ = [{'name': 'python', 'paths': ['src/greet.py', 'tests/**'], 'cmd': ONLY_PYTHON_RUNS_THE_CODE}]
        d, cfg = self.project(dict(PY_PROJECT, **SBT), 'true', gates=gates_)
        said = []
        with (
            mock.patch.object(setup, 'check_setup', lambda *a, **k: 0),
            mock.patch.object(setup, 'timer_problems', lambda *a, **k: 0),
        ):
            setup.doctor(cfg, out=said.append, root=d)
        said = [x for x in said if not x.startswith('info    kit:')]  # doctor's line on which kit this is
        self.assertEqual(said, ['note    not covered by any test gate: src/main/scala/Greeter.scala'])

    def test_the_one_proof_of_a_single_gate_is_what_set_up_runs_for_it(self):
        d, cfg = self.two_gates(ONLY_PYTHON_RUNS_THE_CODE, 'true')
        sbt = gateprofile.gates_of(cfg)[1]
        proven, why = prove_one(d, sbt, cfg)
        self.assertFalse(proven)
        self.assertIn('on purpose', why)
        python = gateprofile.gates_of(cfg)[0]
        self.assertEqual(prove_one(d, python, cfg), (True, ''))

    def test_a_project_with_one_gate_over_everything_has_no_uncovered_file(self):
        d, cfg = self.project(dict(PY_PROJECT, **SBT), 'true')
        self.assertEqual(gates.uncovered_note(d, cfg), '')

    def test_a_planted_fault_that_does_not_compile_is_not_a_fault_caught(self):
        d, cfg = self.project(SBT, DOES_NOT_COMPILE)
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('never shows my fault', problem)

    def mixed_gate(self, cmd):
        gates_ = [{'name': 'sbt', 'paths': ['**'], 'cmd': cmd}]  # set-up scopes the sbt gate to everything in a mix
        return self.project(dict(PY_PROJECT, **SBT), 'true', gates=gates_)

    def test_a_mixed_gate_whose_command_only_compiles_is_named_unproven(self):
        d, cfg = self.mixed_gate(DOES_NOT_COMPILE)  # python and scala are broken in one run: only the compile fails
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('never shows my fault', problem)

    def test_a_mixed_gate_whose_command_shows_the_scala_fault_is_proved(self):
        d, cfg = self.mixed_gate(SCALA_RUNS_THE_CODE)
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])
        self.assertEqual((d / 'src/main/scala/Greeter.scala').read_text(), 'package app\n\n' + SCALA)

    def test_an_enum_is_not_broken_and_a_brace_in_a_comment_or_a_string_is_not_a_body(self):
        from pathlib import PurePath as P

        self.assertIsNone(gates.with_fault(P('Color.java'), 'public enum Color { RED, GREEN; }\n'))
        self.assertIsNone(gates.with_fault(P('Color.kt'), 'enum class Color { RED, GREEN }\n'))
        text = '/** see {@link Other} class X { */\nclass Real {\n  String s = "class Fake {";\n}\n'
        planted = gates.with_fault(P('Real.java'), text)
        self.assertIn('class Real { static {', planted)
        self.assertEqual(planted.count('planted'), 1)

    def test_a_scala_file_with_no_body_to_break_is_said_not_passed(self):
        files = dict(SBT, **{'src/main/scala/Greeter.scala': 'package app\n'})
        d, cfg = self.project(files, SCALA_RUNS_THE_CODE)
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('could not find a place to break', problem)

    def test_a_fault_is_planted_inside_a_class_body_in_each_jvm_language(self):
        from pathlib import PurePath as P

        java = gates.with_fault(P('A.java'), 'package a;\npublic class A {\n  int x;\n}\n')
        self.assertIn('class A { static {', java)
        self.assertTrue(java.startswith('package a;'))  # never before the package line
        kotlin = gates.with_fault(P('A.kt'), 'package a\nclass A {\n  val x = 1\n}\n')
        self.assertIn('class A { init { throw', kotlin)
        scala3 = gates.with_fault(P('A.scala'), 'package a\nobject A:\n  def x = 1\n')
        self.assertIn('object A:\n  throw new RuntimeException("planted " + "fault")\n  def x = 1', scala3)
        self.assertIsNone(gates.with_fault(P('I.java'), 'public interface I {\n  int x();\n}\n'))

    def test_jvm_test_and_build_output_folders_are_never_broken(self):
        files = dict(SBT, **{'target/scala-2.13/classes/Gen.scala': SCALA})
        names = {p.name for p in gates.source_files(self.project(files, 'true')[0])}
        self.assertEqual(names, {'Greeter.scala'})  # not the spec, not the build's own output


class TheTestsCoverOnlySomeAreas(unittest.TestCase):
    """A gate that runs only some of a project's many areas is proved when a fault in one it runs is caught,
    never refused because the first three areas happened to be ones it does not run."""

    def project(self, covered):
        d = Path(tempfile.mkdtemp())
        for n in range(5):
            (d / ('packages/p%d' % n)).mkdir(parents=True)
            (d / ('packages/p%d/package.json' % n)).write_text('{"name": "p%d"}\n' % n)
            (d / ('packages/p%d/index.js' % n)).write_text('module.exports = %d;\n' % n)
        # the tests run the packages in `covered` only: a fault in one of those fails them
        where = ' '.join('packages/p%d' % n for n in covered)
        cmd = 'sh -c \'! grep -rl "planted fault" %s\'' % where if covered else 'true'
        return d, dict(CFG, test_cmd=cmd, test_timeout_minutes=2)

    def test_a_gate_that_runs_only_the_last_two_of_five_areas_is_proved(self):
        d, cfg = self.project(covered=(3, 4))
        self.assertEqual(gates.prove_gate(d, cfg, out=lambda *_: None), [])

    def test_the_areas_the_tests_did_not_notice_are_said(self):
        d, cfg = self.project(covered=(3, 4))
        said = []
        gates.prove_gate(d, cfg, out=said.append)
        self.assertTrue(any('did not notice a fault in packages/p0, packages/p1, packages/p2' in x for x in said), said)

    def test_a_gate_that_runs_none_of_the_five_areas_is_still_not_proved(self):
        d, cfg = self.project(covered=())
        (problem,) = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('on purpose', problem)


class AcceptedUnprovenLanguage(unittest.TestCase):
    """What the owner accepted is never silent: the grade of a change that touches only that language says so, and
    the page keeps a standing line."""

    def project(self):
        from test_mergejob import FEATURE, Project

        from repo_helpers import manifest

        files = dict(FEATURE, **{'src/Greeter.scala': SCALA})
        files.update(manifest('5', ['src/**'], 'true', kind='fix'))
        gates_ = [
            {'name': 'scala', 'paths': ['src/*.scala'], 'cmd': 'true'},
            {'name': 'python', 'paths': ['src/*.py'], 'cmd': 'true'},
        ]
        rules = {'test_cmd': 'true', 'gates': gates_, 'gates_unproven_ok': ['scala'], 'page_issue': 7}
        self.p = Project(rules, files=files)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def grade_of(self, files):
        pr = self.p.pr('5', files)
        self.p.run()
        return self.p.gh.status_of(pr['head']['sha'], 'factory/grader')['description']

    def test_a_change_touching_only_the_accepted_language_says_its_tests_were_not_proven(self):
        self.project()
        self.assertIn('tests not proven to catch a fault', self.grade_of({'src/Greeter.scala': SCALA + '\n'}))

    def test_a_change_touching_another_language_says_nothing_of_the_kind(self):
        self.project()
        self.assertNotIn('not proven', self.grade_of({'src/Greeter.scala': SCALA, 'src/tool.py': 'x = 1\n'}))

    def test_the_page_keeps_a_standing_line_for_the_accepted_language(self):
        from sfk import page

        self.project()
        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('could not show that the tests of the gates named scala catch' in x for x in data['first']))


class SetUpAsksBeforeGoingOnWithAnUnprovenLanguage(unittest.TestCase):
    """The owner's yes in plain words, recorded in the settings: until then set-up stops, and says which language."""

    def run_wizard(self, answers):
        from onboarding import wizard
        from test_wizard import ANSWERS

        from fake import FakeGitHub
        from helpers import repo_with_origin

        tmp, root = repo_with_origin()
        lines = []
        code = wizard.run(
            root,
            out=lines.append,
            answers=dict(ANSWERS, project='new', **answers),
            env={},
            prove=lambda *a: [gates.unproven('scala', True, many=True)],
            gh=(FakeGitHub(), FakeGitHub()),
        )
        return code, lines, root

    def test_set_up_stops_at_an_unproven_language_and_says_which(self):
        code, lines, root = self.run_wizard({})
        self.assertNotEqual(code, 0)
        self.assertTrue(any('scala gate' in x and 'PROBLEM' in x for x in lines), lines)
        self.assertFalse((root / '.factory' / 'config.json').exists())  # nothing was kept

    def test_the_owners_yes_is_recorded_in_the_settings_and_set_up_goes_on(self):
        code, lines, root = self.run_wizard({'gates_unproven_ok': 'y'})
        self.assertEqual(code, 0, lines)
        saved = json.loads((root / '.factory' / 'config.json').read_text())
        self.assertEqual(saved['gates_unproven_ok'], ['scala'])


if __name__ == '__main__':
    unittest.main()
