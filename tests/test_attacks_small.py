"""Small checks for rules that were only words. Each is driven
through the real entry (`doctor`, the queue, the tree itself) and stays as a test."""

import ast
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_owner_messages import assert_plain, problems

from fake import CFG
from helpers import fake_bin, repo_with_origin
from repo_helpers import Project
from sfk import plan, queue
from sfk.common import DEFAULTS

KIT = Path(__file__).resolve().parent.parent

GH = r"""
case "$*" in
  *"api -X GET user"*) case "$GH_TOKEN" in b*) echo '{"login":"bot-build"}';; r*) echo '{"login":"bot-review"}';;
                       x*) echo '{"login":"bot-review2"}';; *) echo '{"login":"wrong"}';; esac ;;
  *"collaborators/bot-build/permission"*) echo '{"permission":"PERM"}' ;;
  *"collaborators/"*) echo '{"permission":"write"}' ;;
  *"api -X GET repos/acme/widgets"|*"api -X GET repos/acme/widgets "*) echo '{"private": PRIVATE}' ;;
  *"/protection"*) echo '{}' ;;
  *"page=1"*) printf '[]\n' ;;
  *) echo "unexpected $*" >&2; exit 1 ;;
esac
"""


class DoctorOnTheRepository(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        mock.patch.dict(
            os.environ, {'FACTORY_BUILDER_TOKEN': 'b1', 'FACTORY_REVIEWER_TOKEN': 'r1', 'FACTORY_REVIEWER2_TOKEN': 'x1'}
        ).start()
        self.addCleanup(mock.patch.stopall)

    def doctor(self, perm='write', private='true', cfg=None):
        bins = fake_bin(self.tmp, 'gh', GH.replace('PERM', perm).replace('PRIVATE', private))
        fake_bin(self.tmp, 'codex', 'echo ok')
        fake_bin(self.tmp, 'claude', 'echo ok')
        lines = []
        with mock.patch.dict(os.environ, {'PATH': bins + ':/usr/bin:/bin'}):
            setup.doctor(dict(copy.deepcopy(CFG), mode='practice', **(cfg or {})), out=lines.append, root=self.root)
        return lines

    def test_an_agent_account_with_admin_rights_is_a_problem_in_words(self):
        found = [m for m in problems(self.doctor(perm='admin')) if 'more' in m and 'builder' in m]
        self.assertEqual(len(found), 1, found)
        assert_plain(self, found)

    def test_an_agent_account_with_write_rights_only_is_not(self):
        self.assertEqual([m for m in problems(self.doctor()) if 'builder' in m and 'more' in m], [])

    def test_a_repository_address_that_differs_from_the_settings_is_a_problem_in_words(self):
        subprocess.run(
            ['git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'https://example.test/other/place.git']
        )
        found = [m for m in problems(self.doctor()) if 'other/place' in m]
        self.assertEqual(len(found), 1, found)
        self.assertIn('acme/widgets', found[0])
        assert_plain(self, found)

    def test_a_repository_address_that_matches_is_not_a_problem(self):
        subprocess.run(
            ['git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'ssh://example.test/acme/widgets.git']
        )
        self.assertEqual([m for m in problems(self.doctor()) if 'address' in m], [])

    def test_doctor_says_whether_the_repository_is_private_and_what_hosted_checks_cost(self):
        private = [x for x in self.doctor(private='true') if 'private' in x and 'hosted checks' in x]
        public = [x for x in self.doctor(private='false') if 'public' in x and 'hosted checks' in x]
        self.assertEqual(len(private), 1, private)
        self.assertEqual(len(public), 1, public)
        self.assertIn('minutes', private[0])
        self.assertIn('read them before you rely on them', public[0])
        self.assertNotIn('free', public[0])


class TheQueueAndThePlanCheck(unittest.TestCase):
    def test_the_queue_passes_the_project_kind_to_the_plan_check(self):
        p = Project(files={plan.REQUIREMENT: 'x\n'})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        seen = {}

        def check(*a, **k):
            seen['project'] = k.get('project', a[5] if len(a) > 5 else None)
            return []

        with mock.patch.object(plan, 'check', check):
            queue.plan_in_use_problems(p.root, dict(p.cfg(), project='new'))
        self.assertEqual(seen.get('project'), 'new')


class ThePlanCheckAtSize(unittest.TestCase):
    """A whole checkout of main is not made for an answer already known, and one a stopped pass left
    behind is swept."""

    def project(self):
        p = Project(files={plan.REQUIREMENT: 'x\n'})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        return p

    def test_main_is_checked_out_once_for_as_long_as_it_does_not_move(self):
        p = self.project()
        adds = []
        real = queue.git

        def counting(root, *args, **kw):
            adds.append(args[:2]) if args[:2] == ('worktree', 'add') else None
            return real(root, *args, **kw)

        with mock.patch.object(queue, 'git', counting):
            first = queue.plan_in_use_problems(p.root, p.cfg())
            second = queue.plan_in_use_problems(p.root, p.cfg())
            self.assertEqual(len(adds), 1, adds)
            self.assertEqual(first, second)
            p.main_commit('plan changes', {plan.PRD: 'y\n'})
            queue.plan_in_use_problems(p.root, p.cfg())
            self.assertEqual(len(adds), 2, adds)  # main moved: checked again
            with mock.patch.object(queue, 'kit_identity', lambda: 'a newer kit'):
                queue.plan_in_use_problems(p.root, p.cfg())  # the kit was updated: its rules may say more
            self.assertEqual(len(adds), 3, adds)

    def seen_in_the_checkout(self, p, files=None):
        """What the plan check is given: whether the plan's files and the project's code are in its folder, and what git
        lists there."""
        from sfk.common import git

        seen = {}

        def check(tree, ref, cfg, notes=None):
            tree = Path(tree)
            seen['plan'] = (tree / plan.PRD).is_file() and (tree / 'README.md').is_file()
            seen['code'] = (tree / 'code' / 'big.bin').exists()
            seen['listed'] = 'code/big.bin' in git(tree, 'ls-files', '-z').stdout.split('\0')
            return []

        with mock.patch.object(plan, 'check_cfg', check):
            queue.plan_in_use_problems(p.root, p.cfg())
        return seen

    def test_the_plan_check_is_given_the_plans_files_and_none_of_the_projects_code(self):
        p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a product\n', 'code/big.bin': 'x' * 100000})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        seen = self.seen_in_the_checkout(p)
        self.assertEqual(seen, {'plan': True, 'code': False, 'listed': True})  # git still names every file

    def test_removal_if_the_whole_project_were_checked_out_the_code_would_be_there(self):
        p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a product\n', 'code/big.bin': 'x' * 100000})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        with mock.patch.object(queue, 'plan_files', lambda cfg: ['/*']):
            self.assertTrue(self.seen_in_the_checkout(p)['code'])

    def waves_seen(self, p, folder):
        """Whether the plan check's tree holds a wave file in `folder` (and the other plan files), when main has one."""
        seen = {}

        def check(tree, ref, cfg, notes=None):
            tree = Path(tree)
            seen['wave'] = (tree / folder / 'wave-1.json').is_file() if folder else (tree / 'wave-1.json').is_file()
            seen['code'] = (tree / 'code' / 'big.bin').exists()
            return []

        with mock.patch.object(plan, 'check_cfg', check):
            problems = queue.plan_in_use_problems(p.root, dict(p.cfg(), wave_dir=folder or '.'))
        return seen, problems

    def test_a_plan_folder_with_a_bracket_a_backslash_a_space_or_the_root_still_has_its_wave_files_in_the_tree(self):
        for folder in ('pl[an]', 'pl\\an', 'a plan', '#plan', 'wild*', ''):
            with self.subTest(folder=folder):
                name = (folder + '/' if folder else '') + 'wave-1.json'
                p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a\n', 'code/big.bin': 'x' * 1000})
                p.main_commit('plan', {plan.PRD: 'x\n', name: '{}\n'})
                seen, problems = self.waves_seen(p, folder)
                self.assertEqual((seen, problems), ({'wave': True, 'code': False}, []))

    def test_removal_a_folder_written_raw_into_the_list_misses_its_wave_files(self):
        raw = lambda cfg: ['/README.md', '/pl[an]/', '/docs/program/', '/docs/tasks/']  # noqa: E731
        p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a\n'})
        p.main_commit('plan', {plan.PRD: 'x\n', 'pl[an]/wave-1.json': '{}\n'})
        with mock.patch.object(queue, 'plan_files', raw):
            self.assertFalse(self.waves_seen(p, 'pl[an]')[0]['wave'])

    def test_a_plan_folder_that_is_only_stars_is_refused_with_a_sentence_and_none_is_checked_out(self):
        for folder in ('*', '**', '/*'):
            p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a\n'})
            p.main_commit('plan', {plan.PRD: 'x\n'})
            got = queue.plan_in_use_problems(p.root, dict(p.cfg(), wave_dir=folder))
            self.assertFalse(list((p.root / '.factory' / 'work').glob('plan-*')))
            self.assertEqual(len(got), 1)
            self.assertIn('would be the whole project', got[0])

    def peak(self, strip):
        """The files of the project's code that exist, at each moment the plan check's git calls end: the project's own
        code must never be written at any of them (the disk peak the partial tree is for)."""
        from sfk.common import git as real

        p = Project(files={plan.REQUIREMENT: 'x\n', 'README.md': 'a\n', 'code/big.bin': 'x' * 1000})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        calls, written = [], []

        def spy(cwd, *args, **kw):
            args = tuple(a for a in args if not (strip and a == '--no-checkout'))
            r = real(cwd, *args, **kw)
            calls.append(args)
            if args[:2] == ('worktree', 'add'):
                tree = Path(args[-2])
                written.append((tree / 'code' / 'big.bin').exists())
            return r

        with mock.patch.object(plan, 'check_cfg', lambda *a, **k: []), mock.patch.object(queue, 'git', spy):
            queue.plan_in_use_problems(p.root, p.cfg())
        return calls, written

    def test_the_tree_is_made_with_no_checkout_so_no_file_of_the_code_is_ever_written(self):
        calls, written = self.peak(strip=False)
        add = next(c for c in calls if c[:2] == ('worktree', 'add'))
        self.assertIn('--no-checkout', add)
        self.assertLess(calls.index(add), next(i for i, c in enumerate(calls) if c[:1] == ('sparse-checkout',)))
        self.assertEqual(written, [False])

    def test_removal_without_no_checkout_the_whole_project_is_written_first_and_shrunk_after(self):
        self.assertEqual(self.peak(strip=True)[1], [True])

    def test_a_checkout_left_by_a_pass_that_was_stopped_is_swept_and_a_recent_one_is_not(self):
        import os
        import time

        p = self.project()
        base = p.root / '.factory' / 'work'
        old, recent = base / 'plan-old', base / 'plan-recent'
        for d in (old, recent):
            d.mkdir(parents=True)
        os.utime(str(old), (time.time() - 7200,) * 2)
        queue.plan_in_use_problems(p.root, p.cfg())
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())  # another pass may be using it

    def test_a_folder_of_another_project_or_user_in_the_shared_temporary_folder_is_never_touched(self):
        import os
        import tempfile
        import time

        other = Path(tempfile.mkdtemp(prefix='factory-plan-'))  # the name the plan check used to give its folders
        self.addCleanup(shutil.rmtree, str(other), ignore_errors=True)
        os.utime(str(other), (time.time() - 7200,) * 2)
        queue.plan_in_use_problems(self.project().root, {**CFG})
        self.assertTrue(other.exists())

    def test_a_folder_that_is_gone_between_the_listing_and_the_look_is_skipped(self):
        p = self.project()
        base = p.root / '.factory' / 'work'
        base.mkdir(parents=True)
        (base / 'plan-gone').symlink_to(base / 'nowhere')  # listed, and its stat fails as if another pass removed it
        self.assertEqual(queue.plan_in_use_problems(p.root, p.cfg()), queue.plan_in_use_problems(p.root, p.cfg()))

    def test_plan_checks_of_one_project_at_once_do_not_stop_each_other(self):
        import threading

        p = self.project()
        base = (
            p.cfg()
        )  # read once, here: the helper's own `git fetch` runs outside the kit's git lock, and beside another
        failed = []  # thread's `worktree add` it fails on a half-made worktree ('bad object worktrees/plan-.../HEAD')

        def check(n):
            try:
                for i in range(3):
                    queue.plan_in_use_problems(p.root, dict(base, wave_size=n * 10 + i + 1))  # no kept answer to reuse
            except BaseException as e:  # noqa: BLE001
                failed.append(e)

        threads = [threading.Thread(target=check, args=(n,)) for n in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(failed, [])


class ThePlanChecksCheckoutNames(unittest.TestCase):
    def test_two_checks_of_one_project_in_flight_at_once_are_recorded_under_two_names_of_their_own(self):
        import threading

        p = Project(files={plan.REQUIREMENT: 'x\n'})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        inside = threading.Barrier(2, timeout=60)  # both checks are running, both checkouts exist
        seen = []

        def check(root, ref, cfg):
            inside.wait()
            seen.append(sorted(d.name for d in (p.root / '.git' / 'worktrees').iterdir()))
            inside.wait()
            return []

        def run(n):
            queue.plan_in_use_problems(p.root, dict(p.cfg(), wave_size=n + 1))  # another setting: no kept answer

        with mock.patch.object(plan, 'check_cfg', check):
            threads = [threading.Thread(target=run, args=(n,)) for n in range(2)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        names = seen[0]
        self.assertEqual(len(names), 2, seen)  # two checkouts at once
        self.assertTrue(all(n.startswith('plan-') for n in names), names)  # each named for its own pass, never `w`


class PlanChecksInSeparateProcesses(unittest.TestCase):
    """A smoke test, not the proof: the runner's loop and the machine's loop are two processes on one computer. A race
    may or may not show on a given run; what holds the rule is ThePlanChecksCheckoutNames below, which cannot vary."""

    CODE = (
        'import sys\n'
        'from sfk import queue, common\n'
        'cfg = common.merge(common.DEFAULTS, {"repo": "acme/x"})\n'
        'n = int(sys.argv[2])\n'
        'for i in range(3):\n'
        '    queue.plan_in_use_problems(sys.argv[1], dict(cfg, wave_size=n * 10 + i + 1))\n'
    )

    def test_six_passes_at_once_on_one_project_none_stops_another(self):
        p = Project(files={plan.REQUIREMENT: 'x\n'})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        env = dict(os.environ, PYTHONPATH=str(Path(_paths.__file__).resolve().parent.parent / 'scripts'))
        failed = []
        for _ in range(4):  # a race: many rounds
            procs = [
                subprocess.Popen(
                    [sys.executable, '-c', self.CODE, str(p.root), str(n)],
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                for n in range(6)
            ]
            for proc in procs:
                _, err = proc.communicate(timeout=300)
                if proc.returncode:
                    failed.append(err.strip().splitlines()[-1:])
        self.assertEqual(failed, [])


class AWorktreeLockHeldByAProcessThatDied(unittest.TestCase):
    def test_a_lock_held_when_its_process_is_killed_does_not_hold_the_next_pass(self):
        import signal
        import time

        p = Project(files={plan.REQUIREMENT: 'x\n'})
        p.main_commit('plan', {plan.PRD: 'x\n'})
        lock = p.root / '.git' / 'factory-git.lock'
        holder = subprocess.Popen(
            [
                sys.executable,
                '-c',
                'import fcntl, os, sys, time\n'
                'fd = os.open(sys.argv[1], os.O_CREAT | os.O_RDWR)\n'
                'fcntl.flock(fd, fcntl.LOCK_EX)\n'
                'print("held", flush=True)\n'
                'time.sleep(600)\n',
                str(lock),
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(holder.stdout.close)
        self.addCleanup(holder.kill)
        self.assertEqual(holder.stdout.readline().strip(), 'held')
        holder.send_signal(signal.SIGKILL)  # no chance to release it: the system must
        holder.wait(timeout=10)
        end = time.monotonic() + 120
        queue.plan_in_use_problems(p.root, p.cfg())  # would wait for ever on a lock a timer guessed about
        self.assertLess(time.monotonic(), end)


class Defaults(unittest.TestCase):
    def test_the_default_number_of_builders_is_two(self):
        self.assertEqual(DEFAULTS['parallel'], 2)


SOURCES = {  # the settings the code reads are all of it: the core and the packages beside it
    f: Path(f).read_text() for folder in _paths.CODE_FOLDERS for f in glob.glob(str(KIT / 'scripts' / folder / '*.py'))
}
SOURCES[str(KIT / 'scripts' / 'factory.py')] = (KIT / 'scripts' / 'factory.py').read_text()
WAITING = set(  # rows written once, ahead of the tasks that read them (each task takes its names out of this set)
    'agent_surfaces surface_choice deploy_goes_live deploy_goes_live_by agent_deny deploy_handling destructive_reach '
    'kit_setup fresh_old_files fresh_old_bytes keep_file_lines plan_requirements_max'.split()
)
INTERNAL = {
    '_tars',
    '_site',
    '_other_family',
    '_wrapper',
    '_home',
    '_project_tests',
    '_profiles',
    '_levels',  # the levels the probe found working, put on a run's settings by the runner
    '_tried',
    '_unknown',  # the names of the keys the door of `fresh` read around
}  # set by the code itself while it runs, never by the owner


def keys_read():
    out = set()
    for text in SOURCES.values():
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.Subscript) and isinstance(n.value, (ast.Name, ast.Attribute)):
                who = n.value.id if isinstance(n.value, ast.Name) else n.value.attr
                if who in ('cfg', 'config') and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str):
                    out.add(n.slice.value)
            if (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr == 'get'
                and isinstance(n.func.value, (ast.Name, ast.Attribute))
                and n.args
                and isinstance(n.args[0], ast.Constant)
                and isinstance(n.args[0].value, str)
            ):
                who = n.func.value.id if isinstance(n.func.value, ast.Name) else n.func.value.attr
                if who in ('cfg', 'config'):
                    out.add(n.args[0].value)
    return out


class Settings(unittest.TestCase):
    def test_every_setting_the_code_reads_has_a_default(self):
        self.assertEqual(sorted(keys_read() - set(DEFAULTS) - INTERNAL), [])

    def test_every_default_is_read_by_some_code(self):
        unread = [
            k
            for k in DEFAULTS
            if k not in WAITING
            and sum(len(re.findall(r'[\'"]%s[\'"]' % re.escape(k), t)) for t in SOURCES.values()) < 2
        ]
        self.assertEqual(unread, [])


class TheDocumentsAreNotStale(unittest.TestCase):
    def test_the_learn_module_does_not_say_the_merge_job_does_not_call_the_lessons_check_yet(self):
        text = (KIT / 'scripts' / 'sfk' / 'learn.py').read_text()
        self.assertNotIn('it does not call it yet', text)

    def test_the_flow_table_does_not_say_the_change_command_is_not_built(self):
        proof = json.loads((KIT / 'docs' / 'flow-proof.json').read_text())
        gaps = [g for s in proof['steps'] for g in s.get('gaps', [])] if 'steps' in proof else str(proof)
        self.assertNotIn('T14', ' '.join(gaps) if isinstance(gaps, list) else gaps)


if __name__ == '__main__':
    unittest.main()
