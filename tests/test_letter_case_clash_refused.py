"""A change whose merged tree would hold two names that differ only by letter case (at any folder level) is refused
by the merge job, in words, on every operating system and before any command of the change runs: a Mac keeps one of
the two, and the grade there would read a tree git on GitHub does not hold. A pair main already holds is its own (said
by the plan check and doctor), not a reason to refuse a change that does not add one. Real git, the real merge job."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_plan
from onboarding import setup
from test_mergejob import FEATURE, Project, manifest

from helpers import FOLDS_CASE, folds_case
from sfk import plan


class FoldedNames(unittest.TestCase):
    def test_names_at_any_level_that_differ_only_by_case_are_paired_with_the_first(self):
        found = plan.folded(['a/B/x', 'a/b/y', 'C', 'c/z', 'same/one', 'same/two'])
        self.assertEqual(found, [('a/b', 'a/B'), ('c', 'C')])

    def test_a_composed_accent_and_a_decomposed_one_are_one_name_to_a_mac(self):
        composed, decomposed = 'caf\u00e9.md', 'cafe\u0301.md'
        self.assertEqual(
            plan.folded(['src/' + composed, 'src/' + decomposed]), [('src/' + composed, 'src/' + decomposed)]
        )

    def test_one_name_alone_or_twice_is_no_clash(self):
        self.assertEqual(plan.folded(['a/b', 'a/b', 'a/c']), [])


@unittest.skipIf(folds_case(), FOLDS_CASE)
class TheMergeJobRefusesANewClash(unittest.TestCase):
    def setUp(self):
        self.marker = Path(tempfile.mkdtemp()) / 'ran'
        self.p = Project({'test_cmd': 'touch "%s"' % self.marker}, files=FEATURE)

    def test_a_change_that_adds_the_other_spelling_of_a_name_on_main_is_refused_before_any_command_runs(self):
        self.p.main_commit('a document', {'src/Notes.md': 'old\n'})
        self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/notes.md': 'new\n'})
        lines, _ = self.p.run()
        said = ' '.join(lines)
        self.assertIn('differ only by case or accent form', said)
        self.assertIn('src/Notes.md', said)
        self.assertIn('src/notes.md', said)
        self.assertFalse(self.marker.exists(), 'a command of the change ran')

    def test_the_other_spelling_of_a_frozen_document_is_refused_though_no_rule_names_it(self):
        p = Project(
            {'test_cmd': 'touch "%s"' % self.marker, 'frozen_docs': ['docs/frozen.md']},
            files=dict(manifest('T1', ['docs/**'], 'true'), **{'docs/frozen.md': 'as it was\n'}),
        )
        p.pr('T1', {'docs/Frozen.md': 'as the change would have it\n'})  # on a Mac this IS docs/frozen.md
        said = ' '.join(p.run()[0])
        self.assertIn('docs/frozen.md and docs/Frozen.md differ only by case or accent form', said)
        self.assertFalse(self.marker.exists())

    def test_the_same_accent_written_two_ways_is_refused_before_any_command_runs(self):
        self.p.main_commit('a document', {'src/caf\u00e9.md': 'old\n'})
        self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/cafe\u0301.md': 'new\n'})
        said = ' '.join(self.p.run()[0])
        self.assertIn('differ only by case or accent form', said)
        self.assertFalse(self.marker.exists())

    def test_deleting_a_frozen_document_and_adding_its_other_spelling_is_refused_by_the_frozen_rule(self):
        p = Project(
            {'test_cmd': 'touch "%s"' % self.marker, 'frozen_docs': ['docs/frozen.md']},
            files=dict(manifest('T1', ['docs/**'], 'true'), **{'docs/frozen.md': 'as it was\n'}),
        )
        p.pr('T1', {'docs/Frozen.md': 'the same, written over\n', 'docs/frozen.md': None})
        said = ' '.join(p.run()[0])
        self.assertIn('docs/frozen.md is a document you asked the factory never to touch', said)  # this rule speaks
        self.assertNotIn('accent form', said)  # the merged tree holds one name: the tree rule has nothing to say
        self.assertFalse(self.marker.exists())

    def test_a_rename_by_case_of_a_document_no_rule_guards_is_graded(self):
        p = Project(
            {'test_cmd': 'touch "%s"' % self.marker},
            files=dict(manifest('T1', ['docs/**'], 'true'), **{'docs/notes.md': 'a\n'}),
        )
        p.pr('T1', {'docs/Notes.md': 'a\n', 'docs/notes.md': None})
        self.assertNotIn('accent form', ' '.join(p.run()[0]))
        self.assertTrue(self.marker.exists())  # the merged tree holds one of the two names: nothing is refused

    def test_a_folder_that_differs_only_by_case_is_refused_too(self):
        self.p.main_commit('a folder', {'src/Docs/a.md': 'old\n'})
        self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/docs/b.md': 'new\n'})
        said = ' '.join(self.p.run()[0])
        self.assertIn('differ only by case or accent form', said)
        self.assertFalse(self.marker.exists())

    def test_the_same_change_without_the_clash_is_graded(self):
        self.p.main_commit('a document', {'src/Notes.md': 'old\n'})
        self.p.pr('T1', {'src/feature.txt': 'done\n', 'src/other.md': 'new\n'})
        self.p.run()
        self.assertTrue(self.marker.exists(), 'the change was not graded')

    def test_a_pair_main_already_holds_does_not_refuse_a_change_that_adds_none(self):
        self.p.main_commit('a pair', {'src/Notes.md': 'a\n', 'src/notes.md': 'b\n'})
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        said = ' '.join(self.p.run()[0])
        self.assertNotIn('only by case or accent form', said)
        self.assertTrue(self.marker.exists())


class TheProjectsOwnPairIsToldNotRefused(unittest.TestCase):
    def test_doctor_names_the_pair_a_project_already_holds(self):
        from fake import CFG

        root = test_plan.plan_dir(tree=['src/Notes.md', 'src/notes.md'])
        said = []
        with (
            mock.patch.object(setup, 'timer_problems', return_value=0),
            mock.patch.object(setup, 'check_setup', return_value=0),
        ):
            setup.doctor(dict(CFG), said.append, root=root)
        self.assertTrue(any('differ' in x and 'only by letter case' in x for x in said), said)


if __name__ == '__main__':
    unittest.main()


def fold_folder(root):
    """What a disk that folds case holds of a checkout that holds both spellings of a name: one file, the other is gone
    (git's own tree still has both)."""
    import os
    import shutil
    import unicodedata

    for here, dirs, files in os.walk(str(root)):
        if '.git' in dirs:
            dirs.remove('.git')
        seen = set()
        for name in sorted(dirs + files):
            key = unicodedata.normalize('NFD', name).casefold()
            if key in seen:
                path = os.path.join(here, name)
                shutil.rmtree(path) if os.path.isdir(path) and not os.path.islink(path) else os.unlink(path)
                (dirs if name in dirs else files).remove(name)
            seen.add(key)


class OnADiskThatFoldsCase(TheMergeJobRefusesANewClash):
    """The same cases on a disk simulated as a Mac's: in the test, a write to a name that differs only by case from a
    file already there lands on that file, and in the checkout the merge job works in, only one of the two spellings is
    left once the change is merged in. The clash is then in git's tree and nowhere in the folder: a merge job that read
    the folder and not `ls-tree` would merge the change, and these cases would fail."""

    def setUp(self):
        import repo_helpers
        from sfk import mergejob

        real = repo_helpers.write
        real_links = mergejob.links_out

        def folding(root, files):
            for name, text in files.items():
                here = Path(root, name).parent
                like = [f for f in here.iterdir()] if here.is_dir() else []
                mine = next((f.name for f in like if f.name.casefold() == Path(name).name.casefold()), None)
                real(root, {str(Path(name).parent / (mine or Path(name).name)): text})

        def folded_checkout(path, *a, **kw):
            fold_folder(path)
            return real_links(path, *a, **kw)

        for patch in (
            mock.patch.object(repo_helpers, 'write', folding),
            mock.patch.object(mergejob, 'links_out', folded_checkout),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        super().setUp()
