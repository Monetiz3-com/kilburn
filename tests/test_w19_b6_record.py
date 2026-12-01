"""What adoption lands about a large project is bounded and ranked, and nothing in it grows with the
square of the documents. Through the real record (`adopt.as_is`, `adopt.write`) and the page's reading of it."""

import copy
import json
import os
import sys
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write
from sfk import page


def project(copies=4800, spread=300):
    """Five thousand documents: most are byte-for-byte copies or snapshots, `spread` in one area name missing files and
    one in an earlier-named area does too."""
    tmp, root = repo_with_origin()
    files = {'src/app.py': 'x = 1\n', 'docs/aaa/one.md': 'See `src/gone-a.py`.\n'}
    for i in range(spread):
        files['docs/zzz/d%03d.md' % i] = 'Document %d. See `src/gone-%d.py`.\n' % (i, i)
    for i in range(copies):
        files['docs/archive/copy-%04d.md' % i] = 'Copy. See `src/gone-copy.py`.\n'
    for i in range(copies // 10):
        files['docs/__snapshots__/s%04d.md' % i] = 'Snapshot %d. See `src/gone-snap-%d.py`.\n' % (i, i)
    write(root, files)
    commit_all(root, 'a generated project')
    git_(root, 'push', '-q', 'origin', 'main')
    return root


class Record(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'})
        cls.env.start()
        cls.cfg = copy.deepcopy(CFG)
        cls.root = project()
        cls.facts = adopt.as_is(cls.root, cls.cfg, FakeGitHub())

    @classmethod
    def tearDownClass(cls):
        cls.env.stop()

    def lines(self):
        return len(json.dumps(adopt.stored(self.facts), indent=1, sort_keys=True).splitlines())

    def test_the_record_that_lands_is_a_few_hundred_lines_not_thousands(self):
        self.assertLess(self.lines(), 400)

    def test_copies_and_snapshots_are_told_once_with_a_count(self):
        counted = self.facts['documents_counted']
        self.assertEqual((counted['copies'], counted['generated']), (4799, 480))
        self.assertEqual(counted['own'], 1 + 300 + 1)  # and the first of the copies, which is the project's own words
        self.assertTrue(all('copy' not in d['path'] or d['path'].endswith('0000.md') for d in self.facts['documents']))

    def test_the_findings_are_grouped_by_area_and_the_ten_are_not_the_first_ten_by_name(self):
        groups = self.facts['disagreements']
        self.assertEqual([(g['area'], g['count']) for g in groups[:2]], [('docs/zzz', 300), ('docs/aaa', 1)])
        git_(self.root, 'checkout', '-q', 'main')
        adopt.write(self.root, self.cfg, FakeGitHub(), self.facts)
        sha = commit_all(self.root, 'the record')
        about = [m for m in page.adopt_matters(self.root, sha) if 'documents' in m or 'names' in m]
        self.assertTrue(about[0].startswith('300 documents in docs/zzz'), about[:2])  # not docs/aaa, first by name

    def test_without_the_copy_detection_the_record_is_the_size_of_the_project(self):
        with mock.patch.object(adopt, 'generated_or_copied', lambda files: {}):
            big = adopt.as_is(self.root, self.cfg, FakeGitHub())
        self.assertGreater(big['disagreements_counted']['findings'], 5000)  # every copy was a finding of its own

    def test_without_the_grouping_the_record_lists_every_finding(self):
        with (
            mock.patch.object(adopt, 'GROUPS', 100000),
            mock.patch.object(adopt, 'grouped', lambda rows: (rows, len(rows))),
        ):
            big = adopt.as_is(self.root, self.cfg, FakeGitHub())
        self.assertGreater(len(json.dumps(adopt.stored(big), indent=1).splitlines()), 400)


class Scale(unittest.TestCase):
    def test_ten_times_the_documents_take_about_ten_times_as_long(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

        def work(n):
            """How many calls (Python and C) the record makes for n documents: a count, so no other process can change
            it, as it changes a wall clock; the process's own CPU time fails too (a first try did: shared cores slow it
            as well, 18x where 10x is right)."""
            tmp, root = repo_with_origin()
            files = {'src/app.py': 'x = 1\n'}
            for i in range(n):
                files['docs/d%05d.md' % i] = 'T%d is %s. See `src/gone-%d.py`.\n' % (i % 50, ('done', 'open')[i % 2], i)
            write(root, files)
            commit_all(root, 'docs')
            git_(root, 'push', '-q', 'origin', 'main')
            calls = [0]

            def count(frame, event, arg):
                calls[0] += event in ('call', 'c_call')

            sys.setprofile(count)
            try:
                adopt.documents(root, copy.deepcopy(CFG), 'origin/main')
            finally:
                sys.setprofile(None)
            return calls[0]

        small, big = min(work(300) for _ in range(2)), work(3000)
        self.assertLess(big, small * 15, 'ten times the documents took %.1f times as many calls' % (big / small))


class TheProjectsOwnOddities(unittest.TestCase):
    """C7: the adopted project's own names that clash by case, and its own scheduled jobs, are told with a count and
    stop nothing of the factory's."""

    def test_a_case_clash_outside_the_plans_files_is_information_and_inside_them_is_a_problem(self):
        import test_plan

        from sfk import plan

        root = test_plan.plan_dir(tree=['src/Util.py', 'src/util.py', 'lib/Make.txt', 'lib/make.txt'])  # git's tree
        self.assertEqual([x for x in plan.check(root) if 'letter case' in x], [])
        said = []
        plan.case_note(root) and said.append(plan.case_note(root))
        self.assertIn('2 names that differ from another only by letter case', said[0])
        clash = test_plan.plan_dir(tree=['docs/tasks/T1/spec.md', 'docs/tasks/t1/spec.md'])
        self.assertTrue([x for x in plan.check(clash) if 'letter case' in x])

    def test_plan_check_prints_the_count_as_information_and_still_passes(self):
        import test_plan

        from sfk import plan

        root = test_plan.plan_dir(tree=['src/Util.py', 'src/util.py'])
        real = plan.git  # the fetch is not made; the tree is read
        quiet = lambda r, *a, **k: real(r, *a, **k) if a[0] == 'ls-files' else mock.Mock()  # noqa: E731
        with (
            mock.patch.object(plan, 'check_cfg', lambda *a, **k: plan.check(root)),
            mock.patch.object(plan, 'git', quiet),
        ):
            lines = []
            plan.run(root, {'main': 'main'}, out=lines.append)
        self.assertTrue(any(x.startswith('info') and 'letter case' in x for x in lines), lines)
        self.assertFalse(any('PROBLEM' in x and 'letter case' in x for x in lines), lines)

    def test_the_projects_scheduled_jobs_are_information_with_a_count_and_no_problem(self):
        import tempfile
        from pathlib import Path

        from onboarding import setup

        root = Path(tempfile.mkdtemp())
        wf = root / '.github' / 'workflows'
        wf.mkdir(parents=True)
        for i in range(7):
            (wf / ('job%d.yml' % i)).write_text("on:\n  schedule:\n    - cron: '0 9 * * 1-5'\n")
        said = []
        self.assertEqual(setup.timer_problems(root, said.append, True), 0)
        self.assertTrue(said[0].startswith('info') and '7 workflows' in said[0], said[0])
        self.assertFalse(any('PROBLEM' in x for x in said))
        self.assertEqual(len(said), 1 + setup.TIMERS_SHOWN + 1)  # the count, the first few, and how many more
        problems = []  # a new project's timer is still the factory's problem
        self.assertEqual(setup.timer_problems(root, problems.append), 7)
        self.assertTrue(all(x.startswith('PROBLEM') for x in problems))

    def test_doctor_and_the_end_of_set_up_tell_an_adopted_projects_timers_as_information(self):
        import tempfile
        from pathlib import Path

        from onboarding import setup

        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'tick.yml').write_text("on:\n  schedule:\n    - cron: '0 9 * * 1-5'\n")
        for project, problems in (('existing', 0), ('new', 1)):
            for just_set_up in (False, True):
                said = []
                cfg = dict(CFG, project=project, repo='acme/widgets')
                setup.doctor(cfg, said.append, root, just_set_up)
                timers = [x for x in said if 'tick.yml' in x]
                self.assertEqual(len([x for x in timers if x.startswith('PROBLEM')]), problems, (project, said))
                self.assertEqual(len([x for x in timers if x.startswith('info')]), 1 - problems, (project, said))


if __name__ == '__main__':
    unittest.main()
