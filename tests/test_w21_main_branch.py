"""A project whose branch is `master` and whose settings leave `main` at its default: the commands that read main say,
in one place and in plain words, that the branch the settings name does not exist (and which one does), and set-up finds
the project's own default branch and writes it. Through the command line (`plan check`) and set-up's own entry."""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_setup_finish import CLOUD, run
from test_w17_limits import run as command

from fake import FakeGitHub
from helpers import repo_with_origin, sh


class MasterGitHub(FakeGitHub):
    def branch_sha(self, name):
        return 'b' * 40 if name == 'master' else super().branch_sha(name)


def into_master(root):
    """The project and its origin both call their one branch `master`, as a clone of such a project does."""
    origin, project = Path(root).parent / 'origin.git', str(root)
    sh('git', '-C', str(origin), 'branch', '-m', 'main', 'master')
    sh('git', '-C', str(origin), 'symbolic-ref', 'HEAD', 'refs/heads/master')
    sh('git', '-C', project, 'branch', '-m', 'master')
    sh('git', '-C', project, 'update-ref', '-d', 'refs/remotes/origin/main')
    sh('git', '-C', project, 'fetch', '-q', 'origin')
    sh('git', '-C', project, 'remote', 'set-head', 'origin', '-a')


class AMasterProject(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        into_master(self.root)

    def settings(self, **extra):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'config.json').write_text(
            json.dumps(dict({'repo': 'acme/widgets', 'project': 'existing'}, **extra))
        )

    def test_the_plan_check_names_the_missing_branch_and_the_real_one_and_the_setting(self):
        self.settings()
        code, said = command(self.root, 'plan', 'check')
        self.assertNotEqual(code, 0)
        self.assertIn('no branch of that name', said)
        self.assertIn('"main"', said)
        self.assertIn('"master"', said)
        self.assertIn('Run set-up again', said)  # the owner is never told to edit a file
        self.assertNotIn('map could not be built', said)  # not the map's fault, and no longer said to be

    def test_doctor_protect_and_status_name_it_too_and_doctor_still_lists_the_rest(self):
        self.settings()
        for cmd in ('doctor', 'protect', 'status'):
            code, said = command(self.root, cmd)
            self.assertNotEqual(code, 0, cmd)
            self.assertIn('no branch of that name', said, cmd)
        self.assertGreater(command(self.root, 'doctor')[1].count('PROBLEM'), 1)  # its own problems are still said

    def test_with_the_setting_right_the_command_goes_on_and_says_nothing_of_it(self):
        self.settings(main='master')
        said = command(self.root, 'plan', 'check')[1]
        self.assertNotIn('no branch of that name', said)

    def test_a_repository_with_no_origin_is_left_alone(self):
        sh('git', '-C', str(self.root), 'remote', 'remove', 'origin')
        self.settings()
        self.assertNotIn('no branch of that name', command(self.root, 'plan', 'check')[1])

    def test_set_up_finds_the_default_branch_itself_and_writes_it(self):
        code, gh, builder, lines = run(self.root, CLOUD, gh=MasterGitHub(), builder=MasterGitHub())
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertEqual(json.loads((self.root / '.factory' / 'config.json').read_text()).get('main'), 'master')
        self.assertTrue(any('Your main branch is master' in line for line in lines))


class AMainProject(unittest.TestCase):
    def test_set_up_writes_no_main_setting_when_the_branch_is_the_kits_own_default(self):
        tmp, root = repo_with_origin()
        sh('git', '-C', str(root), 'remote', 'set-head', 'origin', '-a')
        code, gh, builder, lines = run(root, CLOUD)
        self.assertEqual(code, 0, '\n'.join(lines))
        self.assertNotIn('main', json.loads((root / '.factory' / 'config.json').read_text()))


if __name__ == '__main__':
    unittest.main()
