"""Text read from a project's files that is put into a command (a build file is text an agent or a stranger's pull
request can write): an sbt sub-project id, a launcher path and a gate's module are held to the narrow shape each really
has, at the one place where it enters a command (`gateprofile.shape_problem`); what does not fit is never proposed by
set-up, never run by the grade, and the words say why. Through set-up, the real rule check and the command the grade
builds."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from planning import idpattern
from readers import buildtools
from test_w21_g6 import SetUpFindsTheGates, gate

from repo_helpers import Project, write
from sfk import gateprofile
from sfk.common import FactoryError, SettingsRefused

BAD_IDS = ('x;y', '$(touch /tmp/x)', 'a b', "a'b", 'a"b', '-Dx', '--evil', 'a`b`', 'a|b', 'a&b', 'a>b', 'a\nb', '..')
BAD_PATHS = ('-x/sbt', '../sbt', 'a/../sbt', 'sbt; rm -rf /', '$(x)', 'a\nb', "x'y")


def build(name):
    return 'Project("%s", file("m0"))\n' % name


class SetUpNeverProposesWhatCouldCarryACommand(unittest.TestCase):
    setUp = SetUpFindsTheGates.setUp
    run_wizard = SetUpFindsTheGates.run_wizard

    def test_a_sub_project_id_with_shell_text_is_not_proposed_as_the_gates_module_and_is_said(self):
        for bad in ('x;y', '$(touch /tmp/x)', 'a b', '-Dx'):
            self.setUp()  # a fresh repository for each
            files = {'build.sbt': build(bad), 'm0/src/test/scala/A.scala': 'class A\n'}
            cfg, said = self.run_wizard(files, test_cmd='sbt test')
            self.assertEqual([g.get('module') for g in cfg.get('gates', [])], [], repr(bad))  # never proposed
            words = ' '.join(said)
            self.assertIn('is not the shape of an sbt project id', words, repr(bad))
            self.assertIn('letters, digits, dash, underscore and dot', words)

    def test_a_well_formed_id_is_still_the_module(self):
        files = {'build.sbt': build('api-core_2.v1'), 'm0/src/test/scala/A.scala': 'class A\n'}
        cfg, said = self.run_wizard(files, test_cmd='sbt test')
        self.assertEqual(cfg['gates'][0]['module'], 'api-core_2.v1')
        self.assertNotIn('shape of an sbt project id', ' '.join(said))

    def test_a_build_with_no_sub_project_in_the_files_read_and_no_tests_of_its_own_is_said_not_left_silent(self):
        cfg, said = self.run_wizard(
            {'build.sbt': 'name := "a"\n', 'src/main/scala/A.scala': 'class A\n'}, test_cmd='sbt test'
        )
        self.assertIn('Sub-projects may be declared where I do not read', ' '.join(said))
        self.setUp()
        files = {'build.sbt': 'name := "a"\n', 'src/test/scala/A.scala': 'class A\n'}
        self.assertNotIn('Sub-projects may be declared', ' '.join(self.run_wizard(files, test_cmd='sbt test')[1]))

    def test_a_launcher_path_with_shell_text_is_not_proposed(self):
        for folder in ('x;y', '$(x)', 'a b', "a'b"):
            self.setUp()
            write(self.root, {folder + '/build.sbt': 'name := "a"\n', folder + '/sbt': '#!/bin/sh\n'})
            (self.root / folder / 'sbt').chmod(0o755)
            self.assertEqual(buildtools.launcher(self.root / folder, 'sbt', self.root), '', folder)

    def test_a_launcher_that_is_a_plain_path_in_the_repository_is_still_proposed(self):
        write(self.root, {'api/bin/sbt': '#!/bin/sh\n', 'api/build.sbt': 'name := "a"\n'})
        (self.root / 'api/bin/sbt').chmod(0o755)
        self.assertEqual(buildtools.launcher(self.root / 'api', 'sbt', self.root), './api/bin/sbt')


class TheGradeRefusesWhatCouldCarryACommand(unittest.TestCase):
    def refused(self, **more):
        p = Project({'gates': [gate('jvm', ['svc/**'], **more)]}, files={'svc/x.py': 'x = 1\n'})
        with self.assertRaises(SettingsRefused) as e:
            idpattern.kept(p.cfg)()  # reading the settings sets the plan's id pattern: put back
        return str(e.exception)

    def test_a_module_written_by_hand_with_shell_text_or_a_leading_dash_is_refused_by_the_rule_check(self):
        for bad in BAD_IDS + ('a/../b', '-pl'):
            self.assertIn('module may hold', self.refused(module=bad), repr(bad))

    def test_a_launcher_written_by_hand_that_is_not_a_path_in_the_repository_is_refused(self):
        for bad in BAD_PATHS:
            self.assertIn('launcher may hold', self.refused(launcher=bad), repr(bad))

    def test_the_shapes_that_are_real_are_not_refused(self):
        for ok in ({'module': 'api'}, {'module': 'svc/core'}, {'launcher': './mvnw'}, {'launcher': 'bin/sbt -J-Xmx2g'}):
            idpattern.kept(Project({'gates': [gate('jvm', ['svc/**'], **ok)]}, files={'svc/x.py': 'x = 1\n'}).cfg)()

    def test_the_command_is_never_built_from_a_word_that_does_not_fit_even_past_the_rule_check(self):
        for key, bad in (('module', 'x;y'), ('launcher', '-x'), ('module', '-pl')):
            cfg = {
                'gate_profile': 'sbt',
                'acceptance_test_cmd': '{launcher} {module} testOnly {class}',
                'gates': [{'name': 'j', 'paths': ['**'], 'cmd': 'true', key: bad}],
            }
            with self.assertRaises(FactoryError) as e:
                gateprofile.test_command(gateprofile_cfg(cfg), 'src/test/scala/A.scala')
            self.assertIn('%s may hold' % key, str(e.exception))


def gateprofile_cfg(cfg):
    from sfk import common

    return common.merge(common.DEFAULTS, common.with_gate_profile(cfg))


if __name__ == '__main__':
    unittest.main()
