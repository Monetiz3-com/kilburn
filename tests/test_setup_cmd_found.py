"""Set-up finds the command that installs a project's packages in a fresh copy (what its lock files show), says it,
proves it as part of the gate's proof, and where it cannot tell puts the line in the list for whoever administers
GitHub, asking the owner nothing. Through set-up and adopt on generated projects, with the stand-in tools."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import fake_bin, repo_with_origin, sh
from sfk import gates

REAL_PROOF = gates.prove_gate  # taken before the wizard tests' stand-in replaces it


class SetUpFindsTheInstallStep(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()

    def project(self, files):
        for rel, text in files.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_text(text)
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'the project', cwd=self.root)

    def set_up(self, prove=None, **answers):
        lines = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(
                self.root,
                out=lines.append,
                answers=dict(ANSWERS, project='existing', publish='n', **answers),
                env={},
                **({'prove': prove} if prove else {}),
            )
        return json.loads((self.root / '.factory' / 'config.json').read_text()), '\n'.join(lines)

    def test_each_lock_file_names_its_own_install_step_and_set_up_says_it(self):
        for lock, want in (
            ('package-lock.json', 'npm ci'),
            ('pnpm-lock.yaml', 'pnpm install --frozen-lockfile'),
            ('yarn.lock', 'yarn install --frozen-lockfile'),
        ):
            with self.subTest(lock):
                self.setUp()
                self.project({'package.json': '{"scripts": {"test": "true"}}\n', lock: '{}\n'})
                cfg, said = self.set_up()
                self.assertEqual(cfg['grade_setup_cmd'], want)
                self.assertIn(
                    'I found that a fresh copy of your project needs its packages installed first, so I will '
                    'run %s before the tests.' % want,
                    said,
                )

    def test_a_python_project_installs_from_its_requirement_files(self):
        self.project({'requirements.txt': 'x\n', 'requirements-dev.txt': 'y\n', 'tests/test_a.py': 'import unittest\n'})
        cfg, _ = self.set_up()
        self.assertEqual(cfg['grade_setup_cmd'], 'python3 -m pip install -r requirements-dev.txt -r requirements.txt')

    def test_a_requirements_file_name_is_data_never_a_command_or_a_broken_word(self):
        import shlex

        self.project(
            {'requirements.txt': 'x\n', 'requirements dev.txt': 'y\n', 'requirements-$(touch PWNED).txt': 'z\n'}
        )
        cfg, _ = self.set_up()
        self.assertEqual(
            shlex.split(cfg['grade_setup_cmd']),
            ['python3', '-m', 'pip', 'install', '-r', 'requirements dev.txt', '-r', 'requirements-$(touch PWNED).txt']
            + ['-r', 'requirements.txt'],
        )
        import subprocess

        subprocess.run(['sh', '-c', 'echo ' + cfg['grade_setup_cmd']], cwd=self.root, check=True, capture_output=True)
        self.assertFalse((self.root / 'PWNED').exists())  # the shell ran no part of a file name

    def test_a_project_of_node_and_python_in_one_folder_installs_both(self):
        self.project(
            {'package.json': '{"scripts": {"test": "true"}}\n', 'package-lock.json': '{}\n', 'requirements.txt': 'x\n'}
        )
        cfg, _ = self.set_up()
        self.assertEqual(cfg['grade_setup_cmd'], 'npm ci && python3 -m pip install -r requirements.txt')

    def test_a_build_tool_that_fetches_by_itself_sets_nothing_and_says_what_to_give_it(self):
        self.project({'build.sbt': 'name := "x"\n'})
        cfg, said = self.set_up()
        self.assertNotIn('grade_setup_cmd', cfg)
        self.assertIn('Give the build tool a folder where it keeps what it downloads', said.split('For whoever')[-1])

    def test_where_it_cannot_tell_it_says_so_for_the_administrator_and_asks_the_owner_nothing(self):
        self.project({'pyproject.toml': '[project]\ndependencies = ["requests"]\n'})
        cfg, said = self.set_up()
        self.assertNotIn('grade_setup_cmd', cfg)
        self.assertIn(
            "Tell the factory the command that installs this project's packages", said.split('For whoever')[-1]
        )

    def test_a_project_with_nothing_to_install_gets_no_install_step(self):
        cfg, said = self.set_up()
        self.assertNotIn('grade_setup_cmd', cfg)
        self.assertNotIn('needs its packages installed', said)

    def node_project_whose_tests_need_the_install(self):
        self.project(
            {
                'package.json': '{"scripts": {"test": "test -f node_modules/ok && python3 -c \\"import app\\""}}\n',
                'package-lock.json': '{}\n',
            }
        )
        # `npm ci` brings node_modules; `npm test` runs the project's own script (the stand-in has no network)
        bins = fake_bin(
            self.tmp,
            'npm',
            'case "$1" in ci) mkdir -p node_modules && echo 1 > node_modules/ok;; '
            'test) exec sh -c "$(python3 -c \'import json;'
            'print(json.load(open("package.json"))["scripts"]["test"])\')";; '
            'esac',
        )
        return mock.patch.dict(os.environ, {'PATH': bins + ':' + os.environ['PATH']})

    def test_the_install_step_is_proved_in_a_fresh_copy_with_the_gates_proof(self):
        with self.node_project_whose_tests_need_the_install():
            cfg, said = self.set_up(prove=REAL_PROOF)
        self.assertEqual(cfg['grade_setup_cmd'], 'npm ci')
        self.assertNotIn('PROBLEM', said)  # the tests cannot start without the install, and pass with it

    def test_the_proofs_copy_holds_no_packages_installed_here_when_an_install_step_is_set(self):
        self.project(
            {
                'package.json': '{"scripts": {"test": "test -f node_modules/fresh && ! test -f node_modules/stale"}}\n',
                'package-lock.json': '{}\n',
            }
        )
        (self.root / 'node_modules').mkdir()
        (self.root / 'node_modules' / 'stale').write_text('left from an older install\n')  # not in git: only here
        bins = fake_bin(
            self.tmp,
            'npm',
            'case "$1" in ci) mkdir -p node_modules && echo 1 > node_modules/fresh;; '
            'test) exec sh -c "$(python3 -c \'import json;'
            'print(json.load(open("package.json"))["scripts"]["test"])\')";; esac',
        )
        with mock.patch.dict(os.environ, {'PATH': bins + ':' + os.environ['PATH']}):
            lines = []
            with mock.patch.object(wizard.setup, 'doctor', return_value=0):
                wizard.run(
                    self.root,
                    out=lines.append,
                    answers=dict(ANSWERS, project='existing', publish='n'),
                    env={},
                    prove=REAL_PROOF,
                )
        self.assertNotIn('Your tests fail on your project as it is', '\n'.join(lines))  # the copy was fresh
        self.assertFalse((self.root / 'node_modules' / 'fresh').exists())  # and nothing was installed into the project

    def test_without_an_install_step_the_same_project_cannot_pass_the_proof(self):
        with self.node_project_whose_tests_need_the_install():
            lines = []
            with mock.patch.object(wizard.setup, 'doctor', return_value=0):
                code = wizard.run(
                    self.root,
                    out=lines.append,
                    answers=dict(ANSWERS, project='existing', publish='n', grade_setup_cmd='-'),
                    env={},
                    prove=REAL_PROOF,
                )
        self.assertNotEqual(code, 0, lines)
        self.assertIn('Your tests fail on your project as it is', '\n'.join(lines))

    def test_adopt_runs_the_install_step_set_up_found_so_main_is_graded_in_a_fresh_copy(self):
        from sfk.common import DEFAULTS, merge

        with self.node_project_whose_tests_need_the_install():
            cfg, _ = self.set_up(prove=REAL_PROOF)
            sha = sh('git', 'rev-parse', 'HEAD', cwd=self.root).strip()
            with_it = adopt.gate(self.root, merge(DEFAULTS, cfg), sha)
            without = adopt.gate(self.root, merge(DEFAULTS, dict(cfg, grade_setup_cmd='')), sha)
        self.assertTrue(all(r['ok'] for r in with_it['runs']), with_it)
        self.assertFalse(any(r['ok'] for r in without['runs']), without)


if __name__ == '__main__':
    unittest.main()
