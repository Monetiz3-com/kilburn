"""One file per PR for shared files (K1): two PRs that change different code never conflict."""

import copy
import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from _paths import slow

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import factory  # noqa: E402
from kitkeeping import fragments

from helpers import repo_with_origin, sh  # noqa: E402
from sfk.common import DEFAULTS, FactoryError  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
CFG = {'fragments': copy.deepcopy(DEFAULTS['fragments'])}
ROWS = {'fragments': dict(copy.deepcopy(DEFAULTS['fragments']), rows=[{'dir': 'learn', 'into': 'L.md', 'prefix': 'L'}])}
TABLE = (
    '# Learnings\n\n| Id | Learning | Where it stands |\n|---|---|---|\n'
    '| L41 | One. | Covered. |\n| L42 | Two. | Not. |\n\nEnd.\n'
)
LOG = """# Changelog

## [Unreleased]

### Added
- Old entry.

## [0.3.0]

### Added
- Released entry.
"""


def git(root, *args):
    return sh('git', '-C', str(root), *args)


def commit(root, msg, files=(), remove=()):
    for name, text in dict(files).items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    for name in remove:
        git(root, 'rm', '-q', name)
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', msg)
    return git(root, 'rev-parse', 'HEAD')


@slow
class Repo(unittest.TestCase):
    def setUp(self):
        _, self.root = repo_with_origin()
        commit(self.root, 'changelog', {'CHANGELOG.md': LOG, 'b.py': 'y = 1\n'})
        self.base = git(self.root, 'rev-parse', 'HEAD')

    def branch(self, name, files=(), remove=()):
        git(self.root, 'checkout', '-q', '-b', name, self.base)
        head = commit(self.root, name, files, remove)
        git(self.root, 'checkout', '-q', self.base)
        return head

    def test_two_prs_with_fragments_never_conflict_after_one_merges(self):
        a = self.branch('pr-a', {'app.py': 'x = 2\n', 'changes/pr-a.md': '### Added\n- A.\n'})
        b = self.branch('pr-b', {'b.py': 'y = 2\n', 'changes/pr-b.md': '### Fixed\n- B.\n'})
        self.assertEqual(fragments.check(self.root, CFG, self.base, a), [])
        self.assertEqual(fragments.check(self.root, CFG, self.base, b), [])
        git(self.root, 'checkout', '-q', '-b', 'main2', self.base)
        git(self.root, 'merge', '-q', '--no-edit', a)
        git(self.root, 'merge', '-q', '--no-edit', b)  # raises on a conflict
        self.assertTrue((self.root / 'changes' / 'pr-b.md').exists())

    def test_the_same_two_prs_editing_the_changelog_do_conflict(self):
        # the failure K1 removes: both append under the same heading
        a = self.branch(
            'pr-a', {'app.py': 'x = 2\n', 'CHANGELOG.md': LOG.replace('- Old entry.', '- Old entry.\n- A.')}
        )
        b = self.branch('pr-b', {'b.py': 'y = 2\n', 'CHANGELOG.md': LOG.replace('- Old entry.', '- Old entry.\n- B.')})
        git(self.root, 'checkout', '-q', '-b', 'main2', self.base)
        git(self.root, 'merge', '-q', '--no-edit', a)
        with self.assertRaises(subprocess.CalledProcessError):
            git(self.root, 'merge', '-q', '--no-edit', b)
        git(self.root, 'merge', '--abort')
        why = fragments.check(self.root, CFG, self.base, b)
        self.assertEqual(len(why), 1)
        self.assertIn('CHANGELOG.md is shared', why[0])
        self.assertIn('changes/', why[0])

    def test_a_release_pr_may_edit_the_changelog(self):
        git(self.root, 'checkout', '-q', '-b', 'with-frag', self.base)
        commit(self.root, 'frag', {'changes/pr-a.md': '### Added\n- A.\n', 'changes/README.md': 'about\n'})
        base = git(self.root, 'rev-parse', 'HEAD')
        fragments.render(self.root, CFG, out=lambda *_: None)
        head = commit(self.root, 'release')
        self.assertEqual(fragments.check(self.root, CFG, base, head), [])
        self.assertIn('- A.', (self.root / 'CHANGELOG.md').read_text())
        self.assertTrue((self.root / 'changes' / 'README.md').exists())

    def test_mutant_a_release_that_also_adds_a_fragment_is_refused(self):
        git(self.root, 'checkout', '-q', '-b', 'with-frag', self.base)
        base = commit(self.root, 'frag', {'changes/pr-a.md': '### Added\n- A.\n'})
        fragments.render(self.root, CFG, out=lambda *_: None)
        head = commit(self.root, 'release and sneak', {'changes/new.md': '- new\n'})
        why = ' '.join(fragments.check(self.root, CFG, base, head))
        self.assertIn('CHANGELOG.md is shared', why)
        self.assertIn('changes/pr-a.md is already on main', why)

    def test_editing_only_the_readme_of_changes_is_not_a_release(self):
        head = self.branch('pr-a', {'CHANGELOG.md': LOG + '\nx\n', 'changes/README.md': 'a\n'}, remove=())
        self.assertEqual(len(fragments.check(self.root, CFG, self.base, head)), 1)

    def test_the_cli_exits_1_on_a_shared_edit_and_0_otherwise(self):
        bad = self.branch('bad', {'CHANGELOG.md': LOG + '- x\n'})
        good = self.branch('good', {'changes/good.md': '- x\n'})
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(factory, 'project_root', lambda: self.root):
            self.assertEqual(factory.main(['fragments', 'check', '--base', self.base, '--head', bad]), 1)
            self.assertEqual(factory.main(['fragments', 'check', '--base', self.base, '--head', good]), 0)
        self.assertIn('PROBLEM CHANGELOG.md is shared', out.getvalue())

    def released(self, files, render=True, edit=None):
        """A branch with `files` as fragments, then a release commit on top; returns (base, head)."""
        git(self.root, 'checkout', '-q', '-b', 'with-frag', self.base)
        base = commit(self.root, 'frag', files)
        if render:
            fragments.render(self.root, ROWS, out=lambda *_: None)
        else:
            for name in files:
                git(self.root, 'rm', '-q', name)
        if edit:
            edit()
        return base, commit(self.root, 'release')

    def test_mutant_a_release_that_drops_another_entry_is_refused(self):
        def drop():
            p = self.root / 'CHANGELOG.md'
            p.write_text(p.read_text().replace('- Old entry.\n', ''))

        base, head = self.released({'changes/pr-a.md': '### Added\n- A.\n'}, edit=drop)
        why = fragments.check(self.root, ROWS, base, head)
        self.assertEqual(len(why), 1)
        self.assertIn('not exactly the render', why[0])

    def test_mutant_a_release_that_removes_fragments_without_folding_them_is_refused(self):
        base, head = self.released({'changes/pr-a.md': '### Added\n- A.\n'}, render=False)
        self.assertIn('CHANGELOG.md is unchanged', fragments.check(self.root, ROWS, base, head)[0])

    def test_mutant_a_release_that_slips_in_an_entry_or_a_code_change_is_refused(self):
        def slip():
            p = self.root / 'CHANGELOG.md'
            p.write_text(p.read_text().replace('- A.', '- A.\n- Unreviewed.'))
            (self.root / 'b.py').write_text('y = 3\n')

        base, head = self.released({'changes/pr-a.md': '### Added\n- A.\n'}, edit=slip)
        why = fragments.check(self.root, ROWS, base, head)
        self.assertEqual(len(why), 2, why)
        self.assertTrue(any('b.py is neither' in w for w in why))
        self.assertTrue(any('not exactly the render' in w for w in why))

    def test_mutant_a_release_that_adds_any_other_line_even_a_heading_is_refused(self):
        def cut():
            p = self.root / 'CHANGELOG.md'
            p.write_text(p.read_text().replace('## [Unreleased]\n', '## [Unreleased]\n\n## [0.4.0]\n'))

        base, head = self.released({'changes/pr-a.md': '### Added\n- A.\n'}, edit=cut)
        self.assertEqual(len(fragments.check(self.root, ROWS, base, head)), 1)

    def test_fragments_are_add_only(self):
        git(self.root, 'checkout', '-q', '-b', 'landed', self.base)
        base = commit(self.root, 'landed', {'changes/a.md': '- A.\n', 'changes/b.md': '- B.\n'})
        edit = commit(self.root, 'edit', {'changes/a.md': '- A, reworded.\n', 'app.py': 'x = 1\n'})
        why = fragments.check(self.root, CFG, base, edit)
        self.assertEqual(len(why), 1)
        self.assertIn('changes/a.md is already on main', why[0])
        drop = commit(self.root, 'drop and add', {'changes/c.md': '- C.\n'}, remove=['changes/b.md'])
        self.assertIn('changes/b.md is already on main', ' '.join(fragments.check(self.root, CFG, edit, drop)))


@slow
class Rows(unittest.TestCase):
    """Numbered rows (learnings): unnumbered files, numbered at release."""

    def setUp(self):
        _, self.root = repo_with_origin()
        commit(self.root, 'table', {'L.md': TABLE, 'CHANGELOG.md': LOG})
        self.base = git(self.root, 'rev-parse', 'HEAD')

    def branch(self, name, files):
        git(self.root, 'checkout', '-q', '-b', name, self.base)
        head = commit(self.root, name, files)
        git(self.root, 'checkout', '-q', self.base)
        return head

    def test_two_prs_adding_learnings_never_conflict_and_render_numbers_them_in_name_order(self):
        a = self.branch('a', {'learn/b-second.md': 'Where it stands: Not.\nLearning: B, fields reversed.\n'})
        b = self.branch('b', {'learn/a-first.md': 'Learning: A.\nWhere it stands: Covered.\n'})
        self.assertEqual(fragments.check(self.root, ROWS, self.base, a), [])
        git(self.root, 'checkout', '-q', '-b', 'main2', self.base)
        git(self.root, 'merge', '-q', '--no-edit', a)
        git(self.root, 'merge', '-q', '--no-edit', b)
        merged = git(self.root, 'rev-parse', 'HEAD')
        self.assertEqual(fragments.render(self.root, ROWS, out=lambda *_: None), 2)
        text = (self.root / 'L.md').read_text()
        self.assertIn(
            '| L42 | Two. | Not. |\n| L43 | A. | Covered. |\n| L44 | B, fields reversed. | Not. |\n\nEnd.', text
        )
        self.assertEqual(sorted(p.name for p in (self.root / 'learn').glob('*')), [])
        head = commit(self.root, 'release')
        self.assertEqual(fragments.check(self.root, ROWS, merged, head), [])

    def test_mutant_any_non_release_edit_of_the_learnings_table_is_refused(self):
        for new in ('| L42 | Two. | Not. |\n| L43 | X. | Y. |', '| L42 | Two. | Covered now. |'):
            head = self.branch('t%d' % len(new), {'L.md': TABLE.replace('| L42 | Two. | Not. |', new)})
            why = fragments.check(self.root, ROWS, self.base, head)
            self.assertEqual(len(why), 1, new)
            self.assertIn('L.md is shared', why[0])

    def test_mutant_a_new_learning_that_carries_a_number_is_refused(self):
        for name, text in (('learn/L43-x.md', 'Learning: X.\n'), ('learn/x.md', 'Id: L43\nLearning: X.\n')):
            head = self.branch(name.replace('/', '-'), {name: text})
            self.assertIn('carries a number', ' '.join(fragments.check(self.root, ROWS, self.base, head)), name)

    def test_rows_must_be_objects(self):
        with self.assertRaises(FactoryError):
            fragments.row_settings({'fragments': {'rows': [{'dir': 'x'}]}})


TWO = {'learn/b.md': 'Learning: B.\nWhere it stands: Not.\n', 'learn/a.md': 'Learning: A.\nWhere it stands: Yes.\n'}
ROWS_AFTER = TABLE.replace('| L42 | Two. | Not. |', '| L42 | Two. | Not. |\n| L43 | A. | Yes. |\n| L44 | B. | Not. |')
LOG_AFTER = LOG.replace('- Old entry.', '- Old entry.\n- C.')


def release(deleted, outputs, extra=()):
    """problems() for a release deleting `deleted` (base texts) and writing `outputs`, as pure (status, path) rows."""
    base = dict(deleted, **{'L.md': TABLE, 'CHANGELOG.md': LOG})
    rows = [('D', p) for p in deleted] + [('M', p) for p in outputs] + list(extra)
    return fragments.problems(rows, ROWS, base.get, dict(outputs).get)


@slow
class LearningRelease(unittest.TestCase):
    """The ten learning-release cases of the K1 PIN, pure."""

    def test_1_two_learnings_take_the_next_two_numbers_in_name_order_with_exact_text(self):
        self.assertEqual(release(TWO, {'L.md': ROWS_AFTER}), [])

    def test_2_one_release_covers_both_pairs(self):
        both = dict(TWO, **{'changes/c.md': '### Added\n- C.\n'})
        self.assertEqual(release(both, {'L.md': ROWS_AFTER, 'CHANGELOG.md': LOG_AFTER}), [])

    def test_3_omitting_a_deleted_learning_is_refused(self):
        self.assertEqual(len(release(TWO, {'L.md': ROWS_AFTER.replace('| L44 | B. | Not. |\n', '')})), 1)

    def test_4_altering_a_learnings_text_is_refused(self):
        self.assertEqual(len(release(TWO, {'L.md': ROWS_AFTER.replace('| A. |', '| A, improved. |')})), 1)

    def test_5_wrong_or_out_of_order_numbers_are_refused(self):
        swapped = ROWS_AFTER.replace('L43 | A.', 'Lx').replace('L44 | B.', 'L43 | B.').replace('Lx', 'L44 | A.')
        self.assertEqual(len(release(TWO, {'L.md': swapped})), 1)
        self.assertEqual(len(release(TWO, {'L.md': ROWS_AFTER.replace('L43', 'L61').replace('L44', 'L62')})), 1)

    def test_6_a_learning_release_that_changes_an_unrelated_file_is_refused(self):
        why = release(TWO, {'L.md': ROWS_AFTER}, extra=[('M', 'b.py')])
        self.assertEqual(len(why), 1)
        self.assertIn('b.py is neither', why[0])

    def test_7_a_release_that_modifies_a_landed_learning_or_fragment_is_refused(self):
        for path in ('learn/a.md', 'changes/old.md'):
            why = release({'learn/b.md': TWO['learn/b.md']}, {'L.md': ROWS_AFTER}, extra=[('M', path)])
            self.assertTrue(why, path)

    def test_8_a_learning_deleted_with_no_change_to_the_table_is_refused(self):
        self.assertEqual(len(release(TWO, {})), 1)

    def test_9_a_table_change_with_no_learning_deleted_is_refused(self):
        why = release({'changes/c.md': '### Added\n- C.\n'}, {'CHANGELOG.md': LOG_AFTER, 'L.md': ROWS_AFTER})
        self.assertEqual(len(why), 1)
        self.assertIn('no file under learn/ was deleted', why[0])

    def test_10_a_learning_folded_into_the_changelog_is_refused(self):
        log = LOG.replace('- Old entry.', '- Old entry.\n- Learning: A.\n- Where it stands: Yes.')
        self.assertTrue(release({'learn/a.md': TWO['learn/a.md']}, {'CHANGELOG.md': log}))


@slow
class HoldR1(unittest.TestCase):
    """Path framing, output iff deletion, strict learning fields.
    Real Git throughout: a landed source file is changed, deleted or added under an awkward name."""

    NAMES = ('changes/é.md', 'changes/tab\tname.md', 'changes/new\nline.md')

    def setUp(self):
        _, self.root = repo_with_origin()
        files = {n: '### Added\n- %d.\n' % i for i, n in enumerate(self.NAMES)}
        files.update({'CHANGELOG.md': LOG, 'docs/LEARNINGS.md': TABLE})
        self.base = commit(self.root, 'landed', files)

    def head(self, files=(), remove=()):
        git(self.root, 'checkout', '-q', '--detach', self.base)
        return commit(self.root, 'pr', files, remove)

    def cli(self, head):
        with redirect_stdout(io.StringIO()) as o, mock.patch.object(factory, 'project_root', lambda: self.root):
            code = factory.main(['fragments', 'check', '--base', self.base, '--head', head])
        return code, o.getvalue()

    def test_path_framing_modifying_or_deleting_an_awkwardly_named_landed_fragment_is_refused(self):
        self.assertEqual([p for _, p in fragments.changed(self.root, self.base, self.head({'x.py': '1\n'}))], ['x.py'])
        for name in self.NAMES:
            edit = self.head({name: '### Added\n- changed.\n'})
            why = fragments.check(self.root, CFG, self.base, edit)
            self.assertTrue(any(name + ' is already on main' in w for w in why), (name, why))
            self.assertEqual(self.cli(edit)[0], 1, name)
            drop = self.head(remove=[name])  # seen as a fragment deletion, so held to the release rule
            why = fragments.check(self.root, CFG, self.base, drop)
            self.assertEqual(
                why,
                ['1 file(s) deleted from changes/ but CHANGELOG.md is unchanged; a release renders them into it'],
                name,
            )
            self.assertEqual(self.cli(drop)[0], 1, name)

    def test_path_framing_a_numbered_learning_under_an_awkward_name_is_refused(self):
        for name in ('docs/learnings/L43-é.md', 'docs/learnings/L43\tx.md', 'docs/learnings/L43\nx.md'):
            head = self.head({name: 'Learning: X.\nWhere it stands: Y.\n'})
            self.assertIn('carries a number', ' '.join(fragments.check(self.root, CFG, self.base, head)), name)
            self.assertEqual(self.cli(head)[0], 1, name)

    def test_output_iff_deletion_deleting_an_empty_fragment_with_the_changelog_unchanged_is_refused(self):
        base = self.head({'changes/empty.md': '\n'})
        git(self.root, 'checkout', '-q', '--detach', base)
        head = commit(self.root, 'release', remove=['changes/empty.md'])
        why = fragments.check(self.root, CFG, base, head)
        self.assertEqual(len(why), 1)
        self.assertIn('CHANGELOG.md is unchanged', why[0])

    def test_output_iff_deletion_an_empty_fragment_is_refused_when_added_and_by_render(self):
        head = self.head({'changes/empty.md': '\n\n'})
        self.assertIn('render nothing', ' '.join(fragments.check(self.root, CFG, self.base, head)))
        with self.assertRaises(FactoryError):
            fragments.render(self.root, CFG, out=lambda *_: None)

    def test_learning_fields_reversed_fields_bind_by_name_and_render_in_the_right_columns(self):
        self.head({'docs/learnings/z.md': 'Where it stands: NOT COVERED.\nLearning: The lesson.\n'})
        for n in self.NAMES:  # keep this render to the learning alone
            (self.root / n).unlink()
        fragments.render(self.root, CFG, out=lambda *_: None)
        self.assertIn('| L43 | The lesson. | NOT COVERED. |', (self.root / 'docs/LEARNINGS.md').read_text())

    def test_learning_fields_duplicate_unknown_missing_or_lossy_fields_are_refused_before_anything_changes(self):
        bad = {
            'duplicate field': 'Learning: First.\nLearning: Second.\nWhere it stands: Y.\n',
            'unknown field': 'Learning: X.\nWhere it stands: Y.\nOwner: Z.\n',
            "missing field 'Where it stands'": 'Learning: X.\n',
            'not `Field: value` on one line': 'Learning: X\n  continued.\nWhere it stands: Y.\n',
            'without edge spaces or `|`': 'Learning: a | b\nWhere it stands: Y.\n',
        }
        for why, text in bad.items():
            head = self.head({'docs/learnings/x.md': text})
            self.assertIn(why, ' '.join(fragments.check(self.root, CFG, self.base, head)), why)
            log = (self.root / 'CHANGELOG.md').read_text()
            with self.assertRaises(FactoryError):
                fragments.render(self.root, CFG, out=lambda *_: None)
            self.assertEqual((self.root / 'docs/LEARNINGS.md').read_text(), TABLE, why)  # nothing was written
            self.assertEqual((self.root / 'CHANGELOG.md').read_text(), log, why)
            self.assertTrue(all((self.root / n).exists() for n in self.NAMES), why)  # nothing was deleted
            self.assertTrue((self.root / 'docs/learnings/x.md').exists(), why)

    def test_learning_fields_a_release_that_drops_a_duplicate_field_is_refused(self):
        base = self.head({'docs/learnings/x.md': 'Learning: First.\nLearning: Second.\nWhere it stands: Y.\n'})
        git(self.root, 'checkout', '-q', '--detach', base)
        lossy = TABLE.replace('| L42 | Two. | Not. |', '| L42 | Two. | Not. |\n| L43 | Second. | Y. |')
        head = commit(self.root, 'release', {'docs/LEARNINGS.md': lossy}, remove=['docs/learnings/x.md'])
        self.assertIn('duplicate field', ' '.join(fragments.check(self.root, CFG, base, head)))


@slow
class Fold(unittest.TestCase):
    def test_entries_go_under_their_heading_in_unreleased_only(self):
        out = fragments.fold(LOG, {'Added': ['- New.'], 'Fixed': ['- Bug.']})
        unreleased = out.split('## [0.3.0]')[0]
        self.assertIn('- Old entry.\n- New.', unreleased)
        self.assertIn('### Fixed\n- Bug.', unreleased)
        self.assertEqual(out.split('## [0.3.0]')[1], LOG.split('## [0.3.0]')[1])

    def test_text_without_a_heading_is_changed(self):
        self.assertEqual(fragments.parse('- plain\n'), {'Changed': ['- plain']})
        self.assertEqual(fragments.parse('### Added\n- a\n  more\n\n'), {'Added': ['- a', '  more']})

    def test_no_unreleased_section_is_an_error(self):
        with self.assertRaises(FactoryError):
            fragments.fold('# Changelog\n', {'Added': ['- a']})

    def test_shared_must_be_a_list(self):
        with self.assertRaises(FactoryError):
            fragments.settings({'fragments': {'shared': 'CHANGELOG.md'}})


@slow
class KitPlan(unittest.TestCase):
    """The kit kept its v0.3 plan one row per file (a record in docs/history/plan-v0.3); its CI runs the check."""

    def test_design_has_no_task_table_and_every_row_has_its_file(self):
        self.assertNotIn('| Phase | Id | Task |', (KIT / 'docs' / 'DESIGN.md').read_text())
        rows = sorted((KIT / 'docs' / 'history' / 'plan-v0.3').glob('FK-*.md'))
        self.assertGreater(len(rows), 60)
        for f in rows:
            r = fragments.read_row(f.read_text())
            self.assertEqual(r['Id'], f.stem, f)
            self.assertEqual(set(r), {'Phase', 'Id', 'Task', 'Status', 'Done when'}, f)

    def test_the_table_prints_and_escapes_pipes(self):
        t = fragments.table(KIT, 'docs/history/plan-v0.3')
        self.assertTrue(t.startswith('| Phase | Id | Task | Status | Done when |\n'))
        self.assertIn('`db init\\|check\\|stats`', t)

    def test_ci_runs_the_check(self):
        ci = (KIT / '.github' / 'workflows' / 'ci.yml').read_text()
        self.assertIn('fragments check --base "origin/$GITHUB_BASE_REF"', ci)
        self.assertTrue((KIT / 'docs' / 'learnings' / 'README.md').exists())
        self.assertIn(
            {'dir': 'docs/learnings', 'into': 'docs/LEARNINGS.md', 'prefix': 'L'}, DEFAULTS['fragments']['rows']
        )


if __name__ == '__main__':
    unittest.main()
