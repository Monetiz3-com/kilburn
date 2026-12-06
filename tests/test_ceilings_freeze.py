"""`factory ceilings`: the size ceilings as they must read after a release, printed from the counts of a commit, written
by one command, and held at the release commit by a marker file. Each case runs the command through `factory.main` on a
throwaway git repository that stands for the kit. Nothing here runs in a real account."""

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from maintainers import ceilings

KIT = Path(__file__).resolve().parent.parent
MAIL = 'tester' + '@' + 'tests.invalid'  # built in two parts: no address is written in a tracked file
ENV = dict(os.environ, GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL=MAIL, GIT_COMMITTER_NAME='a', GIT_COMMITTER_EMAIL=MAIL)

RULE = (
    '5. **Small.** words\n'
    '   Where code lives: a rule in words, which a release keeps.\n'
    '   - core: Ceiling decided: 500 lines, by us, in a review, because it was.\n'
    '   - tools: Ceiling decided: 100 lines, by us, in a review, because it was small.\n'
    '   - tools: Ceiling raised: 300 lines, by us, in a later review, because it grew.\n'
    '   - extra: Ceiling decided: 250 lines, by us, in a review, because it was.\n'
    '6. **One name.** more words\n'
)


def plain_package():
    """A package whose ceiling neither this tree nor main has raised: the tests below grow one and need the ceiling that
    binds it to be the one its decided line states (an owner's raise of a package would move the line it is held to)."""
    import test_ceilings

    here = test_ceilings.raises((test_ceilings.KIT / 'CONTRIBUTING.md').read_text())
    there = test_ceilings.raises(test_ceilings.main_contributing() or '')
    for name in ('reporting', 'codemap', 'inbox', 'readers', 'teampack'):
        if name not in here and name not in there:
            return name
    raise AssertionError('every package these tests may grow has a raised ceiling: name another')


class Kit:
    def __init__(self, sizes, rule=RULE):
        self.root = Path(tempfile.mkdtemp())
        self.git('init', '-q')
        self.set(sizes)
        (self.root / 'CONTRIBUTING.md').write_text(rule)
        self.commit()

    def git(self, *a):
        return subprocess.run(['git', '-C', str(self.root)] + list(a), check=True, capture_output=True, env=ENV)

    def set(self, sizes):
        """`sizes`: {path under scripts/: lines}; a package has an __init__.py among them."""
        for rel, n in sizes.items():
            p = self.root / 'scripts' / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('x = 1\n' * n)

    def commit(self):
        self.git('add', '.')
        self.git('commit', '-qm', 'c')
        return self.git('rev-parse', 'HEAD').stdout.decode().strip()

    def command(self, *args):
        out, old = io.StringIO(), os.getcwd()
        try:
            os.chdir(str(self.root))
            with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}), redirect_stdout(out):
                code = factory.main(['ceilings', *args])
        finally:
            os.chdir(old)
        return code, out.getvalue()


SIZES = {'factory.py': 40, 'sfk/__init__.py': 1, 'sfk/a.py': 58, 'tools/__init__.py': 1, 'tools/b.py': 100,
         'extra/__init__.py': 0, 'extra/sub/c.py': 201}  # fmt: skip


class WhatItPrints(unittest.TestCase):
    def test_each_folder_is_counted_and_rounded_up_to_the_next_hundred_and_a_raised_history_is_one_line(self):
        code, text = Kit(SIZES).command()
        self.assertEqual(code, 0, text)
        self.assertEqual(ceilings.counts(Kit(SIZES).root), {'core': 99, 'tools': 101, 'extra': 201})
        lines = text.replace('\n     ', ' ').splitlines()
        self.assertEqual([x.split(':')[0] for x in lines], ['   - core', '   - extra', '   - tools'])
        self.assertIn('core: Ceiling decided: 100 lines', lines[0])  # 99 -> 100
        self.assertIn('because it held 99 when the work landed: the next hundred above.', lines[0])
        self.assertIn('tools: Ceiling decided: 200 lines', lines[2])  # 101 -> 200
        self.assertNotIn('raised', text)

    def test_a_count_that_is_a_hundred_stays_and_no_number_rises_above_the_ceiling_that_stands(self):
        kit = Kit({'factory.py': 100, 'sfk/__init__.py': 0, 'extra/__init__.py': 0, 'extra/c.py': 249})
        text = kit.command()[1].replace('\n     ', ' ')
        self.assertIn('core: Ceiling decided: 100 lines', text)  # exactly a hundred
        self.assertIn('extra: Ceiling decided: 250 lines', text)  # 249 rounds to 300 but 250 stands: never above it

    def test_the_count_is_of_the_commit_and_not_of_a_file_only_on_this_computer(self):
        kit = Kit(SIZES)
        kit.set({'sfk/a.py': 500})  # not committed
        self.assertEqual(ceilings.counts(kit.root)['core'], 99)
        self.assertIn('core: Ceiling decided: 100 lines', kit.command()[1])


OWNER_RULE = (
    '5. **Small.** words\n'
    '   - core: Ceiling decided: 50 lines, by us, in a review, because it was.\n'
    '   - core: Ceiling raised: 150 lines, by the owner, in a decision, because the count showed more was needed.\n'
    '6. **One name.** more words\n'
)


class AnOwnersRaiseOfAFolderMainLists(unittest.TestCase):
    """The core's ceiling is raised by the owner's own line beside the decided one; the raise stands until a release."""

    def test_the_raised_number_is_the_one_that_stands_and_the_release_writes_one_line_at_or_under_it(self):
        kit = Kit(
            {'factory.py': 40, 'sfk/__init__.py': 0, 'sfk/a.py': 59}, rule=OWNER_RULE
        )  # 99 lines: over 50, under 150
        self.assertEqual(ceilings.stands(OWNER_RULE), {'core': 150})
        code, text = kit.command('--write')
        self.assertEqual(code, 0, text)
        written = (kit.root / 'CONTRIBUTING.md').read_text()
        self.assertEqual(written.count('- core:'), 1, written)  # the owner's line is not carried past the release
        self.assertIn('core: Ceiling decided: 100 lines', written.replace('\n     ', ' '))

    def test_a_count_between_the_rounded_number_and_the_raised_one_is_capped_at_the_raised_one(self):
        kit = Kit({'factory.py': 40, 'sfk/__init__.py': 0, 'sfk/a.py': 100}, rule=OWNER_RULE)  # 140 lines
        self.assertIn('core: Ceiling decided: 150 lines', kit.command()[1].replace('\n     ', ' '))  # not 200

    def test_a_count_over_the_raised_number_is_refused_and_named(self):
        kit = Kit({'factory.py': 40, 'sfk/__init__.py': 0, 'sfk/a.py': 120}, rule=OWNER_RULE)  # 160 lines
        code, text = kit.command('--write')
        self.assertEqual((code, 'core' in text), (1, True), text)


class WhatItWrites(unittest.TestCase):
    def test_write_puts_the_block_in_contributing_names_the_commit_and_check_passes_only_after(self):
        kit = Kit(SIZES)
        self.assertEqual(kit.command('--check')[0], 1)  # the old block is not what it prints
        sha = kit.git('rev-parse', 'HEAD').stdout.decode().strip()
        code, text = kit.command('--write')
        self.assertEqual(code, 0, text)
        written = (kit.root / 'CONTRIBUTING.md').read_text()
        kept = '5. **Small.** words\n   Where code lives: a rule in words, which a release keeps.\n'
        self.assertTrue(written.startswith(kept + '   - core: Ceiling decided: 100 lines'), written)
        self.assertTrue(written.endswith('6. **One name.** more words\n'))
        self.assertNotIn('raised', written)
        self.assertEqual((kit.root / 'docs' / 'program' / 'FREEZE').read_text(), sha + '\n')
        kit.commit()
        self.assertEqual(kit.command('--check')[0], 0)  # the commit that carries it holds the same counts
        edited = written.replace('core: Ceiling decided: 100', 'core: Ceiling decided: 200')
        (kit.root / 'CONTRIBUTING.md').write_text(edited)
        self.assertEqual(kit.command('--check')[0], 1)  # one edited number is found

    def test_a_folder_over_its_ceiling_is_named_and_nothing_is_written(self):
        kit = Kit(dict(SIZES, **{'sfk/a.py': 600}))  # the core holds 641 against its 500
        before = (kit.root / 'CONTRIBUTING.md').read_text()
        code, text = kit.command('--write')
        self.assertEqual((code, 'core' in text and 'NOT written' in text), (1, True), text)
        self.assertEqual((kit.root / 'CONTRIBUTING.md').read_text(), before)
        self.assertFalse((kit.root / 'docs' / 'program' / 'FREEZE').exists())

    def test_uncommitted_code_stops_a_write_because_the_count_is_of_the_commit(self):
        kit = Kit(SIZES)
        kit.set({'sfk/a.py': 59})
        code, text = kit.command('--write')
        self.assertEqual((code, 'not committed' in text), (1, True), text)


def at_release(root):
    """True when docs/program/FREEZE names the parent of the commit `root` is at: only then is the block held to the
    counts (a commit cannot name itself, so the marker names the commit before the one that carries it)."""
    marker = Path(root) / ceilings.FREEZE
    parent = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD^1'], capture_output=True, text=True)
    return marker.is_file() and marker.read_text().strip() == parent.stdout.strip() != ''


class TheMarkerAndTheRealKit(unittest.TestCase):
    def test_only_the_commit_that_follows_the_named_one_is_a_release_commit(self):
        kit = Kit(SIZES)
        self.assertFalse(at_release(kit.root))  # no marker
        kit.command('--write')
        kit.commit()
        self.assertTrue(at_release(kit.root))
        self.assertEqual(ceilings.run(kit.root, 'HEAD', check=True, out=lambda x: None), 0)
        (kit.root / 'CONTRIBUTING.md').write_text(
            (kit.root / 'CONTRIBUTING.md')
            .read_text()
            .replace('core: Ceiling decided: 100', 'core: Ceiling decided: 300')
        )
        kit.commit()  # a later commit that edits a number is not a release commit and the marker names an older parent
        self.assertFalse(at_release(kit.root))

    def test_the_counts_agree_with_the_counts_the_ceilings_test_makes(self):
        if subprocess.run(
            ['git', '-C', str(KIT), 'status', '--porcelain', '--', 'scripts'], capture_output=True
        ).stdout:
            self.skipTest('NOT checked: the code under scripts/ has changes that are not committed')
        import test_ceilings

        held = ceilings.counts(KIT)
        self.assertEqual(held, {n: test_ceilings.count(n) for n in test_ceilings.FOLDERS})

    def test_at_the_release_commit_the_block_is_what_the_command_prints(self):
        if not at_release(KIT):
            self.skipTest("NOT a release commit: docs/program/FREEZE does not name this commit's parent")
        self.assertEqual(ceilings.run(KIT, 'HEAD', check=True, out=lambda x: None), 0)


def _git(root, *args):
    r = subprocess.run(['git', '-C', str(root)] + list(args), capture_output=True, text=True, env=ENV, check=False)
    return r.returncode, (r.stdout + r.stderr).strip()


class TheReleaseCommitOfTheRealKit(unittest.TestCase):
    """The release commit as the tool writes it for THIS kit, made in a throwaway repository that borrows the kit's
    objects and changes nothing here: both files of ceiling tests must pass on it, and on the commit after it once
    main has the release. Before this test the two were only ever tried apart, and the first real release commit
    failed two of the ceiling tests."""

    REHEARSAL = 'FACTORY_CEILINGS_REHEARSAL'
    FILES = ('tests/test_ceilings.py', 'tests/test_ceilings_freeze.py')

    def both_files(self, root):
        r = subprocess.run(
            [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_ceilings*.py'],
            cwd=str(root),
            capture_output=True,
            text=True,
            env=dict(ENV, **{self.REHEARSAL: '1'}),
            check=False,
        )
        return r.returncode, r.stderr[-3000:]

    def release(self, before=None, main_without=None):
        """A throwaway copy of this kit at this commit with the release commit made on top by the real tool, after
        `before(copy)` has made a commit of its own when one is given. `main_without` names a folder whose ceiling
        lines the copy's main does not state: a main from before that folder's first release, whatever the real main
        states by now. Skips, in words, where it cannot be made."""
        if os.environ.get(self.REHEARSAL):
            self.skipTest('NOT run: this run is the rehearsal itself')
        import test_ceilings

        words = test_ceilings.history_not_checked() or test_ceilings.not_checked(test_ceilings.main_contributing())
        if words:
            self.skipTest(words)  # said, never a silent pass
        if _git(KIT, 'status', '--porcelain', '--', 'scripts', 'CONTRIBUTING.md')[1]:
            self.skipTest('NOT checked: scripts/ or CONTRIBUTING.md has changes that are not committed')
        # at a release commit the copy starts from the commit the release follows: a release on top of a release
        # is no release anyone makes, and the commit after one is held by what main then states
        head = _git(KIT, 'rev-parse', 'HEAD^1' if at_release(KIT) else 'HEAD')[1]
        main = _git(KIT, 'rev-parse', 'refs/remotes/origin/main')[1]
        objects = Path(_git(KIT, 'rev-parse', '--path-format=absolute', '--git-common-dir')[1]) / 'objects'
        copy = Path(tempfile.mkdtemp()) / 'kit'
        self.addCleanup(shutil.rmtree, str(copy.parent), True)
        copy.mkdir()
        self.assertEqual(_git(copy, 'init', '-q')[0], 0)
        (copy / '.git' / 'objects' / 'info' / 'alternates').write_text(str(objects) + '\n')  # borrowed, never written
        for step in (('update-ref', 'refs/remotes/origin/main', main), ('checkout', '-q', '--detach', head)):
            code, said = _git(copy, *step)
            self.assertEqual(code, 0, said)
        if main_without:
            import test_ceilings

            self.assertEqual(_git(copy, 'checkout', '-q', '--detach', main)[0], 0)
            path = copy / 'CONTRIBUTING.md'
            lines = r'^[ \t]*- %s: Ceiling (?:decided|raised): .*?' % main_without + test_ceilings._ENDS
            older = re.sub(lines, '', path.read_text(), flags=re.S | re.M)
            self.assertNotIn(main_without, test_ceilings.ceilings(older))
            path.write_text(older)
            self.assertEqual(_git(copy, 'commit', '-q', '-am', 'a main that does not state the folder yet')[0], 0)
            self.assertEqual(_git(copy, 'update-ref', 'refs/remotes/origin/main', 'HEAD')[0], 0)
            self.assertEqual(_git(copy, 'checkout', '-q', '--detach', head)[0], 0)
            self.with_a_raise_in_its_history(copy, main_without, lines)
        for name in self.FILES:  # the tests as they stand here, committed or not
            shutil.copyfile(str(KIT / name), str(copy / name))
        if _git(copy, 'status', '--porcelain')[1]:
            self.assertEqual(_git(copy, 'commit', '-q', '-am', 'the ceiling tests as they stand')[0], 0)
        if before:
            before(copy)
            self.assertEqual(_git(copy, 'add', '-A')[0], 0)
            self.assertEqual(_git(copy, 'commit', '-q', '-m', 'the commit before the release')[0], 0)
        candidate = _git(copy, 'rev-parse', 'HEAD')[1]
        r = subprocess.run(
            [sys.executable, 'scripts/factory.py', 'ceilings', '--write'],
            cwd=str(copy),
            capture_output=True,
            text=True,
            env=ENV,
            check=False,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((copy / ceilings.FREEZE).read_text().strip(), candidate)
        self.assertEqual(_git(copy, 'add', 'CONTRIBUTING.md', ceilings.FREEZE)[0], 0)
        self.assertEqual(_git(copy, 'commit', '-q', '-m', 'the release commit')[0], 0)
        self.assertTrue(at_release(copy))
        return copy

    def with_a_raise_in_its_history(self, copy, name, lines):
        """Puts the copy's HEAD on a history in which `name` was decided a hundred lower and then raised, as a folder's
        history is before its first release (the release states it once, in one line): one root commit, the kit's tree
        with those two lines. The kit's own history may hold no such pair (a published copy is one commit), so the
        test makes the history it needs instead of borrowing it."""
        import test_ceilings

        path = copy / 'CONTRIBUTING.md'
        text = path.read_text()
        n = test_ceilings.ceilings(text)[name]
        found = re.search(lines, text, flags=re.S | re.M)
        self.assertIsNotNone(found, name)
        entry = found.group(0)
        self.assertIn('Ceiling decided: {:,} lines'.format(n), entry)
        lowered = entry.replace('Ceiling decided: {:,} lines'.format(n), 'Ceiling decided: {:,} lines'.format(n - 100))
        indent = re.match(r'[ \t]*', entry).group(0)
        raised = '%s\n%s- %s: Ceiling raised: {:,} lines, by the maintainers, in a test, because it grew.'.format(n) % (
            lowered.rstrip(),
            indent,
            name,
        )
        path.write_text(text[: found.start()] + raised + text[found.end() :])
        self.assertEqual(test_ceilings.sequence(path.read_text(), name), [n - 100, n])
        self.assertEqual(_git(copy, 'add', 'CONTRIBUTING.md')[0], 0)
        code, tree = _git(copy, 'write-tree')
        self.assertEqual(code, 0, tree)
        code, root = _git(copy, 'commit-tree', tree, '-m', 'a history in which %s was raised once' % name)
        self.assertEqual(code, 0, root)
        self.assertEqual(_git(copy, 'checkout', '-q', '--detach', root)[0], 0)

    def test_the_release_commit_the_tool_writes_and_the_commit_after_it_pass_both_files_of_ceiling_tests(self):
        copy = self.release()
        code, said = self.both_files(copy)
        self.assertEqual(code, 0, 'at the release commit:\n' + said)
        self.assertEqual(_git(copy, 'update-ref', 'refs/remotes/origin/main', 'HEAD')[0], 0)  # main has the release
        self.assertEqual(_git(copy, 'commit', '-q', '--allow-empty', '-m', 'the commit after the release')[0], 0)
        self.assertFalse(at_release(copy))
        code, said = self.both_files(copy)
        self.assertEqual(code, 0, 'one commit after the release, with the release on main:\n' + said)

    def test_a_commit_on_top_of_a_release_that_main_does_not_have_is_refused_and_told_what_to_do(self):
        """A release commit is the last commit of its branch. A commit placed on it before main has the release fails
        the first-number rule (the restated block reads as raises until main states it), and the failure says so in
        words: make the fix on the working branch and release again."""
        copy = self.release(main_without=plain_package())
        self.assertEqual(_git(copy, 'commit', '-q', '--allow-empty', '-m', 'a fix on top of the release')[0], 0)
        code, said = self.both_files(copy)
        self.assertNotEqual(code, 0, said)
        self.assertIn('follows a release commit that main does not have yet', ' '.join(said.split()))
        self.assertIn('make the release commit again from the fixed commit', ' '.join(said.split()))

    def test_a_release_cannot_wash_a_raise_its_parent_made_by_editing_a_line(self):
        """The commit before the release edits a package's ceiling upward in place, with no line of its own, and grows
        the package past the ceiling that stood; the release then restates the package at its new size. Each of the two
        commits alone must fail the ceiling tests: the release is held to what properly stood, not to its parent's
        word."""
        import test_ceilings

        name = plain_package()

        def grows(copy):
            path = copy / 'CONTRIBUTING.md'
            text = path.read_text()
            stood = test_ceilings.ceilings(text)[name]
            higher = text
            for _ in range(1000):
                higher = test_ceilings.one_more(higher, name, test_ceilings.ceilings(higher)[name])
            self.assertEqual(test_ceilings.ceilings(higher)[name], stood + 1000)
            path.write_text(higher)
            more = stood - test_ceilings.count(name, copy) + 150
            (copy / 'scripts' / name / 'grown_for_the_test.py').write_text('X = 1\n' * more)

        copy = self.release(grows)
        self.assertGreater(test_ceilings.ceilings((copy / 'CONTRIBUTING.md').read_text())[name], 0)
        code, said = self.both_files(copy)
        self.assertNotEqual(code, 0, 'the release commit passed with a washed raise:\n' + said)
        self.assertIn(name, said)


if __name__ == '__main__':
    unittest.main()
