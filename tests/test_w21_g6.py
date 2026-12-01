"""Gates and the test's surroundings: a project has as many gates as it has build tools. A change runs the gates
its files touch and the gates of what imports them; every setting of a gate is read from main; the environment a gate
may pass is a named list that never holds a secret. Real git, the real merge job, the real code map."""

import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from onboarding import wizard

from fake import CFG
from helpers import repo_with_origin, sh
from repo_helpers import Project, git_, manifest, write
from sfk import gateprofile, mergejob
from sfk.common import SettingsRefused
from sfk.common import config_problems as problems_at

LOG = Path(tempfile.mkdtemp()) / 'ran.txt'


def config_problems(cfg):
    """The settings' problems for a scratch project: the folder the tests run in is not the project."""
    return problems_at(cfg, tempfile.mkdtemp())


def gate(name, paths, **more):
    return dict({'name': name, 'paths': paths, 'cmd': 'echo %s >> %s' % (name, LOG)}, **more)


FILES = {
    'lib/pyproject.toml': '[project]\nname="lib"\n',
    'lib/core.py': 'x = 1\n' * 40,
    'app/pyproject.toml': '[project]\nname="app"\n',
    'app/main.py': 'from pkg import x\n' + 'y = 1\n' * 40,
    'pkg/pyproject.toml': '[project]\nname="pkg"\n',
    'pkg/__init__.py': 'from lib.core import x\n',  # only passes names on
    'tools/t.py': 't = 1\n' * 10,  # in no gate's paths
    'other/pyproject.toml': '[project]\nname="other"\n',
    'other/o.py': 'z = 1\n' * 40,
    'README.md': 'hello\n',
}
GATES = [gate('lib', ['lib/**']), gate('app', ['app/**']), gate('other', ['other/**']), gate('pkg', ['pkg/**'])]
ALL = ['lib', 'app', 'other', 'pkg']


class TheGatesOfAProject(unittest.TestCase):
    def test_a_project_with_one_test_command_has_one_gate_over_everything(self):
        cfg = {'test_cmd': 'make test', 'grade_setup_cmd': 'make deps', 'test_timeout_minutes': 7}
        self.assertEqual(
            gateprofile.gates_of(cfg),
            [
                {
                    'name': 'tests',
                    'paths': ['**'],
                    'profile': '',
                    'cmd': 'make test',
                    'setup_cmd': 'make deps',
                    'timeout_minutes': 7,
                    'servers': [],
                }
            ],
        )

    def test_each_gate_is_filled_in_and_the_list_is_never_empty(self):
        got = gateprofile.gates_of({'gates': [gate('a', ['a/**'], timeout_minutes=90)], 'test_timeout_minutes': 7})
        self.assertEqual((got[0]['name'], got[0]['timeout_minutes'], got[0]['setup_cmd']), ('a', 90, ''))
        self.assertEqual(len(gateprofile.gates_of({})), 1)
        self.assertEqual(
            gateprofile.gates_of({'gates': [dict(gate('a', ['a/**']), servers=['db'])]})[0]['servers'], ['db']
        )
        self.assertEqual(got[0]['servers'], [])

    def test_a_wrongly_written_gate_or_gate_env_is_refused_by_name(self):
        base = copy.deepcopy(CFG)
        for bad, word in (
            ([gate('A b', ['x/**'])], 'name must be'),
            ([gate('a', ['x/**']), gate('a', ['y/**'])], 'used twice'),
            ([gate('a', [])], 'paths must be'),
            ([gate('a', ['../x'])], 'stay inside'),
            ([dict(gate('a', ['x']), cmd='')], 'cmd is the command'),
            ([dict(gate('a', ['x']), timeout_minutes=0)], 'above zero'),
            ([dict(gate('a', ['x']), color='red')], 'not a gate field'),
            ([dict(gate('a', ['x']), servers='db')], 'list of the names of the servers'),
            ([dict(gate('a', ['x']), servers=['Db Name'])], 'list of the names of the servers'),
        ):
            self.assertTrue([p for p in config_problems(dict(base, gates=bad)) if word in p], (bad, word))
        for name in ('GITHUB_PAT', 'MY_TOKEN', 'NPM_PASSWORD', 'FACTORY_ROOT', 'AWS_REGION', 'ANTHROPIC_KEY', 'lower'):
            self.assertTrue(config_problems(dict(base, gate_env=[name])), name)
        self.assertEqual(config_problems(dict(base, gate_env=['JAVA_HOME', 'SBT_OPTS'])), [])


class WhichGatesAChangeRuns(unittest.TestCase):
    def setUp(self):
        self.p = Project({'map': 'on', 'gates': GATES}, files=FILES)
        self.cfg = self.p.cfg()

    def touched(self, files, cfg=None):
        git_(self.p.root, 'fetch', '-q', 'origin')
        return [g['name'] for g in gateprofile.touched_gates(cfg or self.cfg, self.p.root, files, 'origin/main')]

    def test_a_change_runs_its_gate_and_the_gates_of_what_imports_it_and_no_others(self):
        self.assertEqual(self.touched(['lib/core.py']), ['lib', 'app', 'pkg'])  # app imports it through pkg
        self.assertEqual(self.touched(['app/main.py']), ['app'])  # nothing imports app
        self.assertEqual(self.touched(['other/o.py']), ['other'])

    def test_a_new_file_runs_only_the_gate_that_holds_it(self):
        self.assertEqual(self.touched(['lib/new.py']), ['lib'])  # nothing on main imports a file that is not there

    def test_a_file_that_no_gate_guards_runs_every_gate(self):
        self.assertEqual(
            self.touched(['tools/t.py']), ALL
        )  # the map is sure of it: nothing imports it, no gate guards it
        self.assertEqual(self.touched(['README.md']), ALL)

    def test_a_file_that_builds_installs_configures_or_tests_runs_every_gate_even_when_the_map_is_sure(self):
        for f in (  # each inside the folder of a gate, so only the rule can send it to every gate
            'other/pyproject.toml',
            'lib/pom.xml',
            'lib/build.sbt',
            'lib/project/build.properties',
            'lib/yarn.lock',
            'lib/pnpm-lock.yaml',
            'lib/package-lock.json',
            'app/requirements-dev.txt',
            'app/conftest.py',
            'app/tox.ini',
            'pkg/setup.cfg',
            'lib/gradle/wrapper/gradle-wrapper.properties',
            'lib/Cargo.lock',
            'lib/go.sum',
            'lib/Dockerfile',
            'lib/.mvn/maven.config',
            'lib/buildSrc/src/main/kotlin/Deps.kt',
            'lib/project/Dependencies.scala',
        ):
            self.assertEqual(self.touched([f]), ALL, f)

    def test_a_build_folder_at_the_root_or_a_version_catalog_runs_every_gate(self):
        wide = dict(
            self.cfg, gates=GATES + [gate('wide', ['**'])]
        )  # a gate that claims them, so only the rule can help
        for f in (
            '.mvn/maven.config',
            'gradle/dependencies.gradle',
            'gradle/wrapper/gradle-wrapper.properties',
            'lib/libs.versions.toml',
            'lib/.sbtopts',
            'lib/.jvmopts',
            'lib/mvnw',
            'mvnw.cmd',
            'lib/.tool-versions',
            'lib/.nvmrc',
            'lib/.node-version',
            'lib/.python-version',
            'lib/.java-version',
            'lib/.sdkmanrc',
            'lib/.npmrc',
            'lib/.yarnrc',
            'lib/.yarnrc.yml',
            'lib/.yarn/releases/yarn.cjs',
            'lib/lerna.json',
            'lib/nx.json',
            'lib/turbo.json',
            'lib/vite.config.ts',
            'lib/webpack.config.js',
            'lib/rollup.config.mjs',
            'lib/babel.config.js',
            'lib/.babelrc',
            'lib/.mocharc.json',
            'lib/noxfile.py',
            'lib/.coveragerc',
            'lib/constraints.txt',
            'lib/environment.yml',
            'lib/playwright.config.ts',
            'lib/cypress.config.js',
            'lib/karma.conf.js',
            'lib/.babelrc.json',
            'lib/lombok.config',
        ):
            self.assertEqual(self.touched([f], wide), ALL + ['wide'], f)

    def test_a_delete_or_a_rename_runs_every_gate(self):
        git_(self.p.root, 'fetch', '-q', 'origin')
        got = gateprofile.touched_gates(self.cfg, self.p.root, ['other/o.py'], 'origin/main', deleted=True)
        self.assertEqual([g['name'] for g in got], ALL)

    def test_a_change_to_the_gates_own_settings_runs_every_gate(self):
        self.assertEqual(self.touched(['.factory/config.json']), ALL)  # no gate claims it
        wide = dict(self.cfg, gates=GATES + [gate('wide', ['**'])])  # one that does
        self.assertEqual(self.touched(['.factory/lessons.md'], wide), ALL + ['wide'])  # a new file: the map is sure

    def test_when_the_map_cannot_tell_every_gate_runs(self):
        self.assertEqual(self.touched(['other/o.py'], dict(self.cfg, map='off')), ALL)
        with mock.patch('sfk.codemap.ask', return_value=None):
            self.assertEqual(self.touched(['other/o.py']), ALL)
        cut = {'importers': [], 'cut': True, 'cannot_tell': [], 'unmatched': []}
        with mock.patch('sfk.codemap.ask', return_value=cut):
            self.assertEqual(self.touched(['other/o.py']), ALL)
        said = dict(cut, cut=False, cannot_tell=['other/o.py'])
        with mock.patch('sfk.codemap.ask', return_value=said):
            self.assertEqual(self.touched(['other/o.py']), ALL)

    def test_a_file_with_more_than_twenty_importers_still_runs_the_gate_of_the_last_one(self):
        many = {'users/pyproject.toml': '[project]\nname="users"\n'}
        many.update({'users/u%02d.py' % i: 'from lib import core\n' + 'u%d = %d\n' % (i, i) * 40 for i in range(25)})
        self.p.main_commit('many importers', many)
        cfg = dict(self.cfg, gates=GATES + [gate('last', ['users/u24.py'])])  # the 25th by path: past a cut at twenty
        got = self.touched(['lib/core.py'], cfg)
        self.assertIn('last', got)
        self.assertNotIn('other', got)  # a cut list would be unsure and run every gate

    def test_one_gate_always_runs(self):
        one = dict(self.cfg, gates=[], test_cmd='true')
        self.assertEqual(self.touched(['other/o.py'], one), ['tests'])


class GateCase(unittest.TestCase):
    def setUp(self):
        LOG.unlink(missing_ok=True)
        self.p = Project({'map': 'on', 'gates': GATES, 'test_cmd': ''}, files=FILES)
        self.cfg = self.p.cfg()
        self.log = []

    def work(self, files):
        """A scratch checkout of a branch that changes `files`, as the merge job has."""
        self.p.branch('chg', files)
        work = Path(tempfile.mkdtemp()) / 'w'
        git_(self.p.root, 'worktree', 'add', '-q', '--detach', str(work), 'chg')
        self.addCleanup(git_, self.p.root, 'worktree', 'remove', '--force', str(work))
        return work

    def ran(self):
        return LOG.read_text().split() if LOG.exists() else []


class RunningTheGates(GateCase):
    def test_a_change_runs_only_the_gates_it_touches_and_all_gates_on_demand(self):
        work = self.work({'other/o.py': 'z = 2\n'})
        self.assertEqual(gateprofile.run_set(self.cfg, work, self.log, 'origin/main'), '')
        self.assertEqual(self.ran(), ['other'])
        LOG.unlink()
        self.assertEqual(gateprofile.run_set(self.cfg, work, self.log, 'origin/main', all_gates=True), '')
        self.assertEqual(self.ran(), ALL)

    def test_a_deleted_or_renamed_file_in_the_change_runs_every_gate(self):
        for name, files in (
            ('gone', {'other/o.py': None}),
            ('moved', {'other/o.py': None, 'other/p.py': 'z = 1\n' * 40}),
        ):
            self.p.branch(name, files)
            work = Path(tempfile.mkdtemp()) / name
            git_(self.p.root, 'worktree', 'add', '-q', '--detach', str(work), name)
            self.addCleanup(git_, self.p.root, 'worktree', 'remove', '--force', str(work))
            LOG.unlink(missing_ok=True)
            self.assertEqual(gateprofile.run_set(self.cfg, work, [], 'origin/main'), '')
            self.assertEqual(self.ran(), ALL, name)

    def test_a_failing_gate_is_named_and_stops_the_rest(self):
        cfg = dict(self.cfg, gates=[gate('lib', ['lib/**'], cmd='exit 3'), gate('app', ['app/**'])])
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main'), 'gate lib failed')
        self.assertEqual(self.ran(), [])  # app imports lib, but lib failed first

    def test_each_gate_runs_its_own_setup_first_and_a_failed_setup_is_named(self):
        setup = 'echo set-up-%s >> ' + str(LOG)
        cfg = dict(self.cfg, gates=[gate('lib', ['lib/**'], setup_cmd=setup % 'lib')])
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main'), '')
        self.assertEqual(self.ran(), ['set-up-lib', 'lib'])
        bad = dict(cfg, gates=[gate('lib', ['lib/**'], setup_cmd='exit 9')])
        self.assertEqual(
            gateprofile.run_set(bad, work, self.log, 'origin/main'), 'the set-up of gate lib failed (exit 9)'
        )

    def test_each_gate_has_its_own_time_limit(self):
        cfg = dict(self.cfg, gates=[gate('lib', ['lib/**'], cmd='sleep 5', timeout_minutes=0.01)])
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main'), 'gate lib failed')
        self.assertIn('exit 124 (timed out)', self.log)

    def test_a_project_with_one_test_command_fails_in_the_words_it_always_had(self):
        cfg = dict(self.cfg, gates=[], test_cmd='exit 1')
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main'), 'test_cmd failed')


MIXED = {
    'api/build.sbt': 'name := "api"\n',
    'api/core/build.sbt': 'name := "core"\n',  # a module of the same build: not a gate of its own
    'legacy/pom.xml': '<project/>\n',
    'web/package.json': '{"scripts": {"test": "jest"}}',
    'web/package-lock.json': '{}',
    'svc/pyproject.toml': '[tool.pytest.ini_options]\n',
    'node_modules/x/package.json': '{"scripts": {"test": "x"}}',  # never a gate
}
ANSWERS = {
    'repo': 'acme/widgets',
    'chat_family': 'codex',
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'acme-builder',
    'reviewer': 'acme-reviewer',
    'reviewer2': '',
    'runner': 'acme-runner',
    'merger': 'acme-lander',
    'logins_in': 'config',
    'parallel': '3',
    'owners': 'acme-owner',
    'write': 'y',
    'doctor': 'n',
}


class SetUpFindsTheGates(unittest.TestCase):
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
        return json.loads((self.root / '.factory' / 'config.json').read_text()), said

    def test_one_gate_per_build_tool_is_found_and_the_owner_is_asked_no_test_command(self):
        cfg, said = self.run_wizard(MIXED)  # no `test_cmd` answer: it was never asked
        self.assertEqual(
            [(g['name'], g['paths']) for g in cfg['gates']],
            [
                ('sbt-api', ['api/**']),
                ('maven-legacy', ['legacy/**']),
                ('python-svc', ['svc/**']),
                ('npm-web', ['web/**']),
            ],
        )
        self.assertEqual(cfg['gates'][3]['setup_cmd'], 'cd web && npm ci')
        self.assertEqual(cfg['gates'][0]['cmd'], 'cd api && sbt test')
        self.assertIn('I found 4 build tools (sbt-api, maven-legacy, python-svc, npm-web)', ' '.join(said))
        self.assertTrue(cfg['test_cmd'].startswith('(cd api && sbt test) && (cd legacy && mvn -B verify) && ('))
        self.run_joined(cfg['test_cmd'])

    def run_joined(self, test_cmd):
        """The one command for code that still reads one: run from the root, every tool is seen in its own folder."""
        bin_, log = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp()) / 'cwd.txt'
        for tool in ('sbt', 'mvn', 'npm', 'python3'):
            (bin_ / tool).write_text('#!/bin/sh\necho "%s $(basename "$PWD")" >> ' % tool + str(log) + '\n')
            (bin_ / tool).chmod(0o755)
        for d in ('api', 'legacy', 'svc', 'web'):
            (self.root / d).mkdir(exist_ok=True)
        r = subprocess.run(
            ['sh', '-c', test_cmd],
            cwd=str(self.root),
            env={'PATH': '%s:/usr/bin:/bin' % bin_},
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)  # "can't cd to web" after the first cd was the bug
        self.assertEqual(
            log.read_text().split('\n')[:-1],
            ['sbt api', 'mvn legacy', 'python3 svc', 'npm web', 'npm web'],  # npm ci, then npm test
        )

    def test_a_project_with_one_build_tool_keeps_its_one_test_command(self):
        cfg, _ = self.run_wizard({'pom.xml': '<project/>\n'})
        self.assertEqual((cfg['gates'], cfg['test_cmd']), ([], 'mvn -B verify'))
        (self.root / 'pom.xml').unlink()
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-qm', 'settings landed')  # the file counts once main holds it
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main')
        cfg, _ = self.run_wizard({'build.sbt': 'name := "x"\n'}, test_cmd='sbt test')
        self.assertEqual((cfg['gates'], cfg['test_cmd']), ([], 'sbt test'))

    def test_gradle_uses_its_wrapper_when_there_is_one(self):
        self.assertEqual(wizard.build_tool(self.dir({'build.gradle': ''}))[1], 'gradle test --rerun-tasks')
        wrapped = self.dir({'build.gradle.kts': '', 'gradlew': ''})
        (wrapped / 'gradlew').chmod(0o755)  # a launcher is an executable file
        self.assertEqual(wizard.build_tool(wrapped)[1], './gradlew test --rerun-tasks')

    def dir(self, files):
        d = Path(tempfile.mkdtemp())
        write(d, files)
        return d


class TheSettingsComeFromMain(unittest.TestCase):
    def test_a_change_to_the_gates_in_the_working_copy_is_never_what_is_graded(self):
        p = Project({'gates': GATES, 'gate_env': ['JAVA_HOME'], 'gate_cache_dir': '/kept'}, files=FILES)
        git_(p.root, 'fetch', '-q', 'origin')
        local = dict(
            p.cfg(),
            gates=[gate('nothing', ['**'], cmd='true')],
            gate_env=['SBT_OPTS', 'MY_TOKEN'],
            gate_cache_dir='/elsewhere',
        )
        got = mergejob.rules_config(p.root, 'origin/main', local)
        self.assertEqual([g['name'] for g in got['gates']], ALL)
        self.assertEqual(got['gate_env'], ['JAVA_HOME'])
        self.assertEqual(got['gate_cache_dir'], '/kept')


class AGateOnMainThatCannotBeRunIsRefusedWholeAndSaidSo(unittest.TestCase):
    """A bad `gates` or `gate_env` on main is refused by the merge job's rule check (the page then says
    the settings are refused) instead of crashing every pass or being quietly dropped."""

    def refused(self, **rules):
        p = Project(dict({'gates': GATES}, **rules), files=FILES)
        with self.assertRaises(SettingsRefused) as e:
            p.cfg()
        return str(e.exception)

    def test_each_wrong_gate_is_named_in_plain_words(self):
        for bad, word in (
            ([{'name': 'a', 'paths': ['a/**']}], 'cmd is the command'),  # no command: it crashed every pass
            ([gate('A b', ['a/**'])], 'name must be'),
            ([dict(gate('a', ['a/**']), color='red')], 'not a gate field'),
            ([dict(gate('a', ['a/**']), paths='a')], 'paths must be'),
            ([dict(gate('a', ['a/**']), profile='nope')], 'profile nope is not one of'),
        ):
            self.assertIn(word, self.refused(gates=bad))

    def test_a_secret_gate_env_name_is_refused_not_quietly_dropped(self):
        self.assertIn('looks like a secret', self.refused(gate_env=['JAVA_HOME', 'MY_TOKEN']))

    def test_a_server_no_recipe_on_main_defines_is_refused_by_name_and_a_defined_one_is_not(self):
        recipe = {'.factory/packs/team/servers/db.json': json.dumps({'start': 'true', 'ready': 'true', 'stop': 'true'})}
        for name, ok in (('db', True), ('dbb', False)):
            p = Project({'gates': [dict(gate('lib', ['lib/**']), servers=[name])]}, files=dict(FILES, **recipe))
            if ok:
                self.assertEqual(p.cfg()['gates'][0]['servers'], ['db'])
            else:
                with self.assertRaises(SettingsRefused) as e:
                    p.cfg()
                self.assertIn('gate lib names the server dbb, which no recipe on main defines', str(e.exception))

    def test_the_machine_pass_does_not_crash_on_it(self):
        p = Project({'gates': [{'name': 'a', 'paths': ['a/**']}]}, files=FILES)
        with self.assertRaises(SettingsRefused):  # the pass says so and the next one starts on its own: no KeyError
            p.run()


class AGatesOwnServers(unittest.TestCase):
    """A gate's `servers` start before that gate and stop after it, and no other gate's do."""

    def server(self, name):
        return {
            'start': 'echo start-%s >> %s; touch %s.up; exec sleep 300' % (name, LOG, LOG),
            'ready': 'test -f %s.up' % LOG,
            'stop': 'echo stop-%s >> %s' % (name, LOG),
            'limit_seconds': 20,
        }

    def setUp(self):
        LOG.unlink(missing_ok=True)
        Path(str(LOG) + '.up').unlink(missing_ok=True)
        recipe = '.factory/packs/team/servers/db.json'
        gates = [gate('lib', ['lib/**'], servers=['db']), gate('other', ['other/**'])]
        self.p = Project({'map': 'on', 'gates': gates}, files=dict(FILES, **{recipe: json.dumps(self.server('db'))}))
        self.cfg = self.p.cfg()
        git_(self.p.root, 'fetch', '-q', 'origin')

    def run_set(self, files, **kw):
        self.p.branch('chg', files)
        work = Path(tempfile.mkdtemp()) / 'w'
        git_(self.p.root, 'worktree', 'add', '-q', '--detach', str(work), 'chg')
        self.addCleanup(git_, self.p.root, 'worktree', 'remove', '--force', str(work))
        return gateprofile.run_set(self.cfg, work, [], 'origin/main', **kw)

    def ran(self):
        return LOG.read_text().split() if LOG.exists() else []

    def test_the_servers_of_a_gate_are_up_around_that_gate_only(self):
        self.assertEqual(self.run_set({'lib/core.py': 'x = 2\n'}), '')
        self.assertEqual(
            self.ran(), ['start-db', 'lib', 'stop-db']
        )  # lib's gate ran between its server's start and stop
        LOG.unlink()
        self.assertEqual(self.run_set({'other/o.py': 'z = 2\n'}), '')
        self.assertEqual(self.ran(), ['other'])  # the other gate names no server: none was started

    def test_a_server_that_does_not_start_is_not_run_and_the_gate_is_never_run(self):
        recipe = self.server('db')
        recipe['ready'] = 'false'
        recipe['limit_seconds'] = 1
        self.p.main_commit('a broken server', {'.factory/packs/team/servers/db.json': json.dumps(recipe)})
        self.cfg = self.p.cfg()
        git_(self.p.root, 'fetch', '-q', 'origin')
        with self.assertRaises(gateprofile.NotRun):
            self.run_set({'lib/core.py': 'x = 2\n'})
        self.assertNotIn('lib', self.ran())


class TheEnvironmentAGatePasses(unittest.TestCase):
    def test_only_the_named_settings_pass_with_the_machines_own_values_and_never_a_secret(self):
        out = Path(tempfile.mkdtemp()) / 'env.txt'
        cmd = (
            'for n in JAVA_HOME MAVEN_OPTS SBT_OPTS MY_TOKEN; do printenv $n; done > %s; exit 0' % out
        )  # a Mac's printenv takes one name
        cfg = {'gate_env': ['JAVA_HOME', 'MAVEN_OPTS', 'MY_TOKEN'], 'test_timeout_minutes': 1}
        env = {'JAVA_HOME': '/jdk', 'MAVEN_OPTS': '-Xmx1g', 'SBT_OPTS': '-Xss2m', 'MY_TOKEN': 'hunter2'}
        with mock.patch.dict(os.environ, env):
            mergejob.run_cmd(cmd, tempfile.mkdtemp(), cfg, [])
        self.assertEqual(out.read_text().split(), ['/jdk', '-Xmx1g'])  # SBT_OPTS not named; MY_TOKEN a secret name

    def test_without_the_list_nothing_but_the_allowlist_passes(self):
        out = Path(tempfile.mkdtemp()) / 'env.txt'
        with mock.patch.dict(os.environ, {'JAVA_HOME': '/jdk'}):
            mergejob.run_cmd(
                'printenv JAVA_HOME > %s; exit 0' % out, tempfile.mkdtemp(), {'test_timeout_minutes': 1}, []
            )
        self.assertEqual(out.read_text(), '')


class TheCachesOfTheBuildTools(GateCase):
    """A change's build writes into its own copy of the caches; only main's own green full run keeps what it wrote."""

    SECRETS = (
        '.m2/settings.xml',
        '.m2/settings-security.xml',
        '.gradle/gradle.properties',
        '.sbt/.credentials',
        '.ivy2/.credentials',
        '.npmrc',
        '.m2/repository/../settings.xml',
    )  # where the build tools keep the passwords of private package hosts

    def setUp(self):
        super().setUp()
        self.store = Path(tempfile.mkdtemp())
        write(self.store, {'.m2/repository/seed.jar': 'seed'})
        write(self.store, {name: 'private-value\n' for name in self.SECRETS})
        # each gate shows the home it ran in and what it found there, then writes a file into the cache
        repo = '$HOME/.m2/repository'
        probe = 'echo $HOME >> %s; cat %s/seed.jar >> %s; echo built > %s/new-%%s.jar' % (LOG, repo, LOG, repo)
        self.gates = [gate('lib', ['lib/**'], cmd=probe % 'lib')]
        self.cfg = dict(self.cfg, gates=self.gates, gate_cache_dir=str(self.store))

    def kept(self):
        return sorted(p.name for p in (self.store / '.m2' / 'repository').iterdir())

    def test_a_change_runs_in_a_copy_and_leaves_the_kept_caches_as_they_were(self):
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(self.cfg, work, self.log, 'origin/main'), '')
        home, seed = self.ran()[:2]
        self.assertNotEqual(home, os.environ['HOME'])
        self.assertEqual(seed, 'seed')  # it started from the kept caches
        self.assertEqual(self.kept(), ['seed.jar'])  # and wrote nowhere near
        self.assertFalse(Path(home).exists())  # its home is gone

    def test_no_settings_or_credentials_file_reaches_the_run_and_none_is_kept_from_it(self):
        dirs = '$HOME $HOME/.m2 $HOME/.gradle $HOME/.sbt $HOME/.ivy2'
        spy = 'ls -A %s >> %%s 2>/dev/null; echo x > $HOME/.m2/settings.xml' % dirs
        cfg = dict(self.cfg, gates=[gate('lib', ['lib/**'], cmd=spy % LOG)])
        work = self.work({'lib/core.py': 'x = 2\n'})
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main', all_gates=True), '')
        seen = ' '.join(self.ran())
        for name in ('settings.xml', 'gradle.properties', '.credentials', '.npmrc', 'settings-security.xml'):
            self.assertNotIn(name, seen)  # listed before the spy wrote its own settings.xml
        self.assertEqual(
            (self.store / '.m2' / 'settings.xml').read_text(), 'private-value\n'
        )  # not replaced by the run's

    def test_main_full_run_keeps_what_it_wrote_when_every_gate_passed_and_not_when_one_failed(self):
        work = self.work({'lib/core.py': 'x = 2\n'})
        bad = dict(self.cfg, gates=self.gates + [gate('app', ['app/**'], cmd='exit 1')])
        self.assertEqual(gateprofile.run_set(bad, work, self.log, 'origin/main', all_gates=True), 'gate app failed')
        self.assertEqual(self.kept(), ['seed.jar'])
        self.assertEqual(gateprofile.run_set(self.cfg, work, self.log, 'origin/main', all_gates=True), '')
        self.assertEqual(self.kept(), ['new-lib.jar', 'seed.jar'])

    def test_with_no_folder_named_nothing_changes(self):
        work = self.work({'lib/core.py': 'x = 2\n'})
        cfg = dict(self.cfg, gate_cache_dir='', gates=[gate('lib', ['lib/**'], cmd='echo $HOME >> %s' % LOG)])
        self.assertEqual(gateprofile.run_set(cfg, work, self.log, 'origin/main'), '')
        self.assertEqual(self.ran()[0], os.environ['HOME'])


class TheWholeGrade(unittest.TestCase):
    def test_a_change_to_one_area_lands_through_its_gates_and_a_failing_one_blocks_it(self):
        LOG.unlink(missing_ok=True)
        files = dict(FILES, **manifest('T1', ['other/**'], 'test -f other/o.py'))
        p = Project({'map': 'on', 'gates': GATES[:2] + [gate('other', ['other/**'], cmd='exit 4')]}, files=files)
        pr = p.pr('T1', {'other/o.py': 'z = 2\n'})
        lines, _ = p.run()
        self.assertIn('gate other failed', ' '.join(lines))
        self.assertEqual(p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'failure')
        self.assertFalse(LOG.exists())  # the gates of lib and app were not run for a change that touches only other


if __name__ == '__main__':
    unittest.main()
