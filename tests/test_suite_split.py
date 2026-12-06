"""The suite is split by a marker: the fast set runs before every push and keeps every attack test and one whole
walk; the full set keeps everything."""

import contextlib
import io
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths

import fast


class TheSplit(unittest.TestCase):
    def test_a_checkout_with_no_main_says_to_fetch_it_and_how(self):
        from unittest import mock

        done = mock.Mock(returncode=0, stdout='', stderr='')
        refused = mock.Mock(returncode=128, stdout='', stderr="fatal: couldn't find remote ref")

        def run(argv, *args, **kw):
            return refused if 'fetch' in argv else done

        with mock.patch.object(fast.subprocess, 'run', run), mock.patch.object(fast.shutil, 'copytree'):
            with mock.patch.object(fast.os, 'chmod'):
                with self.assertRaises(RuntimeError) as e:
                    fast.non_root_copy('/nowhere')
        self.assertIn('fetch main first: git fetch origin main', str(e.exception))

    def test_a_linked_scratch_folder_makes_every_temporary_folder_one_reached_through_a_link(self):
        scratch = tempfile.mkdtemp()
        link = fast.linked(scratch)
        self.addCleanup(os.unlink, link)
        made = tempfile.mkdtemp(dir=link)  # as a Mac's /var/folders is reached through /private
        self.assertNotEqual(made, os.path.realpath(made))
        self.assertEqual(os.path.realpath(made), os.path.join(os.path.realpath(scratch), os.path.basename(made)))

    def test_a_run_that_is_already_not_root_says_so_and_runs_as_it_is(self):
        said = io.StringIO()
        with mock.patch.object(os, 'geteuid', return_value=1000), contextlib.redirect_stdout(said):
            self.assertIsNone(fast.non_root(['--non-root']))
        self.assertIn('already a user that is not root', said.getvalue())

    @unittest.skipUnless(os.geteuid() == 0, 'a copy owned by another user is made where the run is root')
    @unittest.skipUnless(
        subprocess.run(
            ['git', 'rev-parse', '--verify', '-q', 'origin/main'],
            cwd=str(Path(__file__).resolve().parent.parent),
            capture_output=True,
        ).returncode
        == 0,
        'this checkout has no origin/main (a public tree made as one commit has none): the copy needs it',
    )
    def test_the_copy_for_a_user_that_is_not_root_has_the_working_tree_the_history_and_nothing_of_the_callers_git(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        kit = fast.non_root_copy(home)
        self.assertEqual(os.stat(kit / 'tests' / 'fast.py').st_uid, fast.NOBODY)
        self.assertEqual(os.stat(kit / '.git').st_uid, fast.NOBODY)
        log = subprocess.run(
            ['git', '-C', str(kit), 'log', '-1', '--format=%H'],
            capture_output=True,
            text=True,
            preexec_fn=fast.as_nobody,
        )
        self.assertEqual(log.returncode, 0, log.stderr)  # the history is there, and the other user can read it
        remote = subprocess.run(
            ['git', '-C', str(kit), 'remote', 'get-url', 'origin'],
            capture_output=True,
            text=True,
            preexec_fn=fast.as_nobody,
        )
        self.assertEqual(remote.stdout.strip(), str(kit))  # no one else's folder

    def test_no_test_can_use_a_github_sign_in(self):
        """`gh` is a stand-in that is never signed in, for every test: a test that needs one fails here, on every
        machine, not only on a machine without a sign-in."""
        r = subprocess.run(['gh', 'auth', 'status'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn('not signed in', r.stderr)

    def test_no_test_can_start_a_real_model_tool(self):
        """The commands of the model tools are stand-ins that never start, first on the path of every test process (the
        same trick as the never-signed-in `gh`): the real one could spend the owner's subscription, and a test that
        reaches for it fails loudly here instead of running it."""
        import shutil

        for tool in _paths.MODEL_TOOLS:
            found = shutil.which(tool)
            self.assertTrue(os.path.basename(os.path.dirname(found)).startswith('nogh-'), found)
            run = subprocess.run([tool], capture_output=True, text=True)
            self.assertEqual(run.returncode, 97)
            self.assertIn('a test started the real model tool', run.stderr)

    def test_no_test_can_reach_the_network(self):
        """Every proxy variable points at a closed local port: a connection to an outside host, even a made-up one, is
        refused at once instead of leaving this computer."""
        import urllib.error
        import urllib.request

        with self.assertRaises(urllib.error.URLError):
            urllib.request.urlopen('http://example.invalid/', timeout=5)
        run = subprocess.run(
            ['git', 'ls-remote', 'https://example.invalid/none.git'],
            capture_output=True,
            text=True,
            timeout=30,
            env=dict(os.environ, GIT_TERMINAL_PROMPT='0'),
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('127.0.0.1', run.stderr)  # it went to the closed proxy and nowhere else

    def test_an_edit_of_a_note_that_is_already_on_main_is_refused_by_the_fast_run_itself(self):
        """The change-note rule is held by the gate: the check the fast run closes with refuses a planted edit of a note
        that landed, and passes a new note."""
        from helpers import repo_with_origin
        from repo_helpers import commit_all, git_, write

        _, root = repo_with_origin()
        write(root, {'changes/landed.md': 'A note that landed.\n'})
        commit_all(root, 'a note lands')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        write(root, {'changes/new.md': 'A new note.\n'})
        commit_all(root, 'a new note')
        self.assertEqual(fast.change_notes(root)[1], False)
        write(root, {'changes/landed.md': 'A note that landed, edited.\n'})
        commit_all(root, 'an edit of a landed note')
        line, refused = fast.change_notes(root)
        self.assertTrue(refused, line)
        self.assertIn('changes/landed.md is already on main', line)

    def test_the_closing_line_says_in_capitals_when_the_change_notes_were_not_checked(self):
        """No origin/main (a checkout that fetched one branch): not a failure, but the last line is no plain pass."""
        from helpers import repo_with_origin
        from repo_helpers import git_

        _, root = repo_with_origin()
        git_(root, 'remote', 'remove', 'origin')  # nothing to compare with
        checks = [fast.change_notes(root)]
        self.assertTrue(checks[0][0].startswith('change notes: not checked'))
        last = fast.closing_line(5, 1.0, 2, [], checks)
        self.assertIn('ok, change notes NOT checked', last)
        plain = fast.closing_line(5, 1.0, 2, [], [('change notes: ok, no landed note edited', False)])
        self.assertIn('2 cores, ok (Python ', plain)  # and it names the Python it ran on
        self.assertNotIn('NOT checked', plain)

    def test_the_closing_line_says_in_capitals_when_the_signing_tests_could_not_run_for_want_of_openssl(self):
        import os
        import tempfile

        nowhere = tempfile.mkdtemp()  # a path with no openssl in it
        line, refused = fast.signing_line(nowhere)
        self.assertEqual(refused, False)
        self.assertTrue(line.startswith('signing: NOT TESTED'), line)
        self.assertIn('ok, SIGNING NOT TESTED: no openssl', fast.closing_line(5, 1.0, 2, [], [(line, refused)]))
        here = tempfile.mkdtemp()
        stand_in = os.path.join(here, 'openssl')
        Path(stand_in).write_text('#!/bin/sh\n')
        os.chmod(stand_in, 0o755)
        found, _ = fast.signing_line(here)
        self.assertEqual(found, 'signing: tested with openssl')
        self.assertNotIn('SIGNING', fast.closing_line(5, 1.0, 2, [], [(found, False)]))

    def test_the_signing_tests_are_skipped_with_the_stated_reason_where_openssl_is_absent(self):
        from unittest import mock

        from helpers import need_openssl

        with mock.patch('shutil.which', lambda name, **kw: None if name == 'openssl' else '/bin/' + name):
            with self.assertRaises(unittest.SkipTest) as said:
                need_openssl()
        self.assertEqual(str(said.exception), 'openssl is not installed: the signing tests did not run')

    def test_the_closing_line_says_when_the_ceilings_were_not_held_against_main(self):
        line, refused = fast.ceilings_line('')
        self.assertEqual((line, refused), ('ceilings: NOT checked: there is no origin/main here', False))
        self.assertIn('ok, ceilings NOT checked', fast.closing_line(5, 1.0, 2, [], [(line, refused)]))
        both = [(line, False), ('change notes: not checked (there is no origin/main here)', False)]
        self.assertIn('change notes and ceilings NOT checked', fast.closing_line(5, 1.0, 2, [], both))
        held, _ = fast.ceilings_line('there is a main')
        self.assertEqual(held, 'ceilings: compared with main')
        self.assertNotIn('NOT checked', fast.closing_line(5, 1.0, 2, [], [(held, False)]))

    def test_no_test_sees_the_real_home_folder(self):
        """Every test process has its own empty home: what the computer holds in its home folder (installed skills, a
        sign-in) never decides a result, and no test can write there."""
        home = os.environ['HOME']
        self.assertNotEqual(home, _paths.REAL_HOME)
        self.assertTrue(os.path.basename(home).startswith('home-'))

    def found_tests(self):
        found = unittest.defaultTestLoader.discover(str(fast.TESTS), pattern='test_*.py', top_level_dir=str(fast.TESTS))
        return list(fast.flatten(found))

    ONE_WALK_FOR_THE_FULL_SET = 'test_attacks_h8.TheWalkWithoutItsLocalState'  # the one attack test the full set keeps

    def test_no_attack_test_is_left_out_of_the_fast_set_but_the_one_whole_walk(self):
        slow = [
            t.id()
            for t in self.found_tests()
            if 'test_attacks_' in t.id() and fast.is_slow(t) and self.ONE_WALK_FOR_THE_FULL_SET not in t.id()
        ]
        self.assertEqual(slow, [])

    def test_the_fast_set_holds_one_whole_walk_and_the_full_set_the_walk_without_local_state(self):
        kept = [t.id() for t in self.found_tests() if not fast.is_slow(t)]
        left = [t.id() for t in self.found_tests() if fast.is_slow(t)]
        self.assertTrue(
            any('test_end_to_end.TheHalfBuiltWalkInTheFastSet' in t for t in kept), 'no whole walk is in the fast set'
        )
        self.assertTrue(any(self.ONE_WALK_FOR_THE_FULL_SET in t for t in left), 'the full set lost the walk')
        self.assertTrue(any('test_attacks_h8.LocalState' in t for t in kept), 'the fast set lost the unit cases')

    def test_the_memory_folder_is_used_only_where_it_has_room(self):
        from types import SimpleNamespace as Space

        def room(free):
            return lambda path: Space(f_bavail=free // 4096, f_frsize=4096)

        here = (
            tempfile.mkdtemp()
        )  # a folder that can be written, wherever the computer keeps its memory folder (a Mac: none)
        self.assertEqual(fast.memory_folder(here, room(64 * 1024**2)), None)  # a container's 64 MB
        self.assertEqual(fast.memory_folder(here, room(8 * 1024**3)), here)
        self.assertEqual(fast.memory_folder('/no/such/folder', room(8 * 1024**3)), None)  # not writable
        self.assertEqual(fast.memory_folder(here, mock.Mock(side_effect=OSError)), None)  # no such folder

    def test_a_temporary_folder_inside_the_real_home_moves_the_tests_projects_to_tmp(self):
        home = os.path.realpath(tempfile.mkdtemp())  # the user's own tool settings would be in the folders above
        self.assertEqual(fast.outside_home(os.path.join(home, 'tmp'), home), '/tmp')
        self.assertEqual(fast.outside_home(home, home), '/tmp')
        self.assertIsNone(fast.outside_home(home + 'x', home))  # a neighbour of the home is not inside it
        self.assertIsNone(fast.outside_home('/var/folders/ab', home))  # a Mac's usual one: kept as it is

    def test_the_removal_cases_are_left_for_the_full_set(self):
        left = [t.id() for t in self.found_tests() if fast.is_slow(t)]
        self.assertTrue(any('RemovingAStepsCodeFailsTheWalkAtThatStep' in t for t in left), left)

    def test_every_file_of_the_kit_and_its_tests_parses_as_python_3_9(self):
        import ast

        root = fast.TESTS.parent
        files = (
            sorted(root.glob('scripts/**/*.py')) + sorted(root.glob('tests/**/*.py')) + sorted(root.glob('cloud/*.py'))
        )
        for path in files:
            ast.parse(path.read_text(), filename=str(path), feature_version=(3, 9))  # a newer grammar raises

    def test_the_kit_calls_nothing_that_only_a_newer_python_has(self):
        """A parse cannot see a library call. The kit is run on 3.9 (what a Mac ships) and on the newest Python only."""
        import re

        newer = (
            r'sys\.stdlib_module_names|(import|from) tomllib|tomllib\.loads|itertools\.batched|datetime\.UTC'
            r'|\bStrEnum\b|\.bit_count\(|\bpairwise\(|zip\([^)]*strict=|Path\.walk|sys\.monitoring|onexc='
            r'|ExceptionGroup|\bexcept\*|\bLiteralString\b'
        )
        found = []
        root = fast.TESTS.parent
        for path in (
            sorted(root.glob('scripts/**/*.py')) + sorted(root.glob('tests/**/*.py')) + sorted(root.glob('cloud/*.py'))
        ):
            if path == Path(__file__).resolve():
                continue  # this file names the patterns
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if re.search(newer, line):
                    found.append('%s:%d: %s' % (path.name, n, line.strip()))
        self.assertEqual(found, [])


def piped_annotations(source):
    """The lines of annotations written `A | B` in a file that does not start with `from __future__ import annotations`:
    on 3.9 they parse, but defining the function raises. The ones a function body holds are never evaluated."""
    import ast

    tree = ast.parse(source)
    if any(isinstance(n, ast.ImportFrom) and n.module == '__future__' for n in tree.body):
        return []
    notes, todo = [], [(tree, False)]
    while todo:
        node, inside = todo.pop()
        found = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found = [a.annotation for a in ast.walk(node.args) if isinstance(a, ast.arg) and a.annotation] + [
                node.returns
            ]
        elif isinstance(node, ast.AnnAssign) and not inside:
            found = [node.annotation]
        notes += [
            x.lineno
            for f in found
            if f
            for x in ast.walk(f)
            if isinstance(x, ast.BinOp) and isinstance(x.op, ast.BitOr)
        ]
        todo += [
            (c, inside or isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))) for c in ast.iter_child_nodes(node)
        ]
    return sorted(set(notes))


class AnnotationsOnThreeNine(unittest.TestCase):
    def test_a_piped_annotation_is_found_unless_the_file_defers_annotations(self):
        self.assertEqual(piped_annotations('def f(a: int | None):\n    pass\n'), [1])
        self.assertEqual(piped_annotations('def f() -> str | None:\n    pass\n'), [1])
        self.assertEqual(piped_annotations('class C:\n    x: int | None = None\n'), [2])
        self.assertEqual(piped_annotations('def f():\n    x: int | None = None\n'), [])  # a local is never evaluated
        self.assertEqual(
            piped_annotations('from __future__ import annotations\n\ndef f(a: int | None):\n    pass\n'), []
        )
        self.assertEqual(
            piped_annotations('def f(a: int):\n    return a | 1\n'), []
        )  # an `or` of numbers is no annotation

    def test_no_file_of_the_kit_or_its_tests_writes_one(self):
        root = fast.TESTS.parent
        found = []
        for path in (
            sorted(root.glob('scripts/**/*.py')) + sorted(root.glob('tests/**/*.py')) + sorted(root.glob('cloud/*.py'))
        ):
            found += ['%s:%d' % (path.name, n) for n in piped_annotations(path.read_text())]
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
