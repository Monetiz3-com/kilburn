"""Set-up and doctor: the gates found in a root that holds two build tools, and every sentence that tells the owner to
set a named setting is followed by a test that does it and sees the problem go."""

import copy
import os
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

import test_wizard
from adoption import toolprofile
from onboarding import wizard
from teampack import profilesays

from fake import CFG
from sfk import common, gates

BASE = common.merge(common.DEFAULTS, copy.deepcopy(CFG))
BASE['_profiles'] = common.gate_profiles()
POM = '<project><modules>%s</modules></project>'


def tree(files):
    d = Path(tempfile.mkdtemp())
    for rel, text in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text)
    return d


class ARootOfTwoBuildToolsIsOneGate(unittest.TestCase):
    def files(self, **more):
        mods = POM % '<module>a</module><module>b</module>'
        return dict(
            {'build.sbt': 'name := "x"\n', 'pom.xml': mods, 'a/pom.xml': '<project/>', 'b/pom.xml': '<project/>'},
            **more,
        )

    def test_the_modules_of_a_parent_pom_are_not_gates_of_their_own_and_both_tools_are_said(self):
        found = wizard.find_gates(tree(self.files()))
        self.assertEqual([g['name'] for g in found], ['sbt'])  # was: sbt, maven-a, maven-b
        said = profilesays.undecided(dict(BASE, gates=found), tree(self.files()))
        self.assertEqual(said, [('sbt', ['maven', 'sbt'])])
        sentence = profilesays.sentence(*said[0])
        self.assertIn('maven, sbt', sentence)
        self.assertIn('first of them found', sentence)  # the tool it chose, and below: how to choose the other
        self.assertIn("gate's `profile`", sentence)

    def test_a_build_in_a_folder_no_build_above_declares_is_its_own_gate(self):
        found = wizard.find_gates(tree(self.files(**{'tools/pom.xml': '<project/>'})))
        self.assertEqual([g['name'] for g in found], ['sbt', 'maven-tools'])  # the control: no parent link, a gate

    def test_a_module_that_is_itself_a_parent_of_modules_keeps_its_own_modules_out_too(self):
        d = tree(
            {
                'build.sbt': 'name := "x"\n',
                'pom.xml': POM % '<module>a</module>',
                'a/pom.xml': POM % '<module>a1</module><module>a2</module>',
                'a/a1/pom.xml': '<project/>',
                'a/a2/pom.xml': '<project/>',
            }
        )
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['sbt'])  # not maven-a-a1, maven-a-a2

    def test_a_build_the_build_above_does_not_list_is_a_gate_of_its_own_of_the_same_tool_too(self):
        d = tree({'pom.xml': POM % '<module>a</module>', 'a/pom.xml': '<project/>', 'tools/gen/pom.xml': '<project/>'})
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['maven', 'maven-tools-gen'])  # not just ['maven']

    def test_npm_workspaces_are_modules_and_an_unlisted_package_is_a_gate(self):
        pkg = '{"scripts": {"test": "jest"}%s}'
        d = tree(
            {
                'package.json': pkg % ', "workspaces": ["packages/*"]',
                'packages/x/package.json': pkg % '',
                'packages/y/package.json': pkg % '',
                'tools/x/package.json': pkg % '',
            }
        )
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['npm', 'npm-tools-x'])
        d = tree(  # the other forms: {"packages": [...]} and a pnpm file
            {
                'package.json': pkg % ', "workspaces": {"packages": ["apps/*"]}',
                'apps/a/package.json': pkg % '',
                'pnpm-workspace.yaml': "packages:\n  - 'libs/*'\n",
                'libs/l/package.json': pkg % '',
            }
        )
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['npm'])

    def test_under_a_plain_build_a_nested_build_of_the_same_tool_stays_one_gate_and_is_said(self):
        pkg = '{"scripts": {"test": "jest"}}'
        d = tree({'package.json': pkg, 'docs/package.json': pkg})
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['npm'])
        self.assertEqual(wizard.unlisted_builds(d, {}), ['docs'])
        said = wizard.unlisted_sentence(['docs'])
        self.assertIn('a build of their own that the build above does not list: docs', said)
        self.assertIn("gate's `paths`", said)
        # following it: a gate of its own for that folder, and set-up has nothing left to say
        own = {'gates': [{'name': 'npm-docs', 'paths': ['docs/**'], 'cmd': 'cd docs && npm test'}]}
        self.assertEqual(wizard.unlisted_builds(d, own), [])
        deeper = {'gates': [{'name': 'x', 'paths': ['docs/sub/**'], 'cmd': 'true'}]}  # a gate for a part of the folder
        self.assertEqual(wizard.unlisted_builds(d, deeper), ['docs'])  # does not guard the build of the whole folder
        above = {'gates': [{'name': 'x', 'paths': ['**'], 'cmd': 'true'}]}  # the whole tree is the root build's own
        self.assertEqual(wizard.unlisted_builds(d, above), ['docs'])
        # and doctor says it too, until a gate guards the folder
        from onboarding import setup

        said = []
        setup.doctor(dict(copy.deepcopy(CFG), mode='practice'), out=said.append, root=d)
        self.assertTrue(any('a build of their own that the build above does not list: docs' in x for x in said), said)
        said.clear()
        setup.doctor(dict(copy.deepcopy(CFG), mode='practice', **own), out=said.append, root=d)
        self.assertFalse(any('does not list' in x for x in said), said)

    def test_gradle_includes_and_sbt_projects_are_modules_too(self):
        d = tree(
            {
                'pom.xml': '<project/>',
                'settings.gradle': "rootProject.name = 'r'\ninclude 'x', ':y:z'\n",
                'x/build.gradle': '',
                'y/z/build.gradle': '',
            }
        )
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['maven'])
        d = tree({'build.sbt': 'lazy val core = project.in(file("core"))\n', 'core/pom.xml': '<project/>'})
        self.assertEqual([g['name'] for g in wizard.find_gates(d)], ['sbt'])


class SetUpSaysWhatTheRootBuildDoesNotList(test_wizard.NineQuestions):
    """Through the real interview (only its own test below runs: the others of its class are not repeated here)."""

    def test_the_interview_says_the_folders_in_one_sentence_and_keeps_one_gate(self):
        pkg = '{"scripts": {"test": "jest"}}'
        (self.root / 'package.json').write_text(pkg)
        (self.root / 'docs').mkdir()
        (self.root / 'docs' / 'package.json').write_text(pkg)
        test_wizard.sh('git', '-C', str(self.root), 'add', '-A')
        test_wizard.sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'files')
        self.run_(dict(test_wizard.NINE, test_cmd='npm test'))
        said = ' '.join(self.lines)
        self.assertIn('a build of their own that the build above does not list: docs', said)

    def test_the_interview_says_a_root_gate_that_holds_everything_runs_on_every_change(self):
        (self.root / 'build.sbt').write_text('name := "x"\n')
        (self.root / 'py').mkdir()
        (self.root / 'py' / 'pyproject.toml').write_text('[tool.pytest.ini_options]\n')
        test_wizard.sh('git', '-C', str(self.root), 'add', '-A')
        test_wizard.sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'files')
        self.run_(dict(test_wizard.NINE, test_cmd='sbt test'))
        said = ' '.join(self.lines)
        self.assertIn('The gate sbt runs on every change. Its paths hold everything.', said)
        self.assertIn("narrow the gate's `paths` to the folders it builds", said)

    def test_an_install_step_left_empty_is_said_and_naming_it_clears_it(self):
        said = 'grade_setup_cmd (a fresh copy of the project, which is where its tests run, has none installed'
        self.run_(dict(test_wizard.NINE, grade_setup_cmd='-'))
        self.assertIn(said, ' '.join(self.lines))  # among the guards left empty, each named
        self.run_(dict(test_wizard.NINE, grade_setup_cmd='npm ci'))  # what the sentence says to do
        self.assertNotIn('grade_setup_cmd (', ' '.join(self.lines))
        self.assertEqual(self.written()['grade_setup_cmd'], 'npm ci')


for _name in dir(test_wizard.NineQuestions):
    if _name.startswith('test_') and _name not in (
        'test_the_interview_says_the_folders_in_one_sentence_and_keeps_one_gate',
        'test_the_interview_says_a_root_gate_that_holds_everything_runs_on_every_change',
        'test_an_install_step_left_empty_is_said_and_naming_it_clears_it',
    ):
        setattr(SetUpSaysWhatTheRootBuildDoesNotList, _name, None)


class EveryAdviceToSetANamedSettingClearsTheProblem(unittest.TestCase):
    """The census: each sentence of set-up or doctor that names a setting to set, and a test that sets it."""

    CENSUS = (
        "undecided: the gate's `profile`",
        'undecided: `gate_profile` in a settings file with no `gates`',
        'undecided: the sentence does not promise `gate_profile` where it is ignored (a settings file with `gates`)',
        "set-up's note for several tools: the gate's `profile`",
        "module: the gate's `module`",
        "expects: the gate's `paths`",
        "expects: the gate's `profile`",
        "launcher: the gate's `launcher`",
        'slow tests: `test_timeout_minutes`',
        'no test command: `test_cmd`',
        'unlisted nested build: a gate of its own, its folder in `paths`',
        "a root gate that holds everything: the gate's `paths`",
        'timed workflows on main nothing shows harmless: `timers_checked`',
        'no install command: `grade_setup_cmd`',
    )

    two = {'build.sbt': 'name := "x"\n', 'pom.xml': '<project/>'}
    gate = {'name': 'sbt', 'paths': ['**'], 'cmd': 'sbt test', 'setup_cmd': '', 'profile': ''}

    def test_the_census_is_fourteen_sentences(self):
        self.assertEqual(len(self.CENSUS), 14)

    def test_undecided_is_cleared_by_what_the_advice_names(self):
        d = tree(self.two)
        self.assertEqual(len(profilesays.undecided(dict(BASE, gates=[self.gate]), d)), 1)
        self.assertEqual(profilesays.undecided(dict(BASE, gates=[dict(self.gate, profile='maven')]), d), [])
        self.assertEqual(profilesays.undecided(dict(BASE, gate_profile='maven'), d), [])  # no `gates` in the settings
        said = profilesays.sentence('sbt', ['maven', 'sbt'])
        self.assertIn('a project with no `gates` names it in `gate_profile`', said)
        # with `gates`, `gate_profile` decides nothing for a gate (set-up writes it for the whole project), and the
        # sentence says the gate's own `profile` is what to name
        self.assertEqual(len(profilesays.undecided(dict(BASE, gates=[self.gate], gate_profile='maven'), d)), 1)

    def test_set_ups_note_for_several_tools_names_a_key_that_works_in_the_settings_it_wrote(self):
        d = tree(self.two)
        found = wizard.find_gates(d)
        self.assertEqual(found[0]['profile'], '')  # set-up could not tell: it writes no gate_profile for it
        cfg = dict(BASE, gates=found)
        self.assertEqual(len(profilesays.undecided(cfg, d)), 1)
        found[0]['profile'] = 'sbt'  # what the note now says to do: name it in the gate's `profile`
        self.assertEqual(profilesays.undecided(dict(BASE, gates=found), d), [])
        source = ' '.join(Path(wizard.__file__).read_text().replace("'", ' ').split())
        self.assertIn('name the right one in the gate s `profile` in the settings', source)

    def test_the_wide_gate_sentence_is_cleared_by_narrowing_its_paths(self):
        found = wizard.find_gates(
            tree({'build.sbt': 'name := "x"\n', 'py/pyproject.toml': '[tool.pytest.ini_options]\n'})
        )
        self.assertIn('The gate sbt runs on every change', profilesays.wide_sentence(found))
        found[0]['paths'] = ['src/**', 'build.sbt']  # what the sentence says to do
        self.assertFalse(profilesays.wide_sentence(found))
        self.assertFalse(profilesays.wide_sentence(found[:1]))  # one gate guards everything, as it should

    def test_the_module_sentence_is_cleared_by_module(self):
        d = tree(
            {
                'build.sbt': 'lazy val a = project.in(file("a"))\nlazy val b = project.in(file("b"))\n',
                'a/src/test/scala/x.scala': '',
                'b/src/test/scala/y.scala': '',
            }
        )
        g = dict(self.gate, profile='sbt')
        self.assertEqual(len(profilesays.unnamed_modules(dict(BASE, gates=[g]), d)), 1)
        self.assertEqual(profilesays.unnamed_modules(dict(BASE, gates=[dict(g, module='a')]), d), [])

    def test_a_profile_that_expects_a_build_file_is_cleared_by_the_gates_paths_or_its_profile(self):
        d = tree({'backend/build.sbt': 'name := "x"\n'})
        g = dict(self.gate, profile='sbt')
        said = toolprofile.assumptions(dict(BASE, gates=[g]), d)
        self.assertEqual(len(said), 1, said)
        self.assertIn('`paths`', said[0])
        self.assertIn('`profile`', said[0])
        self.assertEqual(toolprofile.assumptions(dict(BASE, gates=[dict(g, paths=['backend/**'])]), d), [])
        self.assertEqual(toolprofile.assumptions(dict(BASE, gates=[dict(g, profile='python-unittest')]), d), [])

    def test_a_wrapper_the_profile_would_pass_over_is_cleared_by_the_gates_launcher(self):
        d = tree({'build.sbt': 'name := "x"\n', 'sbtw': '#!/bin/sh\n'})
        os.chmod(d / 'sbtw', 0o755)
        g = dict(self.gate, profile='sbt')
        self.assertEqual(len(toolprofile.assumptions(dict(BASE, gates=[g]), d)), 1)
        self.assertEqual(toolprofile.assumptions(dict(BASE, gates=[dict(g, launcher='./sbtw')]), d), [])

    def test_the_sentence_for_slow_tests_is_cleared_by_test_timeout_minutes_and_for_no_command_by_test_cmd(self):
        d = tree({'src/a.py': 'x = 1\n'})
        slow = dict(self.gate, name='tests', cmd='sleep 3; true', profile='python-unittest')
        cfg = dict(BASE, gates=[slow], test_cmd='sleep 3; true', test_timeout_minutes=0.02)
        first = gates.prove_gate(d, cfg, out=lambda *_: None)
        self.assertIn('took longer than the time limit', first[0])
        self.assertIn('test_timeout_minutes', first[0])
        self.assertIn('The proof of the gate was not finished', first[0])  # and never "proved"
        self.assertIn('(the command run was `sleep 3; true`)', first[0])
        after = gates.prove_gate(d, dict(cfg, test_timeout_minutes=2), out=lambda *_: None)
        self.assertFalse([x for x in after if 'took longer than the time limit' in x])
        nothing = gates.prove_gate(d, dict(BASE, test_cmd=''), out=lambda *_: None)
        self.assertIn('There is no test command (test_cmd)', nothing[0])
        self.assertFalse(
            [x for x in gates.prove_gate(d, dict(BASE, test_cmd='true'), out=lambda *_: None) if 'no test command' in x]
        )

    def test_the_sentence_for_timed_workflows_is_cleared_by_timers_checked_and_not_by_a_name_that_is_not_there(self):
        from unittest import mock

        from adoption import cutover
        from adoption.timers import unproven

        d = tree({'.github/workflows/tidy.yml': "on:\n  schedule:\n    - cron: '0 4 * * 1'\njobs: {}\n"})
        for args in (('init', '-q', '-b', 'main'), ('add', '-A'), ('commit', '-q', '-m', 'x')):
            common.git(d, *args, check=True) if args[0] != 'commit' else common.git(
                d, '-c', 'user.name=t', '-c', 'user.email=t@t', *args, check=True
            )
        common.git(d, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
        gh = mock.Mock()
        gh.open_prs.return_value = []
        gh.workflow_runs.return_value = []
        cfg = {'main': 'main', 'old_queue_label': 'old-queue', 'old_queue_workflow': ''}
        ((name, entry),) = unproven(d, 'refs/remotes/origin/main')
        self.assertEqual(name, 'tidy.yml')
        self.assertFalse(cutover.frozen(gh, cfg, d)[0])
        self.assertFalse(cutover.frozen(gh, dict(cfg, timers_checked=['tidy.yml']), d)[0])  # a bare name is forever
        self.assertTrue(cutover.frozen(gh, dict(cfg, timers_checked=[entry]), d)[0])  # the setting, as written


if __name__ == '__main__':
    unittest.main()
