"""The paths of the plan task the owner approved bound a task's manifest: a spec (and a re-cut) that names a path the
task's paths do not cover is refused, and so is the build of a spec that already landed so. Through the merge job's
pass, which grades the spec, the re-cut and the build."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, manifest

ACCEPT = 'sh tests/acceptance/T5/test_a.sh'
TEST = {'tests/acceptance/T5/test_a.sh': 'exit 1\n'}
SAID = "the owner approved only the plan task's paths: change the plan to widen it"


def plan(paths):
    task = {'id': 'T5', 'title': 't', 'goal': 'g', 'acceptance': ['a'], 'paths': paths, 'risk': [], 'depends': []}
    return {'docs/plan/wave-1.json': {'tasks': [task]}}


def spec(paths, wave='wave-1/T5', contract=None, **extra):
    """The files of a spec for T5: its manifest names the wave task it serves."""
    files = dict(manifest('T5', paths, ACCEPT), **TEST, **extra)
    key = 'docs/tasks/T5/task.json'
    files[key] = dict(files[key], wave_task=wave) if wave else files[key]
    if contract:
        files['docs/tasks/T5/contract.md'] = '# T5\n\nWhat it does.\n\n## Design\n\n' + contract
    return files


class TheOwnersPathsBoundTheManifest(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        code = {'src/a/x.py': 'x = 1\n', 'src/b/service.py': 'def handle():\n    return 1\n'}
        self.p.main_commit('code', dict(code, **plan(['src/a/**'])))  # the owner approved a task on module a only

    def said(self):
        lines, _ = self.p.run()
        return ' | '.join(lines)

    def test_a_spec_that_adds_a_file_of_another_module_is_refused_at_the_spec(self):
        self.p.pr('T5.s', spec(['src/a/**', 'src/b/service.py']))
        said = self.said()
        self.assertIn(SAID, said)
        self.assertIn('path src/b/service.py widens the task beyond src/a/**', said)
        self.assertEqual(self.p.gh.merges, [])

    def test_a_spec_inside_the_paths_goes_on_and_a_card_nobody_planned_is_not_held_to_them(self):
        self.p.pr('T5.s', spec(['src/a/x.py']))  # narrower than the task: fine
        self.assertIn('#1 graded', self.said())
        self.p.pr('T5.s', spec(['src/b/service.py'], wave=''), msg='unplanned')  # no wave task: no task to hold to
        self.assertIn('#2 graded', self.said())

    def test_a_spec_that_landed_wide_has_its_build_refused_until_the_plan_or_the_spec_changes(self):
        self.p.main_commit('Spec (#1)\n\nTask: T5.s', spec(['src/a/**', 'src/b/service.py']))  # landed yesterday
        self.p.pr('T5', {'src/a/x.py': 'x = 1\n'})
        said = self.said()
        self.assertIn(SAID, said)
        self.assertIn('src/b/service.py', said)
        self.assertEqual(self.p.gh.merges, [])
        self.p.main_commit('plan', plan(['src/a/**', 'src/b/**']))  # the owner approves the wider task
        self.p.pr('T5', {'src/a/y.py': 'y = 1\n'}, msg='again')
        said = self.said()
        self.assertNotIn(SAID, said)
        self.assertIn('#2 ', said)

    def test_a_recut_must_end_inside_the_plan_and_one_that_narrows_to_it_goes_on(self):
        self.p.main_commit('Spec (#1)\n\nTask: T5.s', spec(['src/a/**', 'src/b/**', 'src/c/**']))
        self.p.pr('T5.r', spec(['src/a/**', 'src/b/**']), msg='still wide')  # narrows, and still beyond the plan
        self.assertIn(SAID, self.said())
        self.p.pr('T5.r', spec(['src/a/**']), msg='inside')
        said = self.said()
        self.assertNotIn(SAID, said)
        self.assertIn('#2 ', said)

    def test_the_design_may_change_or_add_only_under_the_manifests_paths_and_follow_anything(self):
        for part, name in (('Changes', 'src/b/service.py::handle'), ('Adds', 'src/b/new.py')):
            self.p.pr('T5.s', spec(['src/a/**'], contract='### %s\n- %s\n' % (part, name)), msg=part)
            said = self.said()
            self.assertIn(
                "the design's %s: path %s widens the task beyond src/a/**" % (part, name.split('::')[0]), said
            )
        self.p.pr('T5.s', spec(['src/a/**'], contract='### Follows\n- src/b/service.py\n'), msg='follows')
        self.assertNotIn("the design's", self.said())


if __name__ == '__main__':
    unittest.main()
