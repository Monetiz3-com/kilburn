"""factory plan check: the three plan files are finished, consistent and sized before anything is built from them."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import fake  # noqa: F401  (puts scripts/ on the path)
from helpers import repo_with_origin, sh
from sfk import plan

ROOT = Path(__file__).resolve().parent.parent

BARE = """# Requirement

Users can export a report.

## Decisions made
- CSV only.

## Open questions
None.
"""
REQUIREMENT = """# Requirement

Users can export a report.

## Goal contract
- Prohibited outcome: an export that drops a row
- Environment: a laptop, no network
- Final observer: the owner opens the file in a spreadsheet
- Deciding observation: the sheet shows every row of the report and the header

## Decisions made
- CSV only.

## Open questions
None.
"""
PRD = (
    (Path(__file__).resolve().parent.parent / 'templates' / 'plan' / 'prd.md')
    .read_text()
    .split('<!-- factory-requirements:begin -->')[0]
    + """<!-- factory-requirements:begin -->
- R-1: a user can export a report as CSV
- R-2: an export of 10,000 rows finishes in 5 seconds
<!-- factory-requirements:end -->

## Architecture
A command line tool that reads rows from a file and writes the export beside it.

## Outside services
None.

## Later
None.

## Open questions
None.
"""
)
README = '# Reports\n\nExports a report as a CSV file from the command line.\n'


def task(tid, reqs=('R-1',), **kw):
    t = {
        'id': tid,
        'title': 'Export',
        'goal': 'Users can export a report.',
        'acceptance': ['export writes a CSV'],
        'paths': ['app.py'],  # a file the shared test project has: with the code map on, a path must match one
        'risk': [],
        'depends': [],
        'requirements': list(reqs),
        'must_not': 'the import code',
        'undo': 'revert the pull request',
        'size': 120,
    }
    t.update(kw)
    return t


def wave(tasks, reqs=('R-1', 'R-2')):
    return json.dumps({'wave': 1, 'requirements': list(reqs), 'tasks': tasks}, indent=2) + '\n'


GOOD = wave([task('A'), task('B', ['R-2'])])


def write(root, files):
    for name, text in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def plan_dir(tree=(), **over):
    """A plan on disk. `tree`: names that exist in git's tree and nowhere else: a Mac's disk cannot hold two names that
    differ only by case, git's tree can, and the kit reads the tree."""
    root = Path(tempfile.mkdtemp())
    files = {'docs/plan/requirement.md': REQUIREMENT, plan.PRD: PRD, 'docs/plan/wave-1.json': GOOD, 'README.md': README}
    files.update(over)
    write(root, files)
    if tree:
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        blob = (
            subprocess.run(
                ['git', '-C', str(root), 'hash-object', '-w', '--stdin'], input=b'x\n', capture_output=True, check=True
            )
            .stdout.decode()
            .strip()
        )
        for name in tree:
            subprocess.run(
                ['git', '-C', str(root), 'update-index', '--add', '--cacheinfo', '100644,%s,%s' % (blob, name)],
                check=True,
            )
    return root


class Check(unittest.TestCase):
    def problems(self, root, **kw):
        return plan.check(root, **kw)

    def test_a_finished_plan_passes(self):
        self.assertEqual(self.problems(plan_dir()), [])

    def test_the_templates_fail_until_filled_in(self):
        root = Path(tempfile.mkdtemp())
        (root / 'docs/plan').mkdir(parents=True)
        (root / 'docs/program').mkdir(parents=True)
        shutil.copy(ROOT / 'templates/plan/requirement.md', root / 'docs/plan/requirement.md')
        shutil.copy(ROOT / 'templates/plan/prd.md', root / plan.PRD)
        shutil.copy(ROOT / 'templates/plan/wave-1.json', root / 'docs/plan/wave-1.json')
        out = self.problems(root)
        for name in ('requirement.md', 'PRD.md', 'wave-1.json'):
            self.assertTrue(any(name in p for p in out), (name, out))

    def test_an_open_question_is_named_with_file_and_line(self):
        text = REQUIREMENT.replace('None.', 'Should exports include deleted rows?')
        out = self.problems(plan_dir(**{'docs/plan/requirement.md': text}))
        self.assertEqual(len(out), 1)
        self.assertIn('docs/plan/requirement.md:15:', out[0])
        self.assertIn('open question', out[0])

    def test_an_unfinished_marker_is_named_in_any_of_the_three(self):
        out = self.problems(plan_dir(**{plan.PRD: PRD.replace('## Later', 'TBD: pricing\n\n## Later')}))
        self.assertTrue(any(p.startswith('%s:' % plan.PRD) and 'unfinished' in p for p in out), out)
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': GOOD.replace('Export"', 'TODO"', 1)}))
        self.assertTrue(any('wave-1.json:' in p and 'unfinished' in p for p in out), out)

    def test_a_requirement_id_used_twice_is_refused(self):
        dup = PRD.replace(
            '<!-- factory-requirements:end -->', '- R-2: something else\n<!-- factory-requirements:end -->'
        )
        out = self.problems(plan_dir(**{plan.PRD: dup}))
        self.assertTrue(
            any(
                'R-2' in p
                and 'twice' in p
                and ':%d:' % (PRD.split('<!-- factory-requirements:end -->')[0].count('\n') + 1) in p
                for p in out
            ),
            out,
        )

    def test_an_id_that_was_on_main_and_is_gone_is_refused(self):
        tmp, repo = repo_with_origin()
        write(repo, {plan.PRD: PRD})
        sh('git', '-C', str(repo), 'add', '-A')
        sh('git', '-C', str(repo), 'commit', '-q', '-m', 'prd')
        sh('git', '-C', str(repo), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(repo), 'fetch', '-q', 'origin')
        write(repo, {plan.PRD: PRD.replace('- R-2: an export of 10,000 rows finishes in 5 seconds\n', '')})
        write(repo, {'docs/plan/requirement.md': REQUIREMENT, 'docs/plan/wave-1.json': wave([task('A')], ['R-1'])})
        write(repo, {'README.md': README})
        out = self.problems(repo, ref='origin/main')
        self.assertTrue(any('R-2' in p and 'gone' in p for p in out), out)
        # retiring it (the line stays, marked) is allowed
        write(repo, {plan.PRD: PRD.replace('- R-2: an export', '- R-2 (retired): an export')})
        self.assertEqual(self.problems(repo, ref='origin/main'), [])

    def test_a_task_with_no_or_an_unknown_requirement(self):
        w = wave([task('A', []), task('B', ['R-9']), task('C', ['R-2'])], ['R-1', 'R-2'])
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}))
        self.assertTrue(any('task A' in p and 'no requirement' in p for p in out), out)
        self.assertTrue(any('task B' in p and 'R-9' in p and 'unknown' in p for p in out), out)
        self.assertFalse(any('task C' in p for p in out), out)

    def test_a_requirement_of_the_wave_that_no_task_serves(self):
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': wave([task('A')])}))
        self.assertTrue(any('R-2' in p and 'no task serves' in p for p in out), out)

    def test_a_task_needs_a_goal_and_one_to_seven_acceptance_lines(self):
        w = wave(
            [
                task('A', goal=' '),
                task('B', ['R-2'], acceptance=[]),
                task('C', acceptance=['x shows 1'] * 8),
                task('D', acceptance=['x shows 1'] * 7),
            ]
        )
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}))
        line_a = [i for i, x in enumerate(w.splitlines(), 1) if '"id": "A"' in x][0]
        self.assertTrue(any(p.startswith('docs/plan/wave-1.json:%d:' % line_a) and 'needs goal' in p for p in out), out)
        self.assertTrue(any('task B' in p and 'acceptance' in p for p in out), out)
        self.assertTrue(any('task C' in p and 'acceptance' in p for p in out), out)
        self.assertFalse(any('task D' in p for p in out), out)

    def test_a_wave_larger_than_the_wave_size_is_refused(self):
        w = wave([task('A'), task('B', ['R-2']), task('C')])
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}), wave_size=2)
        self.assertTrue(any('wave-1.json' in p and '3 tasks' in p and 'wave size 2' in p for p in out), out)
        self.assertEqual(self.problems(plan_dir(**{'docs/plan/wave-1.json': w}), wave_size=3), [])

    def test_a_task_line_is_named(self):
        w = wave([task('A', []), task('B', ['R-2'])], ['R-1', 'R-2'])
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}))
        line = [i for i, x in enumerate(w.splitlines(), 1) if '"id": "A"' in x][0]
        self.assertTrue(any(p.startswith('docs/plan/wave-1.json:%d:' % line) for p in out), out)

    def test_a_wave_that_is_not_json_names_the_line(self):
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': '{\n  "tasks": [\n'}))
        self.assertTrue(any('wave-1.json:' in p and 'not valid JSON' in p for p in out), out)

    def test_missing_files_are_refused(self):
        root = Path(tempfile.mkdtemp())
        out = self.problems(root)
        self.assertTrue(any('requirement.md' in p and 'missing' in p for p in out))
        self.assertTrue(any('PRD.md' in p and 'missing' in p for p in out))
        self.assertTrue(any('wave' in p and 'no wave file' in p for p in out))

    def test_the_command_prints_problems_and_exits_one(self):
        root = plan_dir(**{'docs/plan/requirement.md': REQUIREMENT.replace('None.', 'what about X?')})
        sh('git', 'init', '-q', '-b', 'main', str(root))
        (root / '.factory').mkdir()
        (root / '.factory/config.json').write_text('{}')
        r = subprocess.run(
            ['python3', str(ROOT / 'scripts/factory.py'), 'plan', 'check'], cwd=root, capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('open question', r.stdout)
        self.assertIn('plan check:', r.stdout)

    def test_a_wave_the_queue_would_refuse_fails_plan_check_with_the_line(self):
        w = wave([task('A', depends=['NOPE']), task('B', ['R-2'], depends=['B']), task('A', ['R-2'])])
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}), wave_size=9)
        text = '\n'.join(out)
        self.assertIn("unknown dependency 'NOPE'", text)
        self.assertIn('dependency cycle B -> B', text)
        self.assertIn("id 'A' is used twice", text)
        line = [i for i, x in enumerate(w.splitlines(), 1) if '"id": "B"' in x][0]
        self.assertTrue(any(p.startswith('docs/plan/wave-1.json:%d:' % line) and 'cycle' in p for p in out), out)
        self.assertTrue(
            any(
                'unknown risk label' in p
                for p in self.problems(
                    plan_dir(**{'docs/plan/wave-1.json': wave([task('A', risk=['nope']), task('B', ['R-2'])])})
                )
            )
        )

    def test_a_dependency_on_a_task_of_another_wave_file_is_known(self):
        two = wave([task('C', ['R-2'], depends=['A'])], ['R-2'])
        two = two.replace('"wave": 1', '"wave": 2')
        files = {'docs/plan/wave-2.json': two, 'docs/plan/wave-1.json': wave([task('A')], ['R-1'])}
        self.assertEqual(self.problems(plan_dir(**files), wave_size=9), [])

    def test_a_wave_that_names_no_requirements_is_refused_so_coverage_is_never_skipped(self):
        w = json.dumps({'wave': 1, 'tasks': [task('A'), task('B', ['R-2'])]}, indent=2) + '\n'
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}))
        self.assertTrue(any('names no requirements' in p for p in out), out)

    def test_an_empty_acceptance_line_does_not_count_as_a_line(self):
        w = wave([task('A', acceptance=['', '  ']), task('B', ['R-2'], acceptance=['ok', ''])])
        out = self.problems(plan_dir(**{'docs/plan/wave-1.json': w}))
        self.assertTrue(any('empty acceptance line' in p and ':' in p for p in out), out)

    def test_a_retired_requirement_in_a_waves_list_says_so(self):
        prd = PRD.replace('- R-2: an export', '- R-2 (retired): an export')
        out = self.problems(plan_dir(**{plan.PRD: prd, 'docs/plan/wave-1.json': wave([task('A')])}))
        self.assertTrue(any('wave names retired requirement R-2' in p for p in out), out)
        self.assertFalse(any('no task serves' in p for p in out), out)


if __name__ == '__main__':
    unittest.main()
