"""A JVM project through set-up and doctor, on projects generated in a folder: where two build tools are present the
profile is not guessed (said in plain words, the gate not turned on unproven), a launcher is found by what the
repository holds, and an sbt build that lives under project/ alone is a build."""

import copy
import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup, wizard
from readers import buildtools
from teampack import profilesays
from test_w21_a9 import folder
from test_w21_g6 import ANSWERS, SetUpFindsTheGates

from fake import CFG
from helpers import trusted
from repo_helpers import write
from sfk import common


def common_cfg(cfg):
    return common.merge(common.DEFAULTS, common.with_gate_profile(cfg))


TWO = {'pom.xml': '<project/>\n', 'build.sbt': 'name := "x"\n'}


class TwoToolsInOneFolder(unittest.TestCase):
    setUp = SetUpFindsTheGates.setUp

    def run_setup(self, files, **answers):
        write(self.root, files)
        said = []
        code = wizard.run(self.root, out=said.append, answers=dict(ANSWERS, **answers), env={})
        path = self.root / '.factory' / 'config.json'
        return code, (json.loads(path.read_text()) if path.is_file() else {}), ' '.join(said)

    def test_set_up_says_it_cannot_tell_and_does_not_turn_the_gate_on_unproven(self):
        code, cfg, said = self.run_setup(TWO)
        self.assertNotEqual(code, 0, said)  # the one gate was not proven: nothing is kept until it is named or accepted
        self.assertIn('The files of the tests gate show 2 test tools (maven, sbt)', said)
        self.assertIn('so I cannot tell which one runs its acceptance tests', said)
        self.assertIn("Name the right profile in the gate's `profile`", said)
        self.assertNotIn('gate_profile', cfg)  # and none is guessed

    def test_the_owner_may_accept_it_knowing_so_and_it_is_recorded(self):
        code, cfg, said = self.run_setup(TWO, gates_unproven_ok='y')
        self.assertEqual(code, 0, said)
        self.assertEqual(cfg['gates_unproven_ok'], ['tests'])
        self.assertNotIn('gate_profile', cfg)

    def test_an_accepted_gate_is_gone_when_a_later_proof_passes_and_the_change_is_said(self):
        code, cfg, said = self.run_setup(TWO, gates_unproven_ok='y')
        self.assertEqual(cfg['gates_unproven_ok'], ['tests'])
        (self.root / 'build.sbt').unlink()  # one tool now: the profile is decided, and the proof passes
        lines = []
        code = wizard.run(self.root, out=lines.append, answers=dict(ANSWERS), env={}, prove=lambda *a: [])
        said = ' '.join(lines)
        path = self.root / '.factory' / 'config.json'
        self.assertEqual(code, 0, said)
        self.assertEqual(json.loads(path.read_text()).get('gates_unproven_ok', []), [])
        self.assertIn(
            "gates_unproven_ok: found ['tests'], now the default", said
        )  # and set-up says so, before it writes

    def test_a_named_profile_is_not_asked_about(self):
        write(self.root, {'.factory/config.json': trusted(self.root, {'gate_profile': 'maven'})})
        code, cfg, said = self.run_setup(TWO)
        self.assertEqual(code, 0, said)
        self.assertEqual(cfg['gate_profile'], 'maven')
        self.assertNotIn('cannot tell which one runs', said)


class DoctorSaysIt(unittest.TestCase):
    def doctor(self, files, **more):
        root = folder(files)
        said = []
        with mock.patch.object(setup.shutil, 'which', return_value='/bin/gh'), mock.patch.object(setup, 'GitHub') as gh:
            gh.return_value.login.return_value = 'x'
            setup.doctor(dict(copy.deepcopy(CFG), **more), said.append, root=root)
        return [x for x in said if 'test tools' in x]

    def test_two_tools_and_no_profile_is_said_in_plain_words(self):
        got = self.doctor(TWO)
        self.assertEqual(len(got), 1, got)
        self.assertIn('The files of the tests gate show 2 test tools (maven, sbt)', got[0])

    def test_a_profile_the_owner_named_or_a_gate_of_its_own_says_nothing(self):
        self.assertEqual(self.doctor(TWO, gate_profile='sbt'), [])
        gates = [{'name': 'jvm', 'paths': ['**'], 'cmd': 'true', 'profile': 'maven'}]
        self.assertEqual(self.doctor(TWO, gates=gates), [])
        self.assertEqual(self.doctor({'pom.xml': '<project/>\n'}), [])  # one tool is told, not asked


class TheGateIsProposedFromWhatTheRepositoryHolds(unittest.TestCase):
    setUp = SetUpFindsTheGates.setUp
    run_wizard = SetUpFindsTheGates.run_wizard

    def launcher(self, name, body='#!/bin/sh\n'):
        return {name: body}

    def make_executable(self, *names):
        for n in names:
            (self.root / n).chmod(0o755)

    def test_a_project_of_one_tool_with_an_executable_wrapper_has_one_gate_that_carries_it(self):
        write(self.root, {'pom.xml': '<project/>\n', 'mvnw': '#!/bin/sh\n'})
        self.make_executable('mvnw')
        cfg, _ = self.run_wizard({})
        self.assertEqual(
            [(g['name'], g['launcher'], g['cmd']) for g in cfg['gates']], [('maven', './mvnw', './mvnw -B verify')]
        )
        self.assertEqual(cfg['test_cmd'], './mvnw -B verify')

    def test_a_launcher_under_bin_or_build_of_a_gates_own_folder_is_that_gates(self):
        write(
            self.root,
            {'api/build.sbt': 'name := "a"\n', 'api/bin/sbt': '#!/bin/sh\n', 'legacy/pom.xml': '<project/>\n'},
        )
        self.make_executable('api/bin/sbt')
        cfg, _ = self.run_wizard({})
        gates = {g['name']: g for g in cfg['gates']}
        self.assertEqual(gates['sbt-api']['launcher'], './api/bin/sbt')
        self.assertEqual(gates['sbt-api']['cmd'], 'cd api && ./bin/sbt test')  # from the build's own folder
        self.assertNotIn('launcher', gates['maven-legacy'])  # nothing held: the bare `mvn`
        self.assertEqual(gates['maven-legacy']['cmd'], 'cd legacy && mvn -B verify')

    def test_a_file_that_is_not_executable_is_not_a_launcher(self):
        write(self.root, {'pom.xml': '<project/>\n', 'mvnw': '#!/bin/sh\n'})  # no executable bit
        cfg, _ = self.run_wizard({})
        self.assertEqual((cfg['gates'], cfg['test_cmd']), ([], 'mvn -B verify'))

    def test_an_sbt_build_that_lives_under_project_alone_gets_its_gate_and_the_sbt_profile(self):
        write(self.root, {'project/build.properties': 'sbt.version=1.10.7\n', 'project/Build.scala': 'object B\n'})
        cfg, said = self.run_wizard({})
        self.assertEqual(cfg['gate_profile'], 'sbt')
        self.assertEqual(cfg['test_cmd'], 'sbt test')
        self.assertNotIn('could not tell', said)


BUILD = (
    'lazy val root = (project in file(".")).aggregate(core, api)\n'
    'lazy val core = project\n'
    'lazy val api = (project in file("modules/api")).dependsOn(core)\n'
)


class TheModuleIsProposedFromTheBuild(unittest.TestCase):
    setUp = SetUpFindsTheGates.setUp
    run_wizard = SetUpFindsTheGates.run_wizard

    def test_the_one_sub_project_that_holds_the_tests_is_the_gates_module(self):
        files = {
            'build.sbt': BUILD,
            'modules/api/src/test/scala/ApiSpec.scala': 'class ApiSpec\n',
            'core/src/main/scala/C.scala': '',
        }
        cfg, _ = self.run_wizard(files, test_cmd='sbt test')
        self.assertEqual(cfg['gates'][0]['module'] if cfg['gates'] else None, 'api')

    def test_where_several_hold_tests_none_is_chosen_and_doctor_says_which(self):
        files = {
            'build.sbt': BUILD,
            'modules/api/src/test/scala/ApiSpec.scala': 'class ApiSpec\n',
            'core/src/test/scala/CoreSpec.scala': 'class CoreSpec\n',
        }
        root = folder(files)
        cfg = dict(copy.deepcopy(CFG), gate_profile='sbt')
        got = profilesays.unnamed_modules(common_cfg(cfg), root)
        self.assertEqual(got, [('tests', ['core', 'api'])])
        self.assertIn(
            'has tests in 2 sub-projects (core, api), and the gate names none', profilesays.module_sentence(*got[0])
        )
        said = []
        with mock.patch.object(setup.shutil, 'which', return_value='/bin/gh'), mock.patch.object(setup, 'GitHub') as gh:
            gh.return_value.login.return_value = 'x'
            setup.doctor(cfg, said.append, root=root)
        self.assertEqual(len([x for x in said if 'sub-projects' in x]), 1, said)
        gates = [{'name': 'jvm', 'paths': ['**'], 'cmd': 'true', 'profile': 'sbt', 'module': 'api'}]
        self.assertEqual(
            profilesays.unnamed_modules(common_cfg(dict(cfg, gates=gates)), root), []
        )  # named: nothing to say

    def test_a_build_whose_own_folder_holds_the_tests_or_with_no_sub_project_has_no_module(self):
        for files in (
            {
                'build.sbt': BUILD,
                'src/test/scala/RootSpec.scala': 'class RootSpec\n',
                'core/src/test/scala/C.scala': '',
            },
            {'build.sbt': 'name := "x"\n', 'src/test/scala/XSpec.scala': 'class XSpec\n'},
        ):
            self.assertEqual(buildtools.sbt_modules(folder(files)), ('', []))


class TheSbtReaderGivesEachSubProjectsIdAndFolder(unittest.TestCase):
    def test_the_forms_of_a_sub_project(self):
        from readers import sbt

        text = (
            'lazy val root = (project in file(".")).aggregate(core)\n'
            'lazy val core = project\n'
            'lazy val api = (project in file("modules/api")).dependsOn(core)\n'
            'lazy val web = project.in(file("ui"))\n'
            'val tools = Project("tools", file("./tools"))\n'
        )
        self.assertEqual(
            sbt.projects(text), [('core', 'core'), ('api', 'modules/api'), ('web', 'ui'), ('tools', 'tools')]
        )
        self.assertEqual(sbt.projects('Project.in(file("x/y"))\n'), [('y', 'x/y')])  # no val names it: the folder's
        self.assertEqual(sbt.projects('Project("web", file("ui"))\n'), [('web', 'ui')])  # no val: the quoted id
        self.assertEqual(sbt.modules(text), ['core', 'modules/api', 'ui', 'tools'])  # modules are their folders


if __name__ == '__main__':
    unittest.main()
