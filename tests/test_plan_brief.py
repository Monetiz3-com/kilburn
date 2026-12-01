"""`factory plan brief`: what the planner reads before it cuts tasks, through the command a person runs."""

import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

import test_plan as tp

import fake  # noqa: F401  (puts scripts/ on the path)
from helpers import repo_with_origin, sh
from sfk import plan

PRD = tp.PRD.replace('a user can export a report as CSV', 'a user can post a ledger entry (spec: docs/functional/a.md)')
TRACE = {
    'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'}]},
    'R-2': {'nothing_exists': 'rows, seconds'},
}
GLOSSARY = 'unrelated: a word nobody here uses\nledger: the book where every entry is posted\n'
FILES = {
    'docs/plan/requirement.md': tp.REQUIREMENT,
    plan.PRD: PRD,
    'docs/plan/trace.json': json.dumps(TRACE),
    'src/billing/ledger.py': 'def post_entry(x):\n    return x\n',
    '.factory/packs/team/glossary.md': GLOSSARY,
    '.factory/lessons.md': '# Lessons\n\n## Spec\n- Name the files first.\n\n## Build\n- Run the tests.\n',
    '.factory/config.json': json.dumps({'map': 'off'}),
}


def brief(args=(), files=None, after=None, notes=False, local=None):
    """`factory plan brief` in a project whose main holds `files`: (exit code, output)."""
    import factory

    tmp, root = repo_with_origin()
    tp.write(root, dict(FILES, **(files or {})))
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'plan')
    sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    if notes:  # a note on main about the ledger file, from a commit already in the history
        sha = sh('git', '-C', str(root), 'rev-parse', '--short=12', 'HEAD').strip()
        tp.write(
            root,
            {
                '.factory/notes.md': '- Posting is not idempotent. (card #4; files src/billing/ledger.py; commit %s)\n'
                % sha
            },
        )
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'notes')
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'main')
    if local:  # a commit here that origin/main does not have: the brief never reads it
        tp.write(root, local)
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'local')
    tp.write(root, after or {})  # a change nobody committed: the brief never reads it
    out, old = io.StringIO(), os.getcwd()
    try:
        os.chdir(str(root))
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(out):
            code = factory.main(['plan', 'brief', *args])
    finally:
        os.chdir(old)
    return code, out.getvalue()


class TheBrief(unittest.TestCase):
    def test_it_holds_the_requirements_the_trace_the_lessons_and_the_words_used_in_the_requirements_first(self):
        code, text = brief()
        self.assertEqual(code, 0, text)
        self.assertIn('R-1: a user can post a ledger entry', text)
        self.assertIn('1 of 2 requirements are traced to code that exists', text)
        self.assertIn('R-1: src/billing/ledger.py: def post_entry(x):', text)
        self.assertIn('- Name the files first.', text)
        self.assertNotIn('Run the tests', text)  # the build section is for the builder
        self.assertLess(text.index('ledger: the book'), text.index('unrelated: a word'))
        self.assertIn("the project's own rules", text)
        self.assertIn('no map is kept', text)

    def test_with_the_map_on_it_names_the_areas_the_trace_touches_with_their_size(self):
        files = {
            '.factory/config.json': json.dumps({'map': 'on'}),
            'src/billing/pyproject.toml': '[project]\nname = "billing"\n',
            'src/billing/ledger.py': 'def post_entry(x):\n    return x\n',
        }
        _, text = brief(files=files)
        self.assertIn('## The areas the trace names\nsrc__billing (src/billing): 2 files', text)
        self.assertNotIn('no map is kept', text)

    def test_one_requirement_asked_for_is_the_one_traced(self):
        _, text = brief(['R-2'], notes=True)
        self.assertNotIn('R-1: a user can post', text)
        self.assertIn('1 are new', text)
        self.assertNotIn('Posting is not idempotent', text)  # the note is about R-1's file
        self.assertIn('Posting is not idempotent', brief(['R-1'], notes=True)[1])

    def test_the_brief_is_cut_to_a_bounded_text_and_says_how_many_lines_went(self):
        lessons = '## Spec\n' + ''.join('- lesson %d\n' % i for i in range(300))
        many = ''.join('- R-%d: thing %d\n' % (i, i) for i in range(10, 70))
        prd = PRD.replace('- R-2:', many + '- R-2:')
        glossary = ''.join('term%03d: meaning %d\n' % (i, i) for i in range(100))
        files = {'.factory/lessons.md': lessons, plan.PRD: prd, '.factory/packs/team/glossary.md': glossary}
        _, text = brief(files=files)
        self.assertLessEqual(len(text.splitlines()), 150)
        self.assertRegex(text, r'\(\d+ more lines were cut\)')
        self.assertIn('and 22 more requirements are not shown', text)
        self.assertNotIn('R-2: an export', text)

    def test_a_requirement_that_is_not_in_the_plan_is_refused(self):
        code, text = brief(['R-9'])
        self.assertNotEqual(code, 0, text)

    def test_the_glossary_is_read_from_main_never_from_the_working_tree(self):
        _, text = brief(after={'.factory/packs/team/glossary.md': 'invented: a word added after main\n'})
        self.assertNotIn('invented', text)
        self.assertIn('ledger: the book', text)

    def test_a_local_commit_that_main_does_not_have_is_never_read(self):
        other = PRD.replace('post a ledger entry', 'post a secret entry')
        local = {plan.PRD: other, '.factory/packs/team/glossary.md': 'invented: a local word\n'}
        _, text = brief(local=local)
        self.assertIn('post a ledger entry', text)
        self.assertNotIn('secret entry', text)
        self.assertNotIn('invented', text)

    def test_a_requirement_and_a_lesson_that_hold_a_key_are_withheld(self):
        key = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        prd = PRD.replace('post a ledger entry', 'post an entry with token %s' % key)
        lessons = '## Spec\n- never paste %s here\n' % key
        _, text = brief(files={plan.PRD: prd, '.factory/lessons.md': lessons})
        self.assertNotIn(key, text)
        self.assertEqual(text.count('(withheld: names or paths)'), 2)

    def test_a_long_glossary_is_cut_and_the_brief_says_how_much(self):
        many = ''.join('term%03d: meaning %d\n' % (i, i) for i in range(200))
        _, text = brief(files={'.factory/packs/team/glossary.md': many})
        self.assertIn('and 160 more terms are not shown', text)
        self.assertLessEqual(len(text.splitlines()), 150)

    def test_a_glossary_line_with_a_key_is_never_shown(self):
        key = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        _, text = brief(files={'.factory/packs/team/glossary.md': 'secret: the token is %s\n' % key})
        self.assertNotIn(key, text)  # the pack reader leaves the file out, and `pack check` names it


if __name__ == '__main__':
    unittest.main()
