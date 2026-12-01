"""The old process's own `Task:` trailers are not landings of the factory: what is at or before the commit where the
factory arrived (the as-is record, else the first commit of its settings) is the old process's. The machine's pass and
its test of main are the real ones."""

import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import repo_with_origin, sh
from repo_helpers import Project, manifest
from sfk import mergejob, tasks


class TheOldProcessIsNotTheFactory(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7})
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def machine(self):
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        sha = sh('git', '-C', str(self.p.root), 'rev-parse', 'origin/main').strip()
        return (self.p.gh.status_of(sha, mergejob.MAIN) or {}).get('state')

    def test_a_trailer_from_before_the_as_is_record_is_not_a_landing_and_main_is_not_red_for_it(self):
        self.p.main_commit('Old process change (#41)\n\nTask: PRJ-102', {'src/old.py': 'x = 1\n'})
        self.p.main_commit('Adopt: what the project was', {'.factory/as-is.json': '{}\n'})
        self.assertEqual(tasks.landed(self.p.root, 'origin/main'), {})
        self.assertEqual(self.machine(), 'success')  # the project's tests pass, and so does main

    def test_a_trailer_after_the_arrival_counts_for_a_planned_task_and_is_held_to_its_manifest(self):
        self.p.main_commit('Adopt: what the project was', {'.factory/as-is.json': '{}\n'})
        self.p.main_commit('Spec (#1)\n\nTask: 7.s', manifest('7', ['src/**'], 'true'))
        self.p.main_commit('A landing\n\nTask: 7', {'src/new.py': 'y = 2\n', 'docs/tasks/7/task.json': None})
        self.assertEqual(list(tasks.landed(self.p.root, 'origin/main')), ['7.s', '7'])  # planned, then landed
        self.assertEqual(self.machine(), 'failure')  # its manifest was removed in its own landing: still a fault

    def test_the_old_team_that_goes_on_landing_after_the_arrival_is_not_the_factory(self):
        self.p = Project({'test_cmd': 'true', 'page_issue': 7, 'lander': 'old'})  # the old team still lands
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.p.main_commit('Adopt: what the project was', {'.factory/as-is.json': '{}\n'})
        self.p.main_commit('Old team change (#57)\n\nTask: PRJ-103', {'src/old.py': 'x = 1\n'})
        self.assertEqual(tasks.landed(self.p.root, 'origin/main'), {})  # no manifest was ever planned for it
        self.assertEqual(self.machine(), 'success')  # the project's tests pass, and so does main

    def test_without_an_as_is_record_the_commit_that_first_added_the_settings_is_the_arrival(self):
        _, root = repo_with_origin()
        who = ('git', '-C', str(root), '-c', 'user.name=o', '-c', 'user.email=o@x', 'commit', '-q', '-m')
        (root / 'old.txt').write_text('1\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh(*who, 'Old\n\nTask: PRJ-1')
        (root / '.factory').mkdir(exist_ok=True)
        (root / '.factory' / 'config.json').write_text('{}\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh(*who, 'Settings')
        (root / 'docs' / 'tasks' / '9').mkdir(parents=True)
        (root / 'docs' / 'tasks' / '9' / 'task.json').write_text('{}\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh(*who, 'Spec\n\nTask: 9.s')
        (root / 'new.txt').write_text('2\n')
        sh('git', '-C', str(root), 'add', '-A')
        sh(*who, 'New\n\nTask: 9')
        self.assertEqual(list(tasks.landed(root, 'HEAD')), ['9.s', '9'])  # PRJ-1 came before the settings


if __name__ == '__main__':
    unittest.main()
