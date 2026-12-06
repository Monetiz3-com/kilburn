"""A release after the first (docs/PUBLISHING.md, "A release after the first"): the steps in the order the page gives,
run on a copy of the tree. The version is set and committed, `ceilings --write` lowers the raised ceilings and names the
commit it follows, and README's sentence follows the core's new ceiling, so that no document test is red."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from releasing import setversion
from test_w22_release_rehearsal import ID, copy_of_the_tree, git

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
FLAT = ' '.join(PAGE.split())


def say(args, cwd, **kw):
    return subprocess.run([sys.executable, *args], cwd=str(cwd), capture_output=True, text=True, check=False, **kw)


class TheCeilingSentenceFollowsTheCore(unittest.TestCase):
    def folder(self, readme, contributing):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        (tmp / 'README.md').write_text(readme)
        (tmp / 'CONTRIBUTING.md').write_text(contributing)
        return tmp

    LINE = '   - core: Ceiling decided: %s lines, by the maintainers, in the release that carried this work, because'

    def test_the_sentence_takes_the_number_of_the_last_core_line_with_its_comma(self):
        tmp = self.folder(
            'x ceiling of 30,000 lines that only the owner raises. Y.\n', self.LINE % '26,300' + ' it held\n'
        )
        said = []
        self.assertEqual(setversion.follow_ceiling(tmp, said.append), 0)
        self.assertEqual((tmp / 'README.md').read_text(), 'x ceiling of 26,300 lines that only the owner raises. Y.\n')
        self.assertIn('26,300', said[0])

    def test_a_readme_without_the_sentence_or_a_file_without_a_core_line_is_said_and_refused(self):
        for readme, contributing in (
            ('nothing here\n', self.LINE % '26,300' + '\n'),
            ('ceiling of 1,000 lines\n', 'x\n'),
        ):
            tmp = self.folder(readme, contributing)
            said = []
            self.assertEqual(setversion.follow_ceiling(tmp, said.append), 1)
            self.assertIn('NOT CHANGED', said[0])

    def test_the_command_line_has_the_one_option(self):
        tmp = self.folder('ceiling of 9 lines\n', self.LINE % '2,000' + '\n')
        done = say([str(ROOT / 'scripts' / 'releasing' / 'setversion.py'), '--ceiling'], tmp)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((tmp / 'README.md').read_text(), 'ceiling of 2,000 lines\n')


class TheGuideIsRightForAReleaseAfterTheFirst(unittest.TestCase):
    def test_it_names_the_steps_in_their_order_and_no_version_of_an_earlier_release(self):
        order = [
            FLAT.index('A release after the first'),
            FLAT.index('setversion.py <version>', FLAT.index('A release after the first')),
            FLAT.index('factory.py ceilings --write'),
            FLAT.index('setversion.py --ceiling'),
        ]
        self.assertEqual(order, sorted(order))
        for old in ('git commit -m "Version 0.9.1"', 'version = "0.9.1"', '## [0.9.1] - '):
            self.assertNotIn(old, PAGE)
        self.assertIn('origin/main', FLAT)  # a clone needs it for `fragments check` and the ceilings test
        self.assertIn('Never run `fragments render`', FLAT)

    def test_it_says_what_to_do_when_main_is_protected_how_to_name_the_tag_and_where_the_windows_run_is(self):
        for need in (
            'Squash and merge',
            'Rebase and merge',
            'a merge commit lands two',
            'name the tag `v<version>`',
            'on the commit the snapshot is made from',
            'a green run of the `windows` job',
        ):
            self.assertIn(need, FLAT)

    def test_the_private_figure_command_is_run_at_every_release_not_only_the_first(self):
        # two notes joined the list after the first public release: a later release that skipped it would publish them
        label = PAGE.split('Change notes under `changes/` give a figure')[0].rsplit('\n\n', 1)[1]
        self.assertNotIn('first release only', label.lower())
        later = PAGE.split('### A release after the first')[1].split('\n## ')[0]
        self.assertIn('private-figure command', later)

    def test_the_steps_only_the_first_release_takes_are_marked_so(self):
        self.assertGreaterEqual(PAGE.lower().count('first release only'), 8)


class TheStepsRunOnACopyOfTheTree(unittest.TestCase):
    def test_after_the_steps_the_ceilings_are_what_the_command_prints_and_the_documents_state_the_core(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / 'work'
            work.mkdir()
            copy_of_the_tree(work)
            git(work, 'update-ref', 'refs/remotes/origin/main', 'HEAD')  # main, as the working repository has it
            self.assertEqual(say(['scripts/releasing/setversion.py', '99.0.0'], work).returncode, 0)
            git(work, 'commit', '-qam', 'Version 99.0.0')
            self.assertEqual(say(['scripts/factory.py', 'ceilings', '--write'], work).returncode, 0)
            git(work, 'add', 'CONTRIBUTING.md', 'docs/program/FREEZE')
            git(work, 'commit', '-q', '-m', 'ceilings')
            self.assertEqual(say(['scripts/releasing/setversion.py', '--ceiling'], work).returncode, 0)
            self.assertEqual(say(['scripts/factory.py', 'ceilings', '--check'], work).returncode, 0)
            done = say(['tests/test_documents.py', 'Sizes'], work)
            self.assertEqual(done.returncode, 0, (done.stdout + done.stderr)[-800:])
            self.assertTrue(re.search(r'ceiling of 2\d,\d00 lines', (work / 'README.md').read_text()))
            self.assertTrue(ID)


class TheVersionSetterLeavesNoStaleCache(unittest.TestCase):
    def test_a_new_process_reads_the_new_version_even_when_the_old_cache_matches_the_files_time_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            shutil.copytree(ROOT / 'scripts', work / 'scripts', ignore=shutil.ignore_patterns('__pycache__'))
            for name in ('pyproject.toml', 'uv.lock'):
                shutil.copy(ROOT / name, work / name)
            git(work, 'init', '-q')
            code = work / 'scripts' / 'sfk' / '__init__.py'
            env = {k: v for k, v in os.environ.items() if k != 'PYTHONDONTWRITEBYTECODE'}
            ask = [
                sys.executable,
                '-c',
                'import sys; sys.path.insert(0, "scripts"); import sfk; print(sfk.__version__)',
            ]
            old = subprocess.run(ask, cwd=str(work), env=env, capture_output=True, text=True, check=True).stdout.strip()
            where = [
                sys.executable,
                '-c',
                'import importlib.util, sys; print(importlib.util.cache_from_source(sys.argv[1]))',
            ]
            cache = subprocess.run(where + [str(code.resolve())], env=env, capture_output=True, text=True, check=True)
            self.assertTrue(Path(cache.stdout.strip()).exists(), 'the old cache was not made')  # Apple's: elsewhere
            when = code.stat().st_mtime_ns
            new = '%s.%s.%d' % (*old.split('.')[:2], int(old.split('.')[2]) + 1)  # the same length: the same size
            subprocess.run(
                [sys.executable, 'scripts/releasing/setversion.py', new],
                cwd=str(work),
                env=env,
                capture_output=True,
                check=False,
            )
            os.utime(code, ns=(when, when))  # as when the write lands in the second the cache was made in
            seen = subprocess.run(ask, cwd=str(work), env=env, capture_output=True, text=True, check=True).stdout
            self.assertEqual(seen.strip(), new)


class ALaterReleaseAddsOneCommitOnTheHistoryTheWorldHas(unittest.TestCase):
    """The guide's own block for a later release, run against a bare repository standing for the public one: the
    older commit stays, one new commit by the chosen name holds exactly the snapshot's files, and a file the
    snapshot no longer has is gone from it."""

    def test_the_block_makes_one_new_commit_with_the_snapshots_tree_on_top_of_the_old_one(self):
        block = next(b for b in re.findall(r'```sh\n(.*?)```', PAGE, re.S) if b.startswith('( set -e\n: "${PUBLIC'))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            who = ['-c', 'user.name=the Kilburn authors', '-c', 'user.email=1+p@users.noreply.github.com']

            def run(*args, cwd=None):
                done = subprocess.run(['git', *who, *args], cwd=cwd, capture_output=True, text=True, check=False)
                self.assertEqual(done.returncode, 0, done.stderr)
                return done.stdout

            public, snap, first = tmp / 'public.git', tmp / 'snapshot', tmp / 'first'
            run('init', '-q', '--bare', '-b', 'main', str(public))
            first.mkdir()
            run('init', '-q', '-b', 'main', cwd=first)
            (first / 'old.txt').write_text('gone in the next release\n')
            (first / 'keep.txt').write_text('1\n')
            run('add', '-A', cwd=first)
            run('commit', '-q', '-m', 'Kilburn 1', cwd=first)
            run('push', '-q', str(public), 'main', cwd=first)
            snap.mkdir()
            run('init', '-q', '-b', 'main', cwd=snap)
            (snap / 'keep.txt').write_text('2\n')
            (snap / '.github').mkdir()
            (snap / '.github' / 'ci.yml').write_text('on: workflow_dispatch\n')
            run('add', '-A', cwd=snap)
            run('commit', '-q', '-m', 'Kilburn', cwd=snap)
            env = dict(
                SNAPSHOT=str(snap),
                PUBLIC=str(tmp / 'public'),
                ADDRESS=str(public),
                VERSION='9.9.9',
                PUBLISH_NAME='the Kilburn authors',
                PUBLISH_EMAIL='1+p@users.noreply.github.com',
            )
            import os

            done = subprocess.run(
                ['bash', '-ec', block], cwd=str(tmp), capture_output=True, text=True, env=dict(os.environ, **env)
            )
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
            self.assertIn('the Kilburn authors 1+p@users.noreply.github.com', done.stdout)
            log = run('log', '--format=%s', cwd=tmp / 'public').split('\n')
            self.assertEqual(log[:3], ['Kilburn 9.9.9', 'Kilburn 1', ''])  # the older commit is still there
            files = sorted(run('ls-files', cwd=tmp / 'public').split())
            self.assertEqual(files, ['.github/ci.yml', 'keep.txt'])  # old.txt is gone, the dot folder came
            self.assertEqual((tmp / 'public' / 'keep.txt').read_text(), '2\n')
            run('push', '-q', 'origin', 'main', cwd=tmp / 'public')  # a plain push: a fast-forward, never forced

    def test_a_second_run_with_nothing_changed_stops_and_does_not_look_like_a_release(self):
        block = next(b for b in re.findall(r'```sh\n(.*?)```', PAGE, re.S) if b.startswith('( set -e\n: "${PUBLIC'))
        import os

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            who = ['-c', 'user.name=the Kilburn authors', '-c', 'user.email=1+p@users.noreply.github.com']

            def run(*args, cwd=None):
                done = subprocess.run(['git', *who, *args], cwd=cwd, capture_output=True, text=True, check=False)
                self.assertEqual(done.returncode, 0, done.stderr)
                return done.stdout

            public, snap = tmp / 'public.git', tmp / 'snapshot'
            run('init', '-q', '--bare', '-b', 'main', str(public))
            snap.mkdir()
            run('init', '-q', '-b', 'main', cwd=snap)
            (snap / 'keep.txt').write_text('2\n')
            run('add', '-A', cwd=snap)
            run('commit', '-q', '-m', 'Kilburn', cwd=snap)

            def go(folder):
                env = dict(
                    SNAPSHOT=str(snap),
                    PUBLIC=str(tmp / folder),
                    ADDRESS=str(public),
                    VERSION='9.9.9',
                    PUBLISH_NAME='the Kilburn authors',
                    PUBLISH_EMAIL='1+p@users.noreply.github.com',
                )
                return subprocess.run(
                    ['bash', '-c', block], cwd=str(tmp), capture_output=True, text=True, env=dict(os.environ, **env)
                )

            seed = tmp / 'seed'
            run('clone', '-q', str(public), str(seed))
            (seed / 'a.txt').write_text('1\n')
            run('add', '-A', cwd=seed)
            run('commit', '-q', '-m', 'Kilburn 1', cwd=seed)
            run('push', '-q', 'origin', 'main', cwd=seed)
            first = go('one')
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            run('push', '-q', 'origin', 'main', cwd=tmp / 'one')
            again = go('two')  # the public repository now holds exactly these files
            self.assertEqual(again.returncode, 1, again.stdout + again.stderr)
            self.assertIn('nothing to commit', again.stderr)
            self.assertNotIn('the Kilburn authors', again.stdout)  # no author line: it did not look like a release
            self.assertEqual(run('log', '-1', '--format=%s', cwd=tmp / 'two').strip(), 'Kilburn 9.9.9')  # the older one
            self.assertEqual(
                run('rev-parse', 'HEAD', cwd=tmp / 'two'), run('rev-parse', 'origin/main', cwd=tmp / 'two')
            )  # and no new commit
            used = go('two')  # a folder that exists is refused first, in words
            self.assertEqual(used.returncode, 1)
            self.assertIn('exists', used.stderr)


if __name__ == '__main__':
    unittest.main()
