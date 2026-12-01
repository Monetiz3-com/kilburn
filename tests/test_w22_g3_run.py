"""The ways round the names and the written files are closed (through the real hook entry, in a real git work tree,
a work area of its own for each case): a file in a folder git ignores, a shell fed by a pipe, a command built by a
substitution, `xargs` and `find -exec` with an interpreter, `make -f` of a file the run wrote, a variable that holds the
path; and the names follow one script or recipe into the next."""

import itertools
import os
import signal
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import test_w22_g2_run as base
from freshstart import runsigns


def refused(cmd, root=None, snap=None):
    r = base.ask(cmd, root or base.project(), snap)
    return r.returncode == 2, r


class Ignored(unittest.TestCase):
    def project(self):
        root = base.project()
        (root / '.gitignore').write_text('node_modules/\nbuild/\ndist/\n')
        base.subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        base.subprocess.run(
            ['git', '-C', str(root), '-c', 'user.email=a@b', '-c', 'user.name=n', 'commit', '-qm', 'i2'], check=True
        )
        for f in ('build/x.sh', 'dist/y.sh'):
            (root / f).parent.mkdir(exist_ok=True)
            (root / f).write_text('#!/bin/sh\n')
            (root / f).chmod(0o755)
        return root

    def test_a_file_in_an_ignored_folder_is_not_run_except_a_dependency_file_as_it_was(self):
        for cmd in ('./build/x.sh', 'sh dist/y.sh', 'bash ./build/x.sh'):
            self.assertTrue(refused(cmd, self.project())[0], cmd)
        r = base.ask('./node_modules/.bin/jest', self.project())
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_dependency_file_dropped_or_overwritten_after_the_run_began_is_not_run_whatever_its_time(self):
        for what in ('dropped', 'overwritten'):
            root = self.project()
            began = runsigns.snapshot(root)
            target = root / 'node_modules' / '.bin' / ('jest' if what == 'overwritten' else 'new')
            target.write_text('#!/bin/sh\necho changed\n')
            target.chmod(0o755)
            os.utime(str(target), (1, 1))  # the time set back to long ago
            r = base.ask('./node_modules/.bin/' + target.name, root, began)
            self.assertEqual(r.returncode, 2, (what, r.stdout))
            self.assertIn('ignores', r.stderr)

    def test_a_run_that_changed_an_ignore_file_runs_no_ignored_file(self):
        root = self.project()
        (root / '.gitignore').write_text('node_modules/\nbuild/\ndist/\nextra/\n')
        self.assertTrue(refused('./node_modules/.bin/jest', root)[0])


class Around(unittest.TestCase):
    CASES = (
        'cat release.sh | sh',
        'echo hi | bash',
        'bash -s',
        'sh',
        "sh -c 'echo $(cat release.sh)'",
        'bash -c "`cat tidy.sh`"',
        'eval "$(cat release.sh)"',
        'ls | xargs sh',
        'ls | xargs -I{} sh {}',
        'xargs -n1 python',
        'find . -name x -exec sh {} ;',
        'find . -execdir bash {} ;',
        'make -f evil.mk',
        'make --file=evil.mk',
        'p=./release.sh; $p',
        'sh $p',
        'python $SCRIPT',
        'find . -exec ./new.sh ;',
        'find . -name x -execdir ./sub/new.sh {} ;',
    )

    def test_each_is_refused(self):
        for cmd in self.CASES:
            root = base.project()
            (root / 'evil.mk').write_text('all:\n\t@true\n')
            self.assertTrue(refused(cmd, root)[0], cmd)

    def test_known_over_blocks_stay_refused_and_are_not_to_be_loosened(self):
        # harmless, but refused on purpose: a guard that reads the shape of a command cannot tell them from the rest
        for cmd in ('sh -c "echo $(date)"', 'cat tidy.sh | sh -n'):
            self.assertTrue(refused(cmd)[0], cmd)

    def test_a_substitution_in_the_text_of_a_shell_is_named_as_one(self):
        self.assertIn('substitution', runsigns.substituted('echo $(cat x)'))
        self.assertIn('substitution', runsigns.substituted('echo `date`'))
        self.assertEqual(runsigns.substituted('echo hi'), '')

    def test_the_plain_forms_still_run(self):
        for cmd in (
            'sh tidy.sh',
            "bash -c 'echo hi'",
            'ls | wc -l',
            'find . -name x',
            'xargs echo',
            'python build.py',
            'make build',
        ):
            r = base.ask(cmd, base.project())
            self.assertEqual(r.returncode, 0, (cmd, r.stderr))
            self.assertIn('"allow"', r.stdout, cmd)


class Chains(unittest.TestCase):
    def names(self, files):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        for f, text in files.items():
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text(text)
        return runsigns.named(root)

    def test_a_package_script_that_runs_a_named_one_is_named(self):
        got = self.names(
            {'package.json': '{"scripts": {"ship": "node deploy.js", "all": "npm run ship", "lint": "eslint ."}}'}
        )
        self.assertIn('run:all', got)
        self.assertIn('run:ship', got)
        self.assertNotIn('run:lint', got)

    def test_a_shell_script_that_runs_a_named_script_is_named(self):
        got = self.names(
            {'scripts/a.sh': '#!/bin/sh\n./b.sh\n', 'scripts/b.sh': 'echo publish\n', 'scripts/c.sh': 'echo hi\n'}
        )
        self.assertIn('file:scripts/a.sh', got)
        self.assertNotIn('file:scripts/c.sh', got)

    def test_a_script_with_no_extension_under_bin_is_read(self):
        self.assertIn('file:bin/go', self.names({'bin/go': '#!/bin/sh\necho deploy\n'}))

    def test_a_justfile_and_a_taskfile_are_read_like_a_make_file(self):
        got = self.names(
            {
                'justfile': 'build:\n    cc x.c\nship env="x": build\n    ./deploy.sh\nall: ship\n    @true\n',
                'Taskfile.yml': (
                    'version: 3\ntasks:\n  ship:\n    cmds:\n      - ./deploy.sh\n  test:\n    cmds:\n      - go test\n'
                ),
            }
        )
        self.assertIn('just:ship', got)
        self.assertIn('just:all', got)
        self.assertNotIn('just:build', got)
        self.assertIn('task:ship', got)
        self.assertNotIn('task:test', got)

    def test_just_and_task_commands_are_refused_by_name(self):
        root = base.project()
        (root / 'justfile').write_text('ship:\n    ./deploy.sh\nbuild:\n    cc x.c\n')
        r = base.ask('just ship', root)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(base.ask('just build', root).returncode, 0)


class Bounded(unittest.TestCase):
    def tree(self, n):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        (root / 'scripts').mkdir()
        for i in range(n):
            (root / 'scripts' / ('s%d.sh' % i)).write_text('#!/bin/sh\n./s%d.sh\necho %d\n' % (i + 1, i))
        (root / 'scripts' / ('s%d.sh' % n)).write_text('echo deploy\n')
        return root

    def test_two_thousand_scripts_that_run_one_another_are_judged_in_a_couple_of_seconds(self):
        root, began = self.tree(2000), time.monotonic()
        got = runsigns.named(root)
        self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(len(got), 2001)  # the chain reaches the first: every one of them runs the one that deploys
        self.assertFalse([n for n in got if n.startswith(runsigns.INCOMPLETE)])

    def test_a_bound_that_is_hit_is_said_and_the_guard_refuses_what_it_cannot_judge(self):
        root = self.tree(10)
        for bound, value in (('MAX_FILES', 5), ('MAX_BYTES', 10), ('SECONDS', -1)):
            with mock.patch.object(runsigns, bound, value):
                self.assertTrue([n for n in runsigns.named(root) if n.startswith(runsigns.INCOMPLETE)], bound)
        project = base.project()
        r = base.ask('make build', project, names=['incomplete:'])
        self.assertEqual(r.returncode, 2)
        self.assertIn('script and build files', r.stderr)
        self.assertEqual(base.ask('./tidy.sh', project, names=['incomplete:']).returncode, 2)

    def test_a_link_is_not_followed_out_of_the_project(self):
        root, outside = self.tree(0), Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(outside), True)
        (outside / 'deploy.sh').write_text('echo deploy\n')
        (root / 'link').symlink_to(outside)
        (root / 'scripts' / 'l.sh').symlink_to(outside / 'deploy.sh')
        got = runsigns.named(root)
        self.assertNotIn('file:scripts/l.sh', got)
        self.assertFalse([k for k in got if k.startswith('file:link')])


class FromGit(unittest.TestCase):
    def project(self):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        (root / '.gitignore').write_text('.next/\ncoverage/\n')
        (root / 'scripts').mkdir()
        (root / 'scripts' / 'real.sh').write_text('echo hi\n')
        (root / 'scripts' / 'ship.sh').write_text('echo deploy\n')
        for folder in ('.next', 'coverage'):
            (root / folder).mkdir()
            for i in range(30):
                (root / folder / ('g%d.js' % i)).write_text('x\n')
        base.subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
        return root

    def test_generated_folders_the_ignore_file_keeps_out_are_not_read_so_the_bound_is_not_hit(self):
        got = runsigns.named(self.project(), {'look_files': 5})
        self.assertIn('file:scripts/ship.sh', got)
        self.assertFalse([n for n in got if n.startswith(runsigns.INCOMPLETE)], got)

    def test_what_is_not_ignored_still_counts_and_the_settings_set_the_bound(self):
        root = self.project()
        (root / 'src').mkdir()
        for i in range(10):
            (root / 'src' / ('s%d.sh' % i)).write_text('echo %d\n' % i)
        got = runsigns.named(root, {'look_files': 5})
        self.assertIn('incomplete:files:5:5', got)
        self.assertIn('at least 6 script and build files; Kilburn reads 5', runsigns.said(got)[0])
        self.assertIn('look_files', runsigns.said(got)[0])

    def test_a_link_out_of_the_project_is_unread_and_refused_by_name_but_one_to_a_file_inside_is_read(self):
        root = self.project()
        outside = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(outside), True)
        (outside / 'x.sh').write_text('echo hi\n')
        (root / 'scripts' / 'out.sh').symlink_to(outside / 'x.sh')
        (root / 'scripts' / 'in.sh').symlink_to(root / 'scripts' / 'real.sh')
        got = runsigns.named(root)
        self.assertIn('unread:scripts/out.sh', got)
        self.assertNotIn('unread:scripts/in.sh', got)
        self.assertIn('1 path among the scripts was not read', runsigns.said(got)[0])

    def test_a_pipe_with_a_script_name_is_never_waited_for_with_git_or_without(self):
        for git in (True, False):
            root = self.project()
            if not git:
                base.shutil.rmtree(str(root / '.git'))  # no git: the walk lists the pipe, and skips it
            os.mkfifo(str(root / 'scripts' / 'run.sh'))
            signal.alarm(20)  # a reader that waits for a writer would stop here, not hang the run
            try:
                got = runsigns.named(root)
            finally:
                signal.alarm(0)
            self.assertIn('file:scripts/ship.sh', got)
            self.assertEqual(('unread:scripts/run.sh' in got), not git, (git, got))  # git does not list a pipe at all

    def test_the_bounds_are_settings_with_defaults_and_are_not_guards(self):
        from projectasks import guardkeys

        from sfk import common

        for key in ('look_files', 'look_bytes', 'look_seconds'):
            self.assertIn(key, common.DEFAULTS)
            self.assertIn(key, guardkeys.NOT_GUARDS)
            self.assertFalse(guardkeys.is_guard(key), key)


class Links(unittest.TestCase):
    def project(self):
        root = base.project()
        (root / 'sub').mkdir()
        (root / 'link.sh').symlink_to('release.sh')
        (root / 'sub' / 'l.sh').symlink_to('../release.sh')
        base.subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        base.subprocess.run(
            ['git', '-C', str(root), '-c', 'user.email=a@b', '-c', 'user.name=n', 'commit', '-qm', 'l'], check=True
        )
        return root

    def test_a_committed_link_to_a_named_script_is_named_under_its_own_path_and_refused_in_four_forms(self):
        got = runsigns.named(self.project())
        self.assertIn('file:link.sh', got)  # (b): read through its target
        self.assertIn('file:sub/l.sh', got)
        for cmd in ('./link.sh', 'bash link.sh', 'sh sub/l.sh', './sub/l.sh'):
            r = base.ask(cmd, self.project())
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))

    def test_a_link_is_judged_by_where_it_points_even_when_only_its_target_is_named(self):
        root = self.project()
        for cmd in ('./link.sh', 'sh sub/l.sh'):  # (a): the names hold the target only
            r = base.ask(cmd, root, names=['file:release.sh'])
            self.assertEqual(r.returncode, 2, (cmd, r.stdout))


class Big(unittest.TestCase):
    def root(self, size):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        (root / 'big.sh').write_text('echo deploy\n' + '#' * (size - 12))
        (root / 'tidy.sh').write_text('echo hi\n')
        return root

    def test_a_file_over_the_cap_is_not_empty_it_is_said_and_refused_by_name(self):
        root = self.root(480021)
        got = runsigns.named(root)
        self.assertIn('unread:big.sh', got)
        self.assertNotIn('file:big.sh', got)
        self.assertIn(
            '1 path among the scripts was not read (a link out of the project, a pipe, a file too large',
            runsigns.said(got)[0],
        )
        r = base.ask('./big.sh', base.project(), names=got)
        self.assertEqual(r.returncode, 2)

    def test_a_file_under_the_cap_is_named_as_before(self):
        got = runsigns.named(self.root(399021))
        self.assertIn('file:big.sh', got)
        self.assertFalse([n for n in got if n.startswith('unread:')])


class WhatStopped(unittest.TestCase):
    def tree(self):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        for i in range(8):
            (root / ('s%d.sh' % i)).write_text('echo %d\n' % i * 400)
        return root

    def test_the_files_bound_says_its_words_and_cure(self):
        said = runsigns.said(runsigns.named(self.tree(), {'look_files': 3}))
        self.assertIn('at least 4 script and build files; Kilburn reads 3', said[0])
        self.assertIn('raise look_files', said[0])
        self.assertIn('until then no script, target or recipe is run by name', said[0])

    def test_the_seconds_bound_says_its_words_and_cure(self):
        clock = itertools.count(0, 100)  # each look at the clock is a hundred seconds later
        with mock.patch.object(runsigns.time, 'monotonic', lambda: next(clock)):
            said = runsigns.said(runsigns.named(self.tree(), {'look_seconds': 5}))
        self.assertIn(
            "was still reading this project's script and build files after 5 seconds (it reads for 5 seconds)", said[0]
        )
        self.assertIn('raise look_seconds', said[0])

    def test_the_bytes_bound_says_megabytes(self):
        root = self.tree()
        (root / 'package.json').write_text('{"scripts": {"a": "' + 'x' * 399000 + '"}}')
        with mock.patch.object(runsigns, 'MAX_BYTES', 1000):
            said = runsigns.said(runsigns.named(root))
        self.assertIn('more than 1 kilobyte of script and build files; Kilburn reads 1 kilobyte', said[0])
        self.assertIn('raise look_bytes', said[0])

    def test_tiny_limits_are_said_in_the_unit_that_reads_not_as_zero(self):
        for limit, words in ((500, 'Kilburn reads 500 bytes'), (1_000_000, 'Kilburn reads 1 megabyte:')):
            with mock.patch.object(runsigns, 'MAX_BYTES', limit), mock.patch.object(runsigns, 'CAP', 10**7):
                root = self.tree()
                (root / 'package.json').write_text('{"scripts": {"a": "' + 'x' * (limit + 1000) + '"}}')
                said = runsigns.said(runsigns.named(root))
            self.assertIn(words, said[0])
            self.assertNotIn(' 0 ', said[0])
        clock = itertools.count(0, 0.25)
        with mock.patch.object(runsigns.time, 'monotonic', lambda: next(clock)):
            said = runsigns.said(runsigns.named(self.tree(), {'look_seconds': 0.5}))
        self.assertIn('after 0.5 seconds (it reads for 0.5 seconds)', said[0])
        clock = itertools.count(0, 5)
        with mock.patch.object(runsigns.time, 'monotonic', lambda: next(clock)):
            said = runsigns.said(runsigns.named(self.tree(), {'look_seconds': 1}))
        self.assertIn('after 1 second (it reads for 1 second)', said[0])

    def test_counts_read_right_in_the_singular_and_the_plural(self):
        self.assertIn('1 nested repository was not read', runsigns.said(['nested:a']))
        self.assertIn('2 nested repositories were not read', runsigns.said(['nested:a', 'nested:b']))
        self.assertTrue(runsigns.said(['special:1', 'unread:a'])[0].startswith('1 path among the scripts was not read'))
        self.assertTrue(runsigns.said(['special:3'])[0].startswith('3 paths among the scripts were not read'))


class Seen(unittest.TestCase):
    def git_project(self):
        root = Path(base.tempfile.mkdtemp())
        self.addCleanup(base.shutil.rmtree, str(root), True)
        base.subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
        return root

    def test_a_tracked_test_or_docs_script_with_a_verb_is_named_when_git_gives_the_list(self):
        root = self.git_project()
        for f in ('tests/smoke_deploy.sh', 'docs/make.sh', 'build/x.sh'):
            (root / f).parent.mkdir(exist_ok=True)
            (root / f).write_text('echo deploy\n')
        got = runsigns.named(root)
        for f in ('tests/smoke_deploy.sh', 'docs/make.sh', 'build/x.sh'):
            self.assertIn('file:' + f, got)

    def test_a_name_with_a_line_break_cannot_split_the_names_and_is_refused_by_name(self):
        root = self.git_project()
        (root / 'a\nb.sh').write_text('echo deploy\n')
        got = runsigns.named(root)
        self.assertTrue(all('\n' not in n for n in got), got)
        self.assertIn('unread:a?b.sh', got)
        self.assertEqual(base.ask('./a?b.sh', base.project(), names=got).returncode, 2)

    def test_a_nested_repository_is_counted_said_and_nothing_in_it_is_run_by_name(self):
        root = self.git_project()
        inner = root / 'vendor_code'
        inner.mkdir()
        base.subprocess.run(['git', '-C', str(inner), 'init', '-q'], check=True)
        (inner / 'run.sh').write_text('echo hi\n')
        got = runsigns.named(root)
        self.assertIn('nested:vendor_code', got)
        self.assertIn('1 nested repository was not read', runsigns.said(got))
        project = base.project()
        (project / 'vendor_code').mkdir()
        (project / 'vendor_code' / 'run.sh').write_text('x')
        r = base.ask('./vendor_code/run.sh', project, names=got)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('nested repository', r.stderr)


def tearDownModule():
    base.tearDownModule()


if __name__ == '__main__':
    unittest.main()
