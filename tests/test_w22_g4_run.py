"""The owner's way out of the look at a project's scripts (through the real hook entry, in a real git work tree, a work
area of its own for each case): a test helper whose text mentions a release verb puts `npm test`, `make test` and the
script that runs it on the list, the refusal names the file and the way out, and a file the owner lists in
`deploy_files_ok` is not named by what it holds (what it runs still is). And the paths the look did not read are
refused by their own sentence, through the hook, for a file that is really in the work tree."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

import test_w22_g2_run as base
from freshstart import hookprobe, runsigns

GIT = ['git', '-c', 'user.email=a@b', '-c', 'user.name=n']


def repo(files, links=()):
    """A committed git project with `files` ({path: text}) and `links` ({path: target}), and its `.factory` folder."""
    root = Path(tempfile.mkdtemp())
    base.ROOTS.append(root)
    for f, text in files.items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(text)
        (root / f).chmod(0o755)
    for f, target in dict(links).items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, root / f)
    for argv in (['init', '-q', '-b', 'main'], ['add', '-A'], ['commit', '-qm', 'i']):
        subprocess.run(GIT[:1] + ['-C', str(root)] + GIT[1:] + argv, check=True, capture_output=True)
    (root / '.factory').mkdir()
    return root


TESTS = {  # the reviewer's project: a package script, a make target and a script, all running a helper that greps
    'package.json': '{"scripts": {"test": "bash tests/run.sh"}}',
    'Makefile': 'test:\n\tbash tests/run.sh\n',
    'tests/run.sh': '#!/bin/sh\nbash tests/helper.sh\n',
    'tests/helper.sh': '#!/bin/sh\ngrep -q "deploy" out.txt\n',
}
LIST = {'deploy_files_ok': ['tests/helper.sh']}


def ask(cmd, root, cfg=None):
    return base.ask(cmd, root, names=runsigns.named_why(root, cfg))


class TheWayOut(unittest.TestCase):
    def test_a_helper_that_greps_for_a_verb_refuses_the_tests_and_the_sentence_says_why_and_the_way_out(self):
        for cmd in ('npm test', 'make test', 'bash tests/run.sh', 'bash tests/helper.sh'):
            r = ask(cmd, repo(TESTS))
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn('tests/helper.sh holds a release command (`deploy`)', r.stderr, cmd)
            self.assertIn('the owner can list it in the settings (deploy_files_ok)', r.stderr, cmd)
            self.assertIn('agent_deny', r.stderr, cmd)

    def test_with_the_helper_in_the_owners_list_the_tests_run(self):
        for cmd in ('npm test', 'make test', 'bash tests/run.sh', 'bash tests/helper.sh', './tests/helper.sh'):
            r = ask(cmd, repo(TESTS), LIST)
            self.assertEqual(r.returncode, 0, (cmd, r.stderr))
        self.assertEqual(runsigns.named(repo(TESTS), LIST), [])

    def test_the_path_may_be_written_as_the_owner_likes(self):
        for way in ('./tests/helper.sh', 'tests//helper.sh', 'tests/../tests/helper.sh'):
            self.assertEqual(runsigns.named(repo(TESTS), {'deploy_files_ok': [way]}), [], way)

    def test_a_listed_helper_that_runs_a_real_release_script_is_still_named_and_so_is_whoever_runs_it(self):
        files = dict(TESTS, **{'tests/helper.sh': '#!/bin/sh\n./release.sh\n', 'release.sh': 'kubectl apply -f x\n'})
        for cmd in ('npm test', 'make test', 'bash tests/run.sh', 'bash tests/helper.sh', './release.sh'):
            r = ask(cmd, repo(files), LIST)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout))
            self.assertIn('release.sh holds a release command (`kubectl apply`)', r.stderr, cmd)

    def test_a_listed_path_that_is_a_link_leaves_the_project_or_was_not_read_is_ignored(self):
        files = {'tests/helper.sh': 'grep deploy out\n', 'real/h.sh': 'grep deploy out\n'}
        root = repo(files, {'tests/link.sh': 'helper.sh', 'out.sh': '/etc/hostname', 'linked': 'real'})
        for listed, still in (
            ('tests/link.sh', 'file:tests/link.sh'),  # a link, whatever it points at
            ('linked/h.sh', 'file:real/h.sh'),  # behind a link to a folder
            ('../elsewhere.sh', 'file:tests/helper.sh'),  # leaves the project
            ('/etc/passwd', 'file:tests/helper.sh'),
            ('out.sh', 'unread:out.sh'),  # not read: a link out of the project
        ):
            got = runsigns.named(root, {'deploy_files_ok': [listed]})
            self.assertIn(still, got, listed)
        big = repo({'big.sh': 'echo deploy\n' + 'x=1\n' * 120000})
        self.assertIn('unread:big.sh', runsigns.named(big, {'deploy_files_ok': ['big.sh']}))  # too large to read

    def test_the_doctor_lines_say_what_was_named_and_why(self):
        names = runsigns.named_why(repo(TESTS))
        said = runsigns.lines(names)
        self.assertTrue(
            any(x.startswith('tests/helper.sh is not run by an agent') and '`deploy`' in x for x in said), said
        )
        self.assertTrue(any('deploy_files_ok' in x for x in said))
        self.assertTrue(any(x.startswith('tests/run.sh') and 'by running tests/helper.sh' in x for x in said), said)
        problem, info, allowed = hookprobe.scripts_report(repo(TESTS), {})
        self.assertEqual((problem, allowed), ('', []))
        self.assertEqual([i for i in info if not i.startswith('agents run ')], said)
        problem, info, allowed = hookprobe.scripts_report(repo(TESTS), LIST)
        self.assertEqual((problem, [i for i in info if not i.startswith('agents run ')]), ('', []))
        self.assertEqual(len(allowed), 1, allowed)

    def test_listing_a_file_is_not_silent_the_owner_is_told_what_was_let_through_and_the_word(self):
        files = dict(TESTS, **{'release.sh': 'kubectl apply -f x\n'})
        got = hookprobe.scripts_report(repo(files), {'deploy_files_ok': ['tests/helper.sh', 'release.sh']})[2]
        self.assertEqual(
            sorted(got),
            [
                'release.sh is listed in deploy_files_ok and holds a release command (`kubectl apply`): '
                'an agent may run it by name',
                'tests/helper.sh is listed in deploy_files_ok and holds a release command (`deploy`): '
                'an agent may run it by name',
            ],
        )
        self.assertEqual(hookprobe.scripts_report(repo(files), {})[2], [])  # not listed: nothing is let through
        clean = dict(files, **{'tests/helper.sh': 'echo fine\n'})
        self.assertEqual(hookprobe.scripts_report(repo(clean), {'deploy_files_ok': ['tests/helper.sh']})[2], [])
        runs = dict(
            files, **{'tests/helper.sh': 'grep deploy out\n./release.sh\n'}
        )  # a listed file that runs one is named, not let through
        self.assertEqual(hookprobe.scripts_report(repo(runs), {'deploy_files_ok': ['tests/helper.sh']})[2], [])

    def test_doctor_prints_them_as_warnings(self):
        import copy
        from unittest import mock

        from onboarding import setup
        from test_w22_fs_p_group4 import CFG

        lines = []
        root = repo(TESTS)
        with mock.patch.dict(os.environ, {'HOME': tempfile.mkdtemp()}):
            setup.doctor(dict(copy.deepcopy(CFG), deploy_files_ok=['tests/helper.sh']), out=lines.append, root=root)
        self.assertTrue(any(x.startswith('warn    tests/helper.sh is listed in deploy_files_ok') for x in lines), lines)

    def test_the_key_is_a_guard_that_lowers_when_a_path_is_added(self):
        from projectasks import guardkeys

        from sfk import common

        self.assertEqual(common.DEFAULTS['deploy_files_ok'], [])
        self.assertTrue(guardkeys.GUARD_KEYS.search('deploy_files_ok'))
        self.assertTrue(guardkeys.ALLOWS.search('deploy_files_ok'))  # a list whose growing weakens


class WhatWasNotRead(unittest.TestCase):
    """The mutant that stops the guard refusing a path marked `unread:` or `nested:` must not survive: the file is
    really in the work tree and the sentence is the one for that case, not the one for a file the run wrote."""

    def test_a_script_too_large_to_read_and_a_link_out_of_the_project_get_their_own_sentence(self):
        def fresh():  # a run is parked after three blocks: one work area for each case
            return repo({'big.sh': 'echo hi\n' + 'x=1\n' * 120000, 'ok.sh': 'echo ok\n'}, {'out.sh': '/etc/hostname'})

        self.assertIn('unread:big.sh', runsigns.named_why(fresh()))
        for cmd in ('./big.sh', 'sh big.sh', './out.sh', 'bash out.sh'):
            root = fresh()
            r = base.ask(cmd, root, names=runsigns.named_why(root))
            self.assertIn(runsigns.UNREAD_SAY, r.stdout + r.stderr, cmd)
            self.assertNotIn('wrote or changed', r.stdout + r.stderr, cmd)
        root = fresh()
        self.assertEqual(base.ask('./ok.sh', root, names=runsigns.named_why(root)).returncode, 0)

    def test_a_script_in_a_nested_repository_gets_its_own_sentence(self):
        root = repo({'a.sh': 'echo a\n'})
        inner = root / 'vendored'
        inner.mkdir()
        (inner / 'run.sh').write_text('#!/bin/sh\necho hi\n')
        (inner / 'run.sh').chmod(0o755)
        for argv in (['init', '-q', '-b', 'main'], ['add', '-A'], ['commit', '-qm', 'i']):
            subprocess.run(GIT[:1] + ['-C', str(inner)] + GIT[1:] + argv, check=True, capture_output=True)
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True, capture_output=True)
        subprocess.run(GIT[:1] + ['-C', str(root)] + GIT[1:] + ['commit', '-qm', 'n'], check=True, capture_output=True)
        names = runsigns.named_why(root)
        self.assertIn('nested:vendored', names)
        r = base.ask('./vendored/run.sh', root, names=names)
        self.assertIn(runsigns.NESTED_SAY, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
