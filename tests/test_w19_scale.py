"""The gate of a large workspace is judged in a project that can run, and the proof that the
tests catch a fault plants it in one area. The projects here are small in bytes: many tiny files."""

import copy
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan
from adoption import adopt

from fake import CFG
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import gates, plan


def workspace(root, packages=('a', 'b', 'c')):
    """A workspace of several packages, each with a source file and a test, that need installed packages to run."""
    files = {}
    for p in packages:
        files['packages/%s/package.json' % p] = '{"name": "%s", "scripts": {"test": "sh test.sh"}}\n' % p
        files['packages/%s/src/index.js' % p] = 'module.exports = 1;\n'
        files['packages/%s/test.sh' % p] = 'test -f node_modules/dep/ok\n'
    files['test-all.sh'] = 'for p in a b c; do (cd packages/$p && sh test.sh) || exit 1; done\n'
    files['package.json'] = '{"name": "root", "workspaces": ["packages/*"]}\n'
    write(root, files)
    commit_all(root, 'a workspace')
    git_(root, 'push', '-q', 'origin', 'HEAD:main')
    return git_(root, 'rev-parse', 'HEAD')


INSTALL = 'for p in a b c; do mkdir -p packages/$p/node_modules/dep; touch packages/$p/node_modules/dep/ok; done'
TESTS = 'sh test-all.sh'


class TheGateIsJudgedInAProjectThatCanRun(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.sha = workspace(self.root)
        self.cfg = copy.deepcopy(CFG)
        self.cfg.update(main='main', test_cmd=TESTS)

    def test_c2_adoption_runs_the_set_up_command_first_so_a_healthy_workspace_is_green(self):
        green = adopt.gate(self.root, dict(self.cfg, grade_setup_cmd=INSTALL), self.sha)
        self.assertEqual([r['ok'] for r in green['runs']], [True, True], green)

    def test_c2_without_the_set_up_command_the_same_workspace_is_red(self):
        red = adopt.gate(self.root, self.cfg, self.sha)
        self.assertEqual([r['ok'] for r in red['runs']], [False, False], red)  # the packages are not installed


class TheProofPlantsItsFaultInOneArea(unittest.TestCase):
    def project(self, log):
        """Three packages that need installed packages (untracked, inside each package); every run of a package's tests
        writes how many files it found with the planted fault, so the test sees where the fault went."""
        tmp, root = repo_with_origin()
        files = {'test-all.sh': 'rc=0\nfor p in a b c; do (cd packages/$p && sh test.sh) || rc=1; done\nexit $rc\n'}
        for p in 'abc':
            files['packages/%s/package.json' % p] = '{"name": "%s"}\n' % p
            files['packages/%s/src/index.js' % p] = 'module.exports = 1;\n'
            files['packages/%s/src/more.js' % p] = 'module.exports = 2;\n'
            files['packages/%s/test.sh' % p] = (
                'echo "$(grep -rl "planted fault" src | wc -l) %s" >> %s\n'
                'test -f node_modules/dep/ok && ! grep -rq "planted fault" src\n' % (p, log)
            )
        write(root, files)
        (root / 'app.py').unlink()  # the shared fixture's one Python file: this project has JavaScript only
        commit_all(root, 'a workspace')
        for p in 'abc':  # installed, and not in git
            write(root, {'packages/%s/node_modules/dep/ok' % p: ''})
        return root

    def test_c2_the_proof_finds_the_inner_packages_and_plants_in_one_area_only(self):
        log = Path(tempfile.mkdtemp()) / 'planted.log'
        root = self.project(log)
        cfg = dict(copy.deepcopy(CFG), test_cmd='sh test-all.sh', test_timeout_minutes=2)
        self.assertEqual(gates.prove_gate(root, cfg, out=lambda *_: None), [])
        seen = [ln.split() for ln in log.read_text().splitlines()]
        planted = {pkg: int(n) for n, pkg in seen if int(n)}
        self.assertEqual(set(planted), {'a'}, seen)  # the first package with tests, no other
        self.assertEqual(
            max(int(n) for n, pkg in seen if pkg == 'a'), 2
        )  # both files in the first run, then each alone


class AnAreasOwnRunnerMustPassAsItIsBeforeItJudgesAFault(unittest.TestCase):
    def test_c2_npms_default_test_script_never_proves_a_gate(self):
        import os
        from unittest import mock

        bin_dir = Path(tempfile.mkdtemp())
        (bin_dir / 'npm').write_text(
            '#!/bin/sh\necho "Error: no test specified"\nexit 1\n'
        )  # npm's default test script
        (bin_dir / 'npm').chmod(0o755)
        tmp, root = repo_with_origin()
        write(
            root,
            {
                'package.json': '{"workspaces": ["packages/*"]}\n',
                'packages/a/package.json': '{"name": "a", "scripts": {"test": "echo no test && exit 1"}}\n',
                'packages/a/index.js': 'module.exports = 1;\n',
            },
        )
        (root / 'app.py').unlink()  # JavaScript only: the shared fixture's Python file is not this project's
        commit_all(root, 'a workspace whose package has the default test script')
        cfg = dict(copy.deepcopy(CFG), test_cmd='true', test_timeout_minutes=2)  # the project's gate touches no code
        with mock.patch.dict(os.environ, {'PATH': str(bin_dir) + os.pathsep + os.environ['PATH']}):
            said = gates.prove_gate(root, cfg, out=lambda *_: None)
        self.assertEqual(len(said), 1, said)
        self.assertIn('still pass', said[0])


class SetUpRecognisesAWorkspace(unittest.TestCase):
    def found(self, files):
        from sfk.gates import find_test_cmd

        tmp = Path(tempfile.mkdtemp())
        write(tmp, files)
        return find_test_cmd(tmp)

    def test_c2_a_workspace_gets_its_own_runner_and_a_plain_project_keeps_its_own(self):
        self.assertEqual(self.found({'pnpm-workspace.yaml': 'packages:\n  - packages/*\n'}), 'pnpm -r test')
        self.assertEqual(
            self.found({'package.json': '{"workspaces": ["packages/*"]}'}), 'npm test --workspaces --if-present'
        )
        self.assertEqual(self.found({'Cargo.toml': '[workspace]\nmembers = ["a"]\n'}), 'cargo test --workspace')
        self.assertEqual(
            self.found({'package.json': '{"scripts": {"test": "jest"}, "workspaces": ["p/*"]}'}), 'npm test'
        )
        self.assertEqual(self.found({'Cargo.toml': '[package]\nname = "x"\n'}), 'cargo test')


class ThePlanNamesItsArea(unittest.TestCase):
    def problems(self, area, paths):
        import json

        wave = json.loads(test_plan.wave([test_plan.task('A', paths=paths), test_plan.task('B', ['R-2'], paths=paths)]))
        if area is not None:
            wave['area'] = area
        text = json.dumps(wave, indent=2) + '\n'
        return plan.check(test_plan.plan_dir(**{'docs/plan/wave-1.json': text}))

    def test_c6_a_plan_that_names_its_area_is_accepted_when_every_task_is_inside_it(self):
        self.assertEqual(self.problems('packages/billing', ['packages/billing/src/']), [])
        self.assertEqual(self.problems(None, ['src/']), [])  # a plan with no area is as before

    def test_c6_an_area_that_leaves_the_project_or_a_task_outside_it_is_refused(self):
        self.assertTrue(any('area' in p for p in self.problems('../elsewhere', ['src/'])))
        outside = self.problems('packages/billing', ['packages/billing/src/', 'packages/other/'])
        self.assertTrue(any("outside the wave's area" in p for p in outside), outside)


if __name__ == '__main__':
    unittest.main()
