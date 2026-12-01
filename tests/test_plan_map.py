"""`factory plan check` holds each task against the map of the code, through the command a person runs."""

import io
import json
import os
import sys
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import test_plan as tp

import fake  # noqa: F401  (puts scripts/ on the path)
from helpers import repo_with_origin, sh
from sfk import mergejob, plan
from sfk.common import DEFAULTS, glob_re

# `run_check` takes back what it imported when it leaves (mock.patch.dict on sys.modules). The readers are a package
# whose first import fills it with its modules: loaded here once, before any patch, a later import finds the same
# modules and not a second copy that no reader is registered in.
import readers.pyread  # noqa: E402, F401  isort: skip

FILES = {
    'src/billing/invoice.py': (4000, 'billing'),
    'src/billing/rates.py': (200, 'billing'),
    'src/web/page.py': (90, 'web'),
}


# generated files the reader did not read, at their full size: (lines, area, kind)
SKIPPED = {'src/gen/schema.py': (30000, 'billing', 'code'), 'src/gen/dump.json': (40000, 'billing', 'data')}
ROOTS = []  # the project root each question was asked for


class Reader(types.ModuleType):
    """A stand-in for `scripts/codemap` with the shape its INTERFACE.md gives: `ensure` and `matching`."""

    def ensure(self, root, rev=None):
        ROOTS.append(root)
        return 'c' * 40

    def matching(self, root, commit, patterns):
        if any('boom' in p for p in patterns):
            raise RuntimeError('the reader failed')
        sk = [
            f for p in patterns for f in SKIPPED if f == p or glob_re(p if '*' in p else p.rstrip('/') + '/**').match(f)
        ]
        hit = {
            p: [f for f in FILES if glob_re(p if '*' in p else p.rstrip('/') + '/**').match(f) or f == p]
            for p in patterns
        }
        files = {f for v in hit.values() for f in v}
        miss = [p for p in patterns if not hit[p] and not [f for f in sk if glob_re(p).match(f) or f == p]]
        return {
            'lines': sum(FILES[f][0] for f in files),
            'code_lines': sum(FILES[f][0] for f in files),
            'files': len(files),
            'areas': sorted({FILES[f][1] for f in files}),
            'by_pattern': {},
            'unmatched': miss,
            'closest': {p: 'src/billing' for p in miss if 'inovice' in p},
            'skipped_lines': sum(SKIPPED[f][0] for f in set(sk)),
            'skipped_code_lines': sum(SKIPPED[f][0] for f in set(sk) if SKIPPED[f][2] == 'code'),
            'skipped_files': len(set(sk)),
        }


def run_check(
    task_paths,
    cfg=None,
    reader=True,
    size=100,
    extra=None,
    cwd=None,
    code=None,
    claim=None,
    creates=None,
    files=None,
    gone=(),
    task_extra=None,
    ahead=None,
):
    """`factory plan check` in a project with a plan whose one task names `task_paths`; (exit code, output)."""
    import factory

    tmp, root = repo_with_origin()
    more = {k: v for k, v in (('reach', claim), ('creates', creates)) if v is not None and v != []}
    t = tp.task('A', ['R-1'], paths=task_paths, size=size, **dict(more, **(task_extra or {})))
    t2 = tp.task('B', ['R-2'], **dict({'paths': ['src/web/']}, **(extra or {})))
    tp.write(
        root,
        {
            'docs/plan/requirement.md': tp.REQUIREMENT,
            plan.PRD: tp.PRD,
            'docs/plan/wave-1.json': tp.wave([t, t2]),
            'README.md': tp.README,
            '.factory/config.json': json.dumps(dict({'project': 'existing', 'map': 'on'}, **(cfg or {}))),
        },
    )
    tp.write(root, dict(code or {}, **(files or {})))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'plan')
    if code:  # the code is on main at origin, as in an adopted project
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
        for p in gone:  # a later commit on main takes a file away
            sh('git', '-C', str(root), 'rm', '-q', p)
            sh('git', '-C', str(root), 'commit', '-q', '-m', 'Remove ' + p)
            sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    if ahead:  # a commit on the local main that origin has not got yet
        tp.write(root, ahead)
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'ahead')
    if cwd:  # run it from a temporary worktree of the project, as the queue and the grade do
        sh('git', '-C', str(root), 'worktree', 'add', '-q', '--detach', cwd, 'HEAD')
        root = Path(cwd)
    out, old = io.StringIO(), os.getcwd()
    mods = (
        {} if reader == 'real' else {'codemap': Reader('codemap')} if reader else {'codemap': None}
    )  # None: no reader
    try:
        os.chdir(str(root))
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), mock.patch.dict(sys.modules, mods):
            with redirect_stdout(out), redirect_stderr(out):
                code = factory.main(['plan', 'check'])
    finally:
        os.chdir(old)
    return code, out.getvalue()


class PlanCheckHoldsTasksAgainstTheMap(unittest.TestCase):
    def test_a_misspelt_path_is_refused_with_the_closest_folder(self):
        code, text = run_check(['src/billing/inovice/**'])
        self.assertEqual(code, 1, text)
        self.assertIn('matches no file', text)
        self.assertIn('the closest folder is src/billing', text)
        self.assertIn('If the task creates it, list it under "creates" too', text)

    def test_real_paths_pass_and_the_lines_and_areas_are_shown(self):
        code, text = run_check(['src/billing/', 'src/web/page.py'])
        self.assertEqual(code, 0, text)
        self.assertIn('task A covers 4,290 lines of existing code in 2 area(s)', text)

    def test_the_limit_refuses_above_it_and_a_higher_one_lets_it_pass(self):
        code, text = run_check(['src/billing/'], {'map_task_lines': 1000})
        self.assertEqual(code, 1, text)
        self.assertIn('may change 4,200 lines of existing code across 1 area(s)', text)
        self.assertEqual(run_check(['src/billing/'], {'map_task_lines': 5000})[0], 0)

    def test_the_limit_and_the_switch_are_read_from_main_never_from_the_change(self):
        tmp, root = repo_with_origin()
        main = json.dumps({'map': 'on', 'map_task_lines': 100})
        tp.write(root, {'.factory/config.json': main})
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'cfg')
        local = dict(DEFAULTS, map='off', map_task_lines=999999)
        got = mergejob.rules_config(root, 'HEAD', local)
        self.assertEqual((got['map'], got['map_task_lines']), ('on', 100))

    def test_with_the_map_off_nothing_changes(self):
        code, text = run_check(['src/billing/inovice/**'], {'map': 'off'})
        self.assertEqual(code, 0, text)
        self.assertNotIn('covers', text)

    def test_without_the_reader_a_map_that_is_on_refuses_and_so_does_auto_on_an_adopted_project(self):
        for cfg in ({'map': 'on'}, {'map': 'auto'}):  # the repro of an adopted project: a broken install is not silent
            code, text = run_check(['src/billing/'], cfg, reader=False)
            self.assertEqual(code, 1, (cfg, text))
            self.assertIn('code map could not be built', text)
        code, text = run_check(['src/nowhere/'], {'map': 'auto', 'project': 'new'}, reader=False)
        self.assertNotIn('code map could not be built', text)  # a new project's auto is on only while it can answer

    def test_a_mistyped_map_setting_is_refused_never_read_as_off(self):
        for word in ('On', 'yes', 'true'):
            code, text = run_check(['src/nowhere/'], {'map': word}, reader=False)
            self.assertNotEqual(code, 0, word)
            self.assertIn('map must be', text)

    def test_a_task_that_creates_files_says_where_and_a_path_not_listed_as_created_is_still_refused(self):
        creates = {'creates': ['src/web/new.py', 'src/nowhere/x.py']}
        code, text = run_check(['src/billing/'], extra=dict(creates, paths=['src/web/new.py', 'src/nowhere/x.py']))
        self.assertEqual(code, 0, text)  # a task may create a folder too: the note says where, for the plan's reviewer
        self.assertIn('"src/web/new.py" matches nothing yet (it will be created', text)
        self.assertIn('"src/nowhere/x.py" matches nothing yet (it will be created', text)
        code, text = run_check(['src/billing/'], extra={'paths': ['src/web/new.py']})  # not listed as created
        self.assertEqual(code, 1, text)
        self.assertIn('"src/web/new.py" matches no file', text)
        self.assertIn('If the task creates it, list it under "creates" too', text)

    def test_creates_is_a_list_of_paths_the_task_names(self):
        for bad in ('src/web/new.py and more', ['src/elsewhere/x.py'], [3]):
            code, text = run_check(['src/billing/'], extra={'paths': ['src/web/new.py'], 'creates': bad})
            self.assertEqual(code, 1, (bad, text))
            self.assertIn('"creates" is a list of paths the task also names', text)

    def test_with_the_map_on_and_the_reader_missing_the_plan_is_refused_and_says_so(self):
        code, text = run_check(['src/billing/'], {'map': 'on'}, reader=False)
        self.assertEqual(code, 1, text)
        self.assertIn('code map could not be built', text)

    def test_a_file_the_reader_skipped_counts_at_its_full_size(self):
        code, text = run_check(['src/gen/schema.py', 'src/web/page.py'])
        self.assertIn('task A covers 30,090 lines of existing code', text)
        self.assertEqual(run_check(['src/gen/schema.py'], {'map_task_lines': 1000})[0], 1)

    def test_a_skipped_file_counts_at_full_size_when_it_is_code_and_not_when_it_is_data(self):
        self.assertEqual(run_check(['src/gen/schema.py'], {'map_task_lines': 1000})[0], 1)  # skipped code counts
        code, text = run_check(['src/gen/dump.json'], {'map_task_lines': 1000})
        self.assertEqual(code, 0, text)  # skipped data does not, whatever its size
        self.assertIn('covers 0 lines', text)

    def test_one_task_the_reader_cannot_answer_for_does_not_hide_another_tasks_refusal(self):
        for setting in ('auto', 'on'):
            for first in (['src/boom/**'], ['src/billing/inovice/**']):  # the failing task first, then second
                other = ['src/billing/inovice/**'] if first[0].endswith('boom/**') else ['src/boom/**']
                code, text = run_check(first, {'map': setting}, extra={'paths': other})
                self.assertEqual(code, 1, text)
                self.assertIn('"src/billing/inovice/**" matches no file', text)

    def test_the_map_is_asked_for_in_the_project_even_when_the_plan_is_checked_in_a_temporary_worktree(self):
        import tempfile

        del ROOTS[:]
        wt = os.path.join(tempfile.mkdtemp(), 'w')
        code, text = run_check(['src/billing/'], cwd=wt)
        self.assertEqual(code, 0, text)
        self.assertTrue(ROOTS and all(r != wt and not r.startswith(wt) for r in ROOTS), (ROOTS, wt))


class TheMergeJobGradeReadsTheSettingsFromMain(unittest.TestCase):
    def test_a_plan_over_the_limit_is_refused_though_the_local_settings_say_otherwise(self):
        from test_mergejob import README_TEXT

        from repo_helpers import Project

        p = Project(
            {'project': 'existing', 'map': 'on', 'map_task_lines': 100, 'owner_approval': 'every', 'owners': ['o']},
            files={'README.md': README_TEXT},
        )
        wave = tp.wave([tp.task('A', ['R-1'], paths=['src/billing/']), tp.task('B', ['R-2'], paths=['src/web/'])])
        p.pr('1.p', {'docs/plan/requirement.md': tp.REQUIREMENT, plan.PRD: tp.PRD, 'docs/plan/wave-1.json': wave})
        local = json.loads((p.root / '.factory/config.json').read_text())
        local.update(map='off', map_task_lines=999999)  # what a change (or a copy of the settings) would like to say
        (p.root / '.factory/config.json').write_text(json.dumps(local))
        with mock.patch.dict(sys.modules, {'codemap': Reader('codemap')}):
            out = p.run()[0][0]
        self.assertIn('grade failed: plan check:', out)
        self.assertIn('may change 4,200 lines', out)


if __name__ == '__main__':
    unittest.main()
