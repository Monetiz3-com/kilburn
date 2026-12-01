"""A TypeScript project tested with vitest is no longer given the Python unittest gate without a word. Set-up
and adopt read which test tool the project's files show and write the matching profile (per gate for a project of
several build tools); where they cannot tell they say so in plain words and ask nothing technical; doctor names a
profile that does not match. Through the real set-up, adopt and doctor."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt, toolprofile
from onboarding import setup, wizard
from test_w21_g6 import ANSWERS

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, trusted
from repo_helpers import commit_all, write

VITEST = {
    'package.json': json.dumps({'scripts': {'test': 'vitest run'}, 'devDependencies': {'vitest': '^1.0.0'}}),
    'src/app.test.ts': "import { test } from 'vitest';\n",
}
MOCHA = {'package.json': json.dumps({'scripts': {'test': 'mocha'}, 'devDependencies': {'mocha': '^10'}})}


def folder(files):
    d = Path(tempfile.mkdtemp())
    write(d, files)
    return d


class WhichTestToolTheFilesShow(unittest.TestCase):
    def test_each_tool_is_read_from_the_files_that_name_it(self):
        for files, want in (
            (VITEST, 'ts-vitest'),
            ({'package.json': json.dumps({'devDependencies': {'jest': '29'}})}, 'ts-jest'),
            ({'package.json': json.dumps({'scripts': {'test': 'jest --ci'}})}, 'ts-jest'),
            ({'pyproject.toml': '[tool.pytest.ini_options]\n'}, 'python-pytest'),
            ({'requirements.txt': 'pytest\n'}, 'python-pytest'),
            ({'conftest.py': ''}, 'python-pytest'),
            ({'tests/test_a.py': 'import unittest\n'}, 'python-unittest'),
            ({'pom.xml': '<project/>'}, 'maven'),
            ({'build.gradle.kts': ''}, 'gradle'),
            ({'build.sbt': ''}, 'sbt'),
        ):
            self.assertEqual(toolprofile.detect_profile(folder(files)), want, files)

    def test_where_the_files_do_not_say_or_say_two_things_nothing_is_guessed(self):
        for files in (
            MOCHA,
            {},
            {'README.md': 'x'},
            dict(VITEST, **{'pom.xml': '<project/>'}),
            {'package.json': '[1]'},
        ):
            self.assertEqual(toolprofile.detect_profile(folder(files)), '', files)

    def test_a_project_that_names_vitest_and_jest_is_vitest(self):
        pkg = {'devDependencies': {'vitest': '1', 'jest': '29'}}
        self.assertEqual(toolprofile.detect_profile(folder({'package.json': json.dumps(pkg)})), 'ts-vitest')


class SetUpWritesTheProfile(unittest.TestCase):
    def setUp(self):
        for target, new in (
            (wizard.gates, ('prove_gate', lambda *a, **k: [])),
            (wizard.publishing, ('publish', lambda body, *a, **k: (dict(body, page_issue=7), 1))),
            (adopt, ('safe_label', lambda gh, cfg: (cfg['label'], ''))),
        ):
            patcher = mock.patch.object(target, *new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.tmp, self.root = repo_with_origin()

    def run_wizard(self, files, **answers):
        write(self.root, files)
        said = []
        self.assertEqual(wizard.run(self.root, out=said.append, answers=dict(ANSWERS, **answers), env={}), 0)
        return json.loads((self.root / '.factory' / 'config.json').read_text()), ' '.join(said)

    def test_a_typescript_project_tested_with_vitest_gets_the_vitest_profile(self):
        cfg, _ = self.run_wizard(VITEST, project='existing')
        self.assertEqual(cfg['gate_profile'], 'ts-vitest')

    def test_a_new_typescript_project_gets_the_profile_of_its_starter(self):
        (self.root / 'app.py').unlink()  # a repository with no code: the starter is written
        commit_all(self.root, 'no code')
        cfg, _ = self.run_wizard({}, project='new', language='typescript')
        self.assertEqual(cfg['gate_profile'], 'ts-vitest')

    def test_an_owners_own_profile_is_never_overwritten(self):
        write(self.root, {'.factory/config.json': trusted(self.root, {'gate_profile': 'ts-jest'})})
        cfg, _ = self.run_wizard(VITEST, project='existing')
        self.assertEqual(cfg['gate_profile'], 'ts-jest')

    def test_where_it_cannot_tell_it_says_so_in_plain_words_and_writes_no_profile(self):
        cfg, said = self.run_wizard(MOCHA, project='existing')
        self.assertNotIn('gate_profile', cfg)
        self.assertIn('I could not tell which test tool the project uses', said)

    def test_each_gate_of_a_mixed_project_gets_its_own_profile(self):
        files = {
            'api/build.sbt': 'name := "api"\n',
            'legacy/pom.xml': '<project/>\n',
            'web/package.json': VITEST['package.json'],
            'svc/pyproject.toml': '[tool.pytest.ini_options]\n',
            'tools/package.json': MOCHA['package.json'],
        }
        cfg, _ = self.run_wizard(files, project='existing')
        self.assertEqual(
            {g['name']: g['profile'] for g in cfg['gates']},
            {
                'sbt-api': 'sbt',
                'maven-legacy': 'maven',
                'python-svc': 'python-pytest',
                'npm-web': 'ts-vitest',
                'npm-tools': '',  # the tools cannot be told: no profile is guessed for that gate
            },
        )
        self.assertEqual(cfg['gate_profile'], 'sbt')  # the project's own: that of its first gate


class AdoptProposesTheProfile(unittest.TestCase):
    def test_adopt_proposes_the_profile_the_files_show_and_nothing_when_it_already_matches(self):
        cfg = copy.deepcopy(CFG)
        facts = {'gate': {}, 'label': {'use': cfg['label']}}
        root = folder(VITEST)
        self.assertEqual(
            adopt.settings_changes(dict(cfg, gate_profile='python-unittest'), facts, root),
            {'gate_profile': 'ts-vitest'},
        )
        self.assertEqual(adopt.settings_changes(dict(cfg, gate_profile='ts-vitest'), facts, root), {})
        self.assertEqual(adopt.settings_changes(cfg, facts, folder(MOCHA)), {})  # cannot tell: nothing proposed


class AdoptSaysWhenItCannotTell(unittest.TestCase):
    def say(self, files, **more):
        tmp, root = repo_with_origin()
        write(root, files)
        said = []
        with mock.patch.dict('os.environ', {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(
                root, dict(copy.deepcopy(CFG), project='existing', test_cmd='true', **more), FakeGitHub(), said.append
            )
        return ' '.join(said)

    def test_a_project_whose_tool_cannot_be_told_is_told_so_in_plain_words(self):
        self.assertIn('adopt: I could not tell which test tool the project uses', self.say(MOCHA))

    def test_a_project_whose_tool_is_known_or_that_has_gates_is_not(self):
        self.assertNotIn('could not tell', self.say(VITEST))
        gates = [{'name': 'a', 'paths': ['a/**'], 'cmd': 'true'}]
        self.assertNotIn('could not tell', self.say(MOCHA, gates=gates))


class DoctorNamesAMismatch(unittest.TestCase):
    def doctor(self, files, **more):
        root = folder(files)
        said = []
        with mock.patch.object(setup.shutil, 'which', return_value='/bin/gh'), mock.patch.object(setup, 'GitHub') as gh:
            gh.return_value.login.return_value = 'x'
            setup.doctor(dict(copy.deepcopy(CFG), **more), said.append, root=root)
        return [x for x in said if 'profile' in x]

    def test_a_vitest_project_on_the_unittest_profile_is_named(self):
        got = self.doctor(VITEST)
        self.assertEqual(len(got), 1, got)
        self.assertIn('uses the profile python-unittest, but its files show ts-vitest', got[0])

    def test_a_matching_profile_or_one_that_cannot_be_told_says_nothing(self):
        self.assertEqual(self.doctor(VITEST, gate_profile='ts-vitest'), [])
        self.assertEqual(self.doctor(MOCHA), [])

    def test_a_gate_with_its_own_profile_is_judged_by_its_own_folder(self):
        gates = [{'name': 'web', 'paths': ['web/**'], 'cmd': 'npm test', 'profile': 'ts-jest'}]
        files = {'web/' + k: v for k, v in VITEST.items()}
        got = self.doctor(files, gates=gates)
        self.assertEqual(len(got), 1, got)
        self.assertIn('the web gate uses the profile ts-jest, but its files show ts-vitest', got[0])


if __name__ == '__main__':
    unittest.main()
