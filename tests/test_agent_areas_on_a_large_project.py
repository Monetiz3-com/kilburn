"""On a very large project an agent works in a part of it: the plan checker in the plan's files alone (made after the
disk is asked and removed when its run ends), the others in the task's paths and what a build needs beside them. The
whole project only when the owner or the task says so, disk-checked and said. `status` counts what each takes."""

import unittest
from collections import namedtuple
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import sparse
from management import copyroom

from repo_helpers import Project
from sfk import agents, plan, queue
from sfk.common import NoRoom, git

Little = namedtuple('Little', 'total used free')

FILES = {
    plan.REQUIREMENT: 'x\n',
    plan.PRD: 'x\n',
    'README.md': 'a product\n',
    'package.json': '{}\n',
    'Makefile': 'all:\n',
    'src/app/main.py': 'main\n',
    'src/app/util.py': 'util\n',
    'src/app/config.cfg': 'cfg\n',
    'src/lib/big.bin': 'x' * (3 * 2**20),
    'src/other/thing.py': 'thing\n',
    'docs/plan/wave-1.json': '{}\n',
}


def small(cfg):
    """A project that is "large" for the test: one whole area is above the budget."""
    return dict(cfg, agent_budget={'disk_mb': 1})


class ThePlanCheckerGetsTheServicesPlanOnly(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FILES)
        self.head = self.p.main_commit('a plan change', {'docs/plan/wave-2.json': '{}\n'})
        self.root = self.p.root

    def area(self, role='plan_checker', **kw):
        return agents.review_worktree(self.root, self.p.cfg(), 7, self.head, role, **kw)

    def test_the_plan_checkers_area_holds_the_plans_files_and_none_of_the_code_and_git_lists_all(self):
        path = self.area()
        self.assertTrue((path / 'README.md').is_file())
        self.assertTrue((path / 'docs/plan/wave-2.json').is_file())
        self.assertFalse((path / 'src').exists())
        self.assertFalse((path / 'package.json').exists())
        self.assertIn('src/lib/big.bin', git(path, 'ls-files').stdout)

    def test_it_is_made_after_the_disk_is_asked_and_nothing_is_made_when_the_disk_is_short(self):
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10))
        with short, self.assertRaises(NoRoom) as why:
            self.area()
        self.assertIn('nothing was made', str(why.exception))
        self.assertFalse((self.root / agents.WORK / 'review-7').exists())

    def test_the_run_that_ends_removes_it_and_git_forgets_it(self):
        path = self.area()
        agents.drop(self.root, path)
        self.assertFalse(path.exists())
        self.assertNotIn(str(path), git(self.root, 'worktree', 'list').stdout)

    def test_removal_a_whole_checkout_would_hold_the_code(self):
        with mock.patch.object(sparse, 'area', lambda *a, **k: None):
            path = self.area()
        self.assertTrue((path / 'src/lib/big.bin').exists())


class AnAreaOnAVeryLargeProject(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FILES)
        self.root = self.p.root
        self.cfg = small(self.p.cfg())
        self.made = []

    def builder(self, paths, full=False, cfg=None):
        return agents.worktree(self.root, cfg or self.cfg, 'task/T1', paths, full)

    def test_a_task_gets_its_paths_the_roots_files_and_the_files_above_them_and_not_the_rest(self):
        path = self.builder(['src/app/**'])
        for held in ('src/app/main.py', 'src/app/config.cfg', 'package.json', 'Makefile', 'README.md'):
            self.assertTrue((path / held).is_file(), held)
        for left in ('src/lib/big.bin', 'src/other/thing.py'):
            self.assertFalse((path / left).exists(), left)
        self.assertIn('src/lib/big.bin', git(path, 'ls-files').stdout)  # a commit made there still holds the rest

    def test_a_task_that_names_a_file_and_one_that_names_a_folder_each_get_what_they_name(self):
        path = self.builder(['src/other/thing.py', 'src/lib/'])
        self.assertTrue((path / 'src/other/thing.py').is_file())
        self.assertTrue((path / 'src/lib/big.bin').is_file())
        self.assertFalse((path / 'src/app/main.py').exists())

    def test_the_whole_project_when_the_task_says_it_needs_it_or_the_owner_chose_full(self):
        path = self.builder(['src/app/**'], full=True)
        self.assertTrue((path / 'src/lib/big.bin').exists())
        for shown in (dict(self.cfg, agent_area='full'),):
            other = agents.worktree(self.root, shown, 'task/T2', ['src/app/**'])
            self.assertTrue((other / 'src/lib/big.bin').exists())

    def test_a_task_with_no_folder_of_its_own_is_the_whole_project(self):
        path = self.builder(['**/*.py'])
        self.assertTrue((path / 'src/lib/big.bin').exists())

    def test_an_ordinary_project_is_not_cut_at_all(self):
        path = agents.worktree(self.root, self.p.cfg(), 'task/T3', ['src/app/**'])
        self.assertTrue((path / 'src/lib/big.bin').exists())  # the whole area is within its budget: no change

    def test_it_says_that_the_area_is_a_part_and_how_to_have_the_whole(self):
        said = []
        got = sparse.area(self.root, self.cfg, 'HEAD', git, 'builder', ['src/app/**'], self.root, say=said.append)
        self.assertIsNotNone(got)
        self.assertIn('`agent_area` "full"', said[0])
        self.assertIn('`full_area`', said[0])

    def test_the_disk_is_asked_for_the_part_and_a_part_that_does_not_fit_is_refused_first(self):
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10))
        with short, self.assertRaises(NoRoom):
            self.builder(['src/app/**'], cfg=dict(self.cfg, agent_area='sparse'))

    def test_a_review_holds_the_files_the_change_touches_beside_the_tasks_paths(self):
        pr = self.p.pr('T9', {'src/other/thing.py': 'new\n'})  # a branch that is not main: its files are the change's
        path = agents.review_worktree(self.root, self.cfg, pr['number'], pr['head']['sha'], 'reviewer', ['src/app/**'])
        self.assertTrue((path / 'src/other/thing.py').is_file())
        self.assertFalse((path / 'src/lib/big.bin').exists())

    def test_removal_without_the_cut_each_agent_has_the_whole_project(self):
        with mock.patch.object(sparse, 'area', lambda *a, **k: None):
            path = self.builder(['src/app/**'])
        self.assertTrue((path / 'src/lib/big.bin').exists())


class AHiddenFileStaysHiddenInAPartArea(unittest.TestCase):
    """The owner hid `.claude/` and `docs/archive/`: a change that touches a file in them, or adds one, must not bring
    it into a reviewer's part of the project (a line of its own would win over the folder's)."""

    def setUp(self):
        files = dict(FILES, **{'.claude/skills/x/SKILL.md': 'hidden\n', 'docs/archive/old.md': 'old\n'})
        self.p = Project(files=files)
        self.cfg = dict(small(self.p.cfg()), agent_surfaces=['.claude/', 'docs/archive/'], surface_choice='hidden')
        self.pr = self.p.pr(
            'T9', {'.claude/skills/x/SKILL.md': 'edited\n', 'docs/archive/new.md': 'new\n', 'src/other/thing.py': 'x\n'}
        )

    def review(self):
        return agents.review_worktree(
            self.p.root, self.cfg, self.pr['number'], self.pr['head']['sha'], 'reviewer', ['src/app/**']
        )

    def test_no_hidden_file_the_change_touches_or_adds_is_in_a_reviewers_area(self):
        path = self.review()
        self.assertTrue((path / 'src/other/thing.py').is_file())  # the change's own file is there
        for hidden in ('.claude/skills/x/SKILL.md', 'docs/archive/new.md', 'docs/archive/old.md'):
            self.assertFalse((path / hidden).exists(), hidden)

    def test_removal_without_the_filter_the_touched_hidden_file_is_in_the_area(self):
        with mock.patch.object(sparse, 'hidden_of', lambda *a: lambda n: False):
            path = self.review()
        self.assertTrue((path / '.claude/skills/x/SKILL.md').exists())


class AnAgentInAPartIsToldSo(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FILES)
        self.root = self.p.root
        self.cfg = small(self.p.cfg())

    def test_the_part_carries_a_line_that_is_ignored_and_the_prompt_gets_it(self):
        path = agents.worktree(self.root, self.cfg, 'task/T1', ['src/app/**'])
        self.assertIn('`full_area`', (path / sparse.NOTE).read_text())
        self.assertNotIn('area', git(path, 'status', '--porcelain', '-uall').stdout)  # not for a commit to pick up
        self.assertNotIn('area', (self.root / '.git' / 'info' / 'exclude').read_text())  # no setting of git is touched
        self.assertIn('is a part of the project', agents.part_note(path))
        whole = agents.worktree(self.root, dict(self.cfg, agent_area='full'), 'task/T2', ['src/app/**'])
        self.assertEqual(agents.part_note(whole), '')  # the whole project says nothing

    def test_a_read_or_a_command_of_a_tracked_path_that_is_not_in_the_part_is_answered_with_the_line(self):
        path = agents.worktree(self.root, self.cfg, 'task/T1', ['src/app/**'])
        read = {'tool_name': 'Read', 'tool_input': {'file_path': str(path / 'src/lib/big.bin')}}
        said = sparse.missing(read, str(path))
        self.assertIn('on main but not in this work area (src/lib/big.bin)', said)
        run = {'tool_name': 'Bash', 'tool_input': {'command': 'cat src/other/thing.py | head'}}
        self.assertIn('src/other/thing.py', sparse.missing(run, str(path)))
        for quiet in (
            {'tool_name': 'Read', 'tool_input': {'file_path': str(path / 'src/app/main.py')}},  # it is there
            {'tool_name': 'Read', 'tool_input': {'file_path': str(path / 'src/nothing.py')}},  # the project has none
            {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}},
        ):
            self.assertEqual(sparse.missing(quiet, str(path)), '')

    def test_the_hook_says_it_in_the_allow_and_a_whole_area_says_nothing(self):
        import io
        import json

        from sfk import hook

        path = agents.worktree(self.root, self.cfg, 'task/T1', ['src/app/**'])
        env = {
            'FACTORY_ROLE': 'builder',
            'FACTORY_WORKTREE': str(path),
            'FACTORY_ROOT': str(self.root),
            'FACTORY_HALT_FILE': str(self.root / '.factory' / 'halt'),
            'FACTORY_RUN_DIR': str(self.root / '.factory' / 'run'),
        }
        call = {'tool_name': 'Read', 'tool_input': {'file_path': str(path / 'src/lib/big.bin')}, 'cwd': str(path)}
        out = io.StringIO()
        hook.main(stdin=io.StringIO(json.dumps(call)), stdout=out, stderr=io.StringIO(), env=env)
        got = json.loads(out.getvalue())['hookSpecificOutput']
        self.assertIn('not in this work area', got['additionalContext'])
        self.assertEqual(got['permissionDecision'], 'allow')  # told, not refused: it does not count as a block

    def test_removal_without_the_note_nothing_tells_the_agent(self):
        with mock.patch.object(sparse, 'note', lambda *a: None):
            path = agents.worktree(self.root, self.cfg, 'task/T5', ['src/app/**'])
        self.assertEqual(agents.part_note(path), '')


class AnExistingAreaFollowsTheMode(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FILES)
        self.root = self.p.root

    def test_a_whole_area_becomes_a_part_and_back_and_a_commit_made_in_it_is_kept(self):
        whole = agents.worktree(self.root, self.p.cfg(), 'task/T1', ['src/app/**'])
        self.assertTrue((whole / 'src/lib/big.bin').exists())
        (whole / 'src/app/new.py').write_text('n\n')
        git(whole, 'add', 'src/app/new.py')
        git(whole, '-c', 'user.name=a', '-c', 'user.email=a@b', 'commit', '-qm', 'work')
        part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        self.assertEqual(part, whole)
        self.assertFalse((part / 'src/lib/big.bin').exists())
        self.assertIn('work', git(part, 'log', '--format=%s', '-1').stdout)
        again = agents.worktree(self.root, dict(self.p.cfg(), agent_area='full'), 'task/T1', ['src/app/**'])
        self.assertTrue((again / 'src/lib/big.bin').exists())
        self.assertEqual(agents.part_note(again), '')

    def test_a_file_staged_and_not_committed_is_kept_when_the_mode_changes_either_way(self):
        part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        (part / 'src/app/staged.py').write_text('s\n')
        git(part, 'add', 'src/app/staged.py')
        whole = agents.worktree(self.root, dict(self.p.cfg(), agent_area='full'), 'task/T1', ['src/app/**'])
        self.assertTrue((whole / 'src/lib/big.bin').exists())
        self.assertTrue((whole / 'src/app/staged.py').exists())
        self.assertEqual(git(whole, 'diff', '--cached', '--name-only').stdout.split(), ['src/app/staged.py'])
        (whole / 'src/lib/staged_too.bin').write_text('t\n')  # staged in a place the part will not hold
        git(whole, 'add', 'src/lib/staged_too.bin')
        stays = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        self.assertTrue((stays / 'src/lib/staged_too.bin').exists())  # not narrowed: its copy would have gone
        self.assertTrue((stays / 'src/lib/big.bin').exists())
        git(stays, '-c', 'user.name=a', '-c', 'user.email=a@b', 'commit', '-qm', 'both')
        part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        self.assertFalse((part / 'src/lib/big.bin').exists())  # committed, so it can be narrowed
        self.assertTrue((part / 'src/app/staged.py').exists())

    def test_removal_read_tree_would_drop_a_staged_file_which_is_why_the_list_is_reapplied(self):
        part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        (part / 'src/app/staged.py').write_text('s\n')
        git(part, 'add', 'src/app/staged.py')
        git(part, 'config', '--worktree', 'core.sparseCheckout', 'false')
        git(part, 'read-tree', '-mu', 'HEAD')
        self.assertNotIn('src/app/staged.py', git(part, 'diff', '--cached', '--name-only').stdout)

    def test_a_reviewers_switch_refused_for_disk_leaves_its_note(self):
        pr = self.p.pr('T9', {'src/other/thing.py': 'x\n'})
        args = (self.root, small(self.p.cfg()), pr['number'], pr['head']['sha'], 'reviewer', ['src/app/**'])
        part = agents.review_worktree(*args)
        self.assertTrue((part / sparse.NOTE).is_file())
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10))
        with short, self.assertRaises(NoRoom):
            agents.review_worktree(self.root, dict(self.p.cfg(), agent_area='full'), *args[2:])
        self.assertTrue((part / sparse.NOTE).is_file())  # the disk was asked before anything was touched
        self.assertFalse((part / 'src/lib/big.bin').exists())

    def test_the_change_of_mode_asks_the_disk_first_and_leaves_the_area_as_it_was_when_it_does_not_fit(self):
        part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10))
        with short, self.assertRaises(NoRoom):
            agents.worktree(self.root, dict(self.p.cfg(), agent_area='full'), 'task/T1', ['src/app/**'])
        self.assertFalse((part / 'src/lib/big.bin').exists())

    def test_removal_without_the_retarget_an_area_keeps_the_mode_it_was_made_in(self):
        agents.worktree(self.root, self.p.cfg(), 'task/T1', ['src/app/**'])
        with mock.patch.object(agents.freshstart.hiding, 'retarget', lambda *a: False):
            part = agents.worktree(self.root, small(self.p.cfg()), 'task/T1', ['src/app/**'])
        self.assertTrue((part / 'src/lib/big.bin').exists())


class AReviewerGetsTheBuildConfigAboveEachChangedFile(unittest.TestCase):
    def test_a_change_outside_the_tasks_paths_brings_the_files_of_the_folders_above_it(self):
        p = Project(files=dict(FILES, **{'src/other/package.json': '{}\n', 'src/other/deep/more.py': 'm\n'}))
        pr = p.pr('T9', {'src/other/deep/new.py': 'x\n'})
        path = agents.review_worktree(
            p.root, small(p.cfg()), pr['number'], pr['head']['sha'], 'reviewer', ['src/app/**']
        )
        self.assertTrue((path / 'src/other/deep/new.py').is_file())
        self.assertTrue((path / 'src/other/package.json').is_file())  # the build config in a folder above
        self.assertFalse((path / 'src/lib/big.bin').exists())


class TheDiskSentenceNamesTheAreaAndTheWayOut(unittest.TestCase):
    def test_it_names_the_area_the_setting_and_that_a_path_with_no_folder_is_the_whole_project(self):
        p = Project(files=FILES)
        short = mock.patch.object(copyroom.shutil, 'disk_usage', lambda where: Little(10**12, 10**12, 10))
        with short, self.assertRaises(NoRoom) as why:
            agents.worktree(p.root, p.cfg(), 'task/T1', ['src/app/**'])
        said = str(why.exception)
        self.assertIn("the builder's area", said)
        self.assertIn('agent_area "sparse"', said)
        self.assertIn('paths with no folder of their own', said)
        self.assertIn('more free disk', said)
        self.assertIn('nothing was made', said)


class StatusCountsWhatEachKindTakes(unittest.TestCase):
    def setUp(self):
        self.p = Project(files=FILES)

    def test_the_sentence_names_the_builders_area_the_reviews_the_plan_checkers_and_the_grading_copy(self):
        lines, _ = copyroom.advice(self.p.root, small(self.p.cfg()))
        card = next(x for x in lines if x.startswith('One card needs'))
        for part in (
            "the builder's area",
            "the review's",
            'the grading copy of the whole project',
            "plan checker's area",
        ):
            self.assertIn(part, card)
        self.assertIn('an agent works in a part of it', ' '.join(lines))

    def test_a_part_is_counted_smaller_than_the_whole_and_the_plan_checkers_smaller_still(self):
        whole = copyroom.needs(self.p.cfg(), self.p.root)[0]
        part = copyroom.needs(small(self.p.cfg()), self.p.root)[0]
        self.assertLessEqual(part, whole)
        names = list(copyroom.sizes_of(self.p.root, 'HEAD', 4096))
        plan_only = copyroom.bytes_of(self.p.root, 'HEAD', self.p.cfg(), queue.plan_files(self.p.cfg()), 4096)
        self.assertLess(plan_only, sum(copyroom.sizes_of(self.p.root, 'HEAD', 4096).values()))
        self.assertTrue(names)

    def test_an_ordinary_project_is_told_as_before(self):
        lines, _ = copyroom.advice(self.p.root, self.p.cfg())
        self.assertIn('The kit gives each agent a full work area of the project', ' '.join(lines))


if __name__ == '__main__':
    unittest.main()
