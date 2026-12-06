"""What a Mac does that Linux does not, held by tests that need no Mac: names that differ only by letter case, a
temporary folder reached through a link, a socket path under a long temporary folder, and no GNU-only flag in a
command the kit runs."""

import os
import re
import shutil
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_hook
import test_plan

from helpers import needs_sockets
from sfk import hook, mergejob, plan

KIT = Path(__file__).resolve().parent.parent
SCRIPTS = [KIT / 'scripts' / 'factory.py'] + [
    p for d in _paths.CODE_FOLDERS for p in sorted((KIT / 'scripts' / d).glob('*.py'))
]


class LetterCase(unittest.TestCase):
    def test_a_closed_folder_is_closed_whatever_the_case(self):
        c = test_hook.Ctx(FACTORY_TASK_PATHS='')
        for name in ('.git/hooks/x', '.GIT/hooks/x', '.Factory/x', '.GITHUB/workflows/a.yml', '.Claude/s.json'):
            block = hook.check_write(str(c.wt / name), str(c.wt), c.ctx)
            self.assertEqual((block or {}).get('rule'), 'closed-dir', name)
        self.assertIsNone(hook.check_write(str(c.wt / 'Src' / 'a.py'), str(c.wt), c.ctx))

    def test_a_credential_file_is_a_credential_file_whatever_the_case(self):
        c = test_hook.Ctx()
        for cmd in ('cat .ENV', 'cat .Env', 'cat .NETRC', 'cat ~/.Git-Credentials', 'cat ~/.CONFIG/gh/hosts.yml'):
            block = hook.check_bash(cmd, c.ctx, str(c.wt))
            self.assertIn((block or {}).get('rule'), ('secret', 'secret-file'), cmd)
        self.assertIsNone(hook.check_bash('cat .env.example', c.ctx, str(c.wt)))

    def test_the_closed_records_and_approval_folders_are_closed_whatever_the_case(self):
        base = Path(tempfile.mkdtemp())
        c = test_hook.Ctx(FACTORY_APPROVAL_DIR=str(base / 'Approvals'), FACTORY_RECORDS_DIR=str(base / 'Records'))
        for folder in ('Approvals', 'APPROVALS', 'approvals', 'Records', 'RECORDS'):
            where = str(base / folder / 'x.json')
            self.assertTrue(hook.check_write(where, str(c.wt), c.ctx), folder)
            if 'approvals' in folder.lower():  # a shell command names the approvals folder; the records are the tools'
                self.assertTrue(hook.check_bash('cat ' + where, c.ctx, str(c.wt)), folder)
        self.assertTrue(hook.check_read(str(base / 'RECORDS' / 'x.json'), str(c.wt), c.ctx))

    def test_the_merge_job_forbids_a_kit_folder_whatever_the_case(self):
        rules = {'forbidden': list(mergejob.ALWAYS_FORBIDDEN), 'allowed': ['**'], 'kind': 'build', 'id': 'T1'}
        said = mergejob.scope_problems(['.GITHUB/workflows/a.yml', 'Docs/Tasks/T1/x.md', 'src/a.py'], rules)
        self.assertEqual(len(said), 2, said)

    def test_two_names_that_differ_only_by_case_are_a_plan_problem(self):
        root = test_plan.plan_dir(tree=['docs/tasks/T1/spec.md', 'docs/tasks/t1/spec.md', 'Readme.md'])  # git's tree
        said = [x for x in plan.check(root) if 'only by letter case' in x]
        self.assertTrue(any('t1' in x.lower() for x in said), said)
        self.assertTrue(any('Readme.md' in x or 'README.md' in x for x in said), said)
        self.assertEqual([x for x in plan.check(test_plan.plan_dir()) if 'letter case' in x], [])


class TheKitHoldsNoCaseClash(unittest.TestCase):
    def test_no_two_tracked_files_differ_only_by_case(self):
        import subprocess

        names = subprocess.run(['git', 'ls-files'], cwd=str(KIT), capture_output=True, text=True).stdout.split('\n')
        seen = {}
        for n in filter(None, names):
            self.assertNotIn(n.lower(), seen, '%s and %s differ only by case' % (n, seen.get(n.lower())))
            seen[n.lower()] = n


class PathsOnAMac(unittest.TestCase):
    def test_a_worktree_reached_through_a_link_is_the_same_worktree(self):
        """/tmp is a link to /private/tmp on a Mac: the same folder by two names must be judged alike."""
        c = test_hook.Ctx(FACTORY_TASK_PATHS='')
        link = Path(tempfile.mkdtemp()) / 'via-link'
        os.symlink(str(c.tmp), str(link))
        for base in (c.wt, link / 'project' / '.factory' / 'work' / '7'):
            self.assertIsNone(hook.check_write(str(base / 'src' / 'a.py'), str(base), c.ctx), base)
            self.assertEqual(hook.check_write(str(base / '.git' / 'x'), str(base), c.ctx)['rule'], 'closed-dir')

    def long_tmp(self):
        base = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(base), True))
        long = base / 'a-long-folder-name'  # at least one level, also when the temporary folder is already long
        while len(str(long)) < 120:
            long = long / 'a-long-folder-name'
        long.mkdir(parents=True)
        return long

    def open_session(self, tmp):
        from fake import CFG
        from sfk import relay

        root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(str(root), True))
        with mock.patch.object(tempfile, 'tempdir', str(tmp)):
            return relay.Relay(CFG, root, environ={}).open(3, 'builder', root)

    @needs_sockets
    def test_a_socket_is_made_and_reached_under_a_temporary_folder_too_long_for_it(self):
        """A Mac's TMPDIR can be long enough that `relay.sock` inside it is past the limit of a unix socket path: the
        session takes a short folder instead, and a client connects to it."""
        with self.open_session(self.long_tmp()) as s:
            self.assertLessEqual(len(s.path), 100, s.path)
            c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            c.connect(s.path)
            c.close()

    def test_no_short_folder_anywhere_is_said_in_words(self):
        from sfk import relay
        from sfk.common import FactoryError

        with mock.patch.object(relay.tempfile, 'mkdtemp', side_effect=OSError('no room')):
            with self.assertRaises(FactoryError) as e:
                relay.short_folder('sfkr-')
        self.assertIn('set TMPDIR to a short folder', str(e.exception))


GNU_ONLY = re.compile(
    r'\bsed -i\b|\bdate -d\b|\bdate --date|\breadlink -f\b|\bstat -c\b|\bgrep -[a-zA-Z]*P\b|\bxargs -r\b|\bsort -V\b'
    r"|\btac\b|\brealpath\b|\bflock\b|\bsetsid\b|\bmktemp -[a-z]*t\b|--no-run-if-empty|\bcp -a\b|\bfind\b[^'\"]*-printf"
    r'|\bsha256sum\b|\bmd5sum\b|\bbase64 -d\b|\bnproc\b|\btimeout [0-9]'
    r'|\bmktemp(?: -[a-z]+)*\s*(?=$|[);|&`])'  # no template: a Mac makes the folder under its own temporary folder
)


class NoGnuOnlyFlag(unittest.TestCase):
    @staticmethod
    def gnu_text(paths, reads=()):
        """Where a string of these files (docstrings left out) holds a form only GNU tools read; `reads`: files whose
        strings are read, not run."""
        import ast

        found = []
        for path in paths:
            tree = ast.parse(path.read_text())
            docs = {
                id(n.body[0].value)
                for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef))
                and n.body
                and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)
            }
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                    m = GNU_ONLY.search(n.value)
                    said = reads.get(path.name, ()) if isinstance(reads, dict) else None
                    if m and not (any(f in n.value for f in said) if said is not None else path.name in reads):
                        found.append('%s:%d %s' % (path.name, n.lineno, m.group(0)))
        return found

    def test_no_command_the_kit_runs_uses_a_flag_only_gnu_tools_have(self):
        reads = (
            'hook.py',
            'classifier.py',
            'review.py',
            'leaks.py',
            'wrapped.py',
            'sources.py',
            'codeok.py',
        )  # they read, not run
        self.assertEqual(self.gnu_text(SCRIPTS, reads), [])

    def test_no_script_the_walks_write_for_their_project_uses_one_either(self):
        walks = sorted(
            Path(__file__).resolve().parent.glob('walk*.py')
        )  # the project's formatter and tests run on a Mac
        self.assertTrue(walks)
        self.assertEqual(self.gnu_text(walks), [])

    def test_no_string_a_test_runs_uses_one_either(self):
        here = Path(__file__).resolve().parent
        everything = sorted(here.glob('test_*.py')) + [here / 'helpers.py', here / 'repo_helpers.py']
        reads = {  # the strings that name a form to be read, not run: by their words, never a whole file
            'test_w18_mac.py': (
                '--no-run-if-empty',  # the rule itself
                'FORMAT = """#!/bin/sh\nsed -i',  # a script the rule must find
                'sed -i s/a/b/ f',
                'date -d yesterday',
                'readlink -f x',
                'readlink -f',  # the names a later test lists as read, not run
                'flock ',
                'stat -c %s f',
                'grep -P x f',
                'sort -V',
                'sed -i s/a/b/ .github',  # the words listed below, spelt again here
                'sed -i s/a/b/ .factory',
                'setsid ./run-server',
                'that leaves the group (`setsid`',
                'timeout 5 ',
                'fcntl.flock(',
                'os.setsid(); os.execvp',
                'mktemp',  # the rule's own examples of a call with no template
            ),
            'test_h092_guard.py': ('timeout 5 ', 'flock x '),  # the wrappers a container run is refused behind
            'test_w22_g_wrapped.py': ('timeout ', 'flock '),  # the wrappers a command is refused through
            'test_w22_g_sources.py': ('readlink -f',),  # a read the guard must refuse
            'test_the_work_area_and_the_guard_in_daily_use.py': ('mktemp',),  # a line the guard judges
            'test_w21_agent_servers.py': ('mktemp',),  # the stand-in of a Mac's mktemp, and where its folder must be
            'test_hook.py': ('sed -i s/a/b/ .github/workflows/ci.yml',),  # a command the hook must refuse
            'test_w18_cutover.py': ('sed -i s/a/b/ .factory/config.json',),
            'test_w21_servers_hook.py': ('setsid ./run-server',),
            'test_settings_doc.py': ('that leaves the group (`setsid`',),  # the words of a page
            'test_attacks_h2_round6.py': ('timeout 5 ',),  # data
            'test_attacks_small.py': ('fcntl.flock(fd, fcntl.LOCK_EX)',),  # Python's own lock, not the command
            'test_git_across_processes.py': ('fcntl.flock(f, fcntl.LOCK_EX)',),
            'helpers.py': ('os.setsid(); os.execvp',),  # the portable form itself
        }
        self.assertEqual(self.gnu_text(everything, reads), [])

    def test_the_text_of_a_walk_is_read_by_the_same_rule(self):
        import tempfile

        bad = Path(tempfile.mkdtemp()) / 'walk_x.py'
        bad.write_text('FORMAT = """#!/bin/sh\nsed -i "s/a/b/" "$f"\n"""\n')
        self.assertEqual(len(self.gnu_text([bad])), 1)

    def test_the_rule_finds_the_forms_it_is_for(self):
        for text in (
            'sed -i s/a/b/ f',
            'date -d yesterday',
            'readlink -f x',
            'stat -c %s f',
            'grep -P x f',
            'sort -V',
            'd=$(mktemp -d) || exit 125',
            'mktemp',
        ):
            self.assertTrue(GNU_ONLY.search(text), text)
        for text in ('d=$(mktemp -d "${TMPDIR:-/tmp}/x.XXXXXX")', 'mktemp /tmp/x.XXXXXX', 'tempfile.mktemp_name'):
            self.assertFalse(GNU_ONLY.search(text), text)  # a template says where


if __name__ == '__main__':
    unittest.main()
