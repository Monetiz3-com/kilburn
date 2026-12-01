"""The guard's look at a project's scripts on a very large project: it stats only the files it reads (not every path git
lists), reads a package file's `scripts` and not its dependency lists, finds a submodule from git's own list, and, built
at the shape of a 60,000-file workspace, holds well under a third of its time limit (a slow test)."""

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
from _paths import slow

from freshstart import runsigns


def sh(root, *argv):
    return subprocess.run(['git', '-C', str(root)] + list(argv), capture_output=True, text=True, check=True).stdout


def build(packages, per_package, scripts=0):
    """A committed project: `packages` folders each with a package file (a long dependency list), a makefile and
    `per_package` plain source files; `scripts` of them also hold a shell script."""
    root = Path(tempfile.mkdtemp())
    sh(root, 'init', '-q', '-b', 'main')
    for n in range(packages):
        d = root / 'packages' / ('p%d' % n)
        (d / 'src').mkdir(parents=True)
        for i in range(per_package):
            (d / 'src' / ('f%d.ts' % i)).write_text('export const x = %d\n' % i)
        pkg = {
            'name': 'm%d' % n,
            'scripts': {'test': 'jest', 'build': 'tsc', 'lint': 'eslint src'},
            'dependencies': {'dep-%d' % i: '^1.%d.0' % i for i in range(60)},
        }
        (d / 'package.json').write_text(json.dumps(pkg, indent=2))
        (d / 'Makefile').write_text('all: build\nbuild:\n\tcc x.c\n')
        if n < scripts:
            (d / 'run.sh').write_text('#!/bin/sh\necho hi\n')
    sh(root, 'add', '-A')
    sh(root, '-c', 'user.email=a@b', '-c', 'user.name=n', 'commit', '-qm', 'i')
    return root


class Cheap(unittest.TestCase):
    def test_the_look_stats_the_files_it_reads_not_every_path_git_lists(self):
        root = build(20, 100, scripts=5)  # about 2,000 tracked paths, 45 of them scripts, makefiles or package files
        calls = []
        real = {name: getattr(os, name) for name in ('stat', 'lstat')}
        isdir = os.path.isdir

        def counting(name):
            def go(path, *a, **k):
                calls.append(str(path))
                return real[name](path, *a, **k)

            return go

        def isdir_counting(path):
            calls.append(str(path))
            return isdir(path)

        with (
            mock.patch.object(os, 'stat', counting('stat')),
            mock.patch.object(os, 'lstat', counting('lstat')),
            mock.patch.object(os.path, 'isdir', isdir_counting),
        ):
            got = runsigns.named(root)
        sources = [c for c in calls if c.endswith('.ts')]
        self.assertEqual(sources, [])  # a source file is never looked at
        # about three calls for each file it does read; the folders above the project (a few calls for each, and a long
        # folder path has many) are the path's, not the number of files the look reads
        inside = [c for c in calls if c.startswith(str(root) + os.sep)]
        self.assertLess(len(inside), 45 * 4, len(inside))
        self.assertEqual([n for n in got if n.startswith(('incomplete', 'special', 'unread'))], [])

    def test_a_package_files_dependency_lists_are_not_scripts_and_its_scripts_are(self):
        root = build(1, 1)
        (root / 'package.json').write_text(
            json.dumps({'scripts': {'ship': 'npm publish'}, 'dependencies': {'deploy-tool': '^1.0.0'}})
        )
        sh(root, 'add', '-A')
        got = runsigns.named(root)
        self.assertIn('run:ship', got)
        self.assertNotIn('run:deploy-tool', got)  # a dependency of that name is not a script of that name
        (root / 'package.json').write_text('{"scripts": {"ship": "npm publish",}}')  # not valid JSON: read by pairs
        self.assertIn('run:ship', runsigns.named(root))

    def test_a_submodule_is_found_from_gits_own_list_and_named_as_nested(self):
        root = build(1, 1)
        sha = sh(root, 'rev-parse', 'HEAD').strip()
        sh(root, 'update-index', '--add', '--cacheinfo', '160000,%s,vendor/lib' % sha)
        got = runsigns.named(root)
        self.assertIn('nested:vendor/lib', got)
        self.assertNotIn('file:vendor/lib', got)


@slow
class VeryLarge(unittest.TestCase):
    def test_a_sixty_thousand_file_workspace_is_looked_at_well_inside_a_third_of_the_limit(self):
        root = build(600, 97, scripts=200)  # about 60,000 tracked paths, 600 package files, 600 makefiles
        self.assertGreater(len(sh(root, 'ls-files').split('\n')), 58000)
        began = time.monotonic()
        got = runsigns.named(root)
        took = time.monotonic() - began
        self.assertLess(took, runsigns.SECONDS / 3, '%.2f seconds' % took)
        self.assertEqual([n for n in got if n.startswith(('incomplete', 'special'))], [])


if __name__ == '__main__':
    unittest.main()
