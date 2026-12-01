"""`accept_scope: affected` runs, for a change, the landed tasks' acceptance commands it reaches and no more;
unsure means run. 200 stand-in landed tasks, counted by the commands that run."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import gateprofile, mergejob

TASKS = 200


def reader(extra=(), sure=True):
    """The reader's answer: the changed files plus `extra` (their importers), and whether it is sure."""
    return mock.patch.object(
        gateprofile,
        'affected_files',
        lambda cfg, root, changed, ref=None: (set(changed) | set(extra), sure),
        create=True,
    )


def manifests():
    return {
        't%03d' % i: {'id': 't%03d' % i, 'paths': ['area%03d/**' % i], 'accept': 'sh check-%03d.sh' % i}
        for i in range(TASKS)
    }


class Scope(unittest.TestCase):
    def ran(self, scope, files, sure=True, asked=True, reach=None, deleted=()):
        """The accept commands run for a change to `files` under `scope`; `reach` is what the reader says."""
        cfg = {
            'accept_scope': scope,
            'acceptance_tests': ['tests/acceptance/**'],
            'acceptance_paths': ['tests/acceptance/**'],
        }
        ms = manifests()
        run = mock.Mock(return_value=0)
        patches = [
            mock.patch.object(mergejob, 'run_cmd', run),
            mock.patch.object(mergejob, 'changed_files', lambda *a, **k: files),
            mock.patch.object(mergejob, 'retired_paths', lambda *a, **k: set()),
            mock.patch.object(mergejob, 'deleted_files', lambda *a, **k: list(deleted)),
        ]
        if asked:
            patches.append(
                mock.patch.object(
                    gateprofile,
                    'affected_files',
                    lambda cfg, root, changed, ref=None: (set(changed) | set(reach or ()), sure),
                    create=True,
                )
            )
        else:
            patches.append(mock.patch.object(gateprofile, 'affected_files', side_effect=AttributeError, create=True))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        rules = {'id': 'new', 'accept': ''}
        bad = mergejob.landed_accepts('/work', 'main', rules, ms, set(ms), cfg, [])
        self.assertEqual(bad, '')
        return sorted(c.args[0] for c in run.call_args_list)

    def test_all_runs_every_landed_command_as_it_always_did(self):
        self.assertEqual(len(self.ran('all', ['area007/a.py'])), TASKS)

    def test_affected_runs_the_tasks_the_change_touches_and_the_ones_that_import_what_it_touches(self):
        got = self.ran('affected', ['area007/a.py'], reach=['area012/uses.py', 'area012/more.py'])
        self.assertEqual(got, ['sh check-007.sh', 'sh check-012.sh'])  # 2 of 200

    def test_a_change_no_task_owns_and_nobody_imports_runs_none_of_them(self):
        self.assertEqual(self.ran('affected', ['docs/readme.md']), [])

    def test_a_file_that_builds_pins_configures_or_tests_the_project_runs_everything_though_the_reader_is_sure(self):
        for f in (
            'build.gradle.kts',
            'package.json',
            'requirements.txt',
            'tests/conftest.py',
            'tests/fixtures/users.json',
            'config/app.yaml',
            'src/shared/schema.sql',
            '.factory/config.json',
            'area007/package.json',  # even inside a task's own paths
            'area007/fixtures/x.json',
            'tests/acceptance/T9/test_x.py',  # the acceptance folder
        ):
            with self.subTest(f):
                self.assertEqual(len(self.ran('affected', [f])), TASKS)

    def test_build_tool_and_toolchain_files_of_other_ecosystems_run_everything(self):
        for f in (
            'area007/sub/build.sbt',
            'project/plugins.sbt',
            'gradle/libs.versions.toml',
            'area007/gradle.properties',
            'gradle/wrapper/gradle-wrapper.properties',
            'gradlew',
            '.mvn/maven.config',
            'area007/vite.config.ts',
            'webpack.config.js',
            'babel.config.js',
            '.eslintrc.json',
            'area007/App.csproj',
        ):
            with self.subTest(f):
                self.assertEqual(len(self.ran('affected', [f])), TASKS)

    def test_documentation_is_exempt_by_kind_and_not_by_folder(self):
        for f in ('docs/openapi.yaml', 'docs/conf.py', 'docs/api/schema.json'):
            with self.subTest(f):
                self.assertEqual(len(self.ran('affected', [f])), TASKS)
        for f in ('docs/diagram.png', 'docs/notes.txt', 'CHANGELOG.md', 'LICENSE'):
            with self.subTest(f):
                self.assertEqual(self.ran('affected', [f]), [])

    def test_a_text_file_among_the_sources_or_the_tests_is_data_not_documentation(self):
        for f in (
            'src/test/resources/expected.txt',
            'src/main/resources/messages.txt',
            'tests/golden/out.txt',
            'area007/src/notes.md',
            'test-data/sample.csv',
            'tests/acceptance/T9/expected.txt',
            'spec/support/expected.txt',
            'e2e/notes.md',
            'web/__tests__/readme.txt',
            'SRC/notes.md',
            'Test/expected.txt',
        ):
            with self.subTest(f):
                self.assertEqual(len(self.ran('affected', [f])), TASKS)
        self.assertEqual(self.ran('affected', ['guide/intro.txt', 'README.md']), [])

    def test_a_non_code_or_unread_file_inside_a_tasks_paths_runs_everything_but_code_the_reader_follows_does_not(self):
        for f in (
            'area007/data/schema.json',
            'area007/templates/page.html',
            'area007/messages.properties',
            'area007/notebook.ipynb',
            'area007/Model.scala',
        ):
            with self.subTest(f):
                self.assertEqual(len(self.ran('affected', [f])), TASKS)
        for f in ('area007/a.py', 'area007/b.ts', 'area007/C.java'):
            with self.subTest(f):
                self.assertEqual(self.ran('affected', [f]), ['sh check-007.sh'])

    def test_a_file_no_task_owns_runs_everything_and_documentation_alone_does_not(self):
        self.assertEqual(len(self.ran('affected', ['src/shared/util.py'])), TASKS)
        self.assertEqual(self.ran('affected', ['README.md', 'docs/guide.md']), [])

    def test_a_deleted_or_renamed_file_runs_everything(self):
        self.assertEqual(len(self.ran('affected', ['area007/a.py'], deleted=['area007/old.py'])), TASKS)

    def test_what_the_reader_cannot_judge_runs_all(self):
        self.assertEqual(len(self.ran('affected', ['area007/a.py'], sure=False)), TASKS)

    def test_a_missing_reader_runs_all(self):
        self.assertEqual(len(self.ran('affected', ['area007/a.py'], asked=False)), TASKS)

    def test_a_missing_manifest_is_refused_even_when_the_change_reaches_nothing(self):
        cfg = {'accept_scope': 'affected', 'acceptance_tests': []}
        ms = manifests()
        with (
            mock.patch.object(mergejob, 'changed_files', lambda *a, **k: ['docs/readme.md']),
            mock.patch.object(mergejob, 'retired_paths', lambda *a, **k: set()),
            mock.patch.object(
                gateprofile, 'affected_files', lambda cfg, root, changed, ref=None: (set(changed), True), create=True
            ),
        ):
            bad = mergejob.landed_accepts(
                '/work', 'main', {'id': 'new', 'accept': ''}, ms, set(ms) | {'ghost'}, cfg, []
            )
        self.assertIn('landed task ghost has no manifest on main', bad)

    def test_a_failing_reached_command_fails_the_grade(self):
        cfg = {'accept_scope': 'affected', 'acceptance_tests': []}
        ms = manifests()
        with (
            mock.patch.object(mergejob, 'run_cmd', lambda cmd, *a, **k: 1 if '007' in cmd else 0),
            mock.patch.object(mergejob, 'changed_files', lambda *a, **k: ['area007/a.py']),
            mock.patch.object(mergejob, 'retired_paths', lambda *a, **k: set()),
            mock.patch.object(
                gateprofile, 'affected_files', lambda cfg, root, changed, ref=None: (set(changed), True), create=True
            ),
        ):
            bad = mergejob.landed_accepts('/work', 'main', {'id': 'new', 'accept': ''}, ms, set(ms), cfg, [])
        self.assertEqual(bad, 'accept of landed task t007 failed')


class ThroughTheRealReader(unittest.TestCase):
    """A real git project and the real code map: the tasks a change reaches are those whose files, or whose importers,
    it touches."""

    def setUp(self):
        import os

        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        from repo_helpers import Project, manifest

        self.p = Project({'map': 'on', 'accept_scope': 'affected'}, files={})
        files = {}
        for n in (1, 2, 3):
            files.update(manifest('T%d' % n, ['area%d/**' % n], 'sh check-%d.sh' % n))
            files['area%d/__init__.py' % n] = ''
        files['area1/mod.py'] = 'def f():\n    return 1\n'
        files['area2/uses.py'] = 'from area1 import mod\n\nVALUE = mod.f()\n'
        files['area3/other.py'] = 'def g():\n    return 3\n'
        for n in (1, 2, 3):
            mine = ('docs/tasks/T%d' % n, 'area%d' % n)
            self.p.main_commit('land T%d\n\nTask: T%d' % (n, n), {k: v for k, v in files.items() if k.startswith(mine)})
        self.main = mergejob.git(self.p.root, 'rev-parse', 'HEAD').stdout.strip()

    def commands_for(self, files):
        from repo_helpers import commit_all, git_, write

        git_(self.p.root, 'checkout', '-q', '-b', 'change', self.main)
        write(self.p.root, files)
        commit_all(self.p.root, 'a change')
        cfg = dict(self.p.cfg(), accept_scope='affected', map='on', acceptance_tests=[], acceptance_paths=[])
        ms = mergejob.tasks.manifests_at(self.p.root, self.main)
        run = mock.Mock(return_value=0)
        with (
            mock.patch.object(mergejob, 'run_cmd', run),
            mock.patch.object(mergejob, 'retired_paths', lambda *a: set()),
        ):
            bad = mergejob.landed_accepts(self.p.root, self.main, {'id': 'new', 'accept': ''}, ms, set(ms), cfg, [])
        self.assertEqual(bad, '')
        return sorted(c.args[0] for c in run.call_args_list)

    def test_a_change_runs_its_tasks_and_those_of_the_code_that_imports_what_it_changed(self):
        self.assertEqual(
            self.commands_for({'area1/mod.py': 'def f():\n    return 2\n'}), ['sh check-1.sh', 'sh check-2.sh']
        )

    def test_a_change_nobody_imports_runs_only_its_own_task(self):
        self.assertEqual(self.commands_for({'area3/other.py': 'def g():\n    return 4\n'}), ['sh check-3.sh'])


if __name__ == '__main__':
    unittest.main()
