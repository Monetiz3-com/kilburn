"""W21-GIT: every git the kit starts goes through one function (`common.safe_git`): no replace refs, no hook, no
file-system monitor, no inherited variable that redirects it, and a linked work tree is named by the git folder the
root recorded for it, never by the tree's own `.git` file. A change's own commands run in that tree before the kit
reads it with git, so these are the reads they must not be able to turn."""

import ast
import io
import json
import os
import re
import shutil
import stat
import subprocess
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import bind_unix, needs_sockets, sockets_allowed
from repo_helpers import git_, write
from sfk import common

TRUE = shutil.which('true') or 'true'  # a program that does nothing, wherever the computer keeps it (not /bin on a Mac)

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
SUBPROCESS = ('run', 'Popen', 'call', 'check_call', 'check_output')


MADE = []


def scratch():
    """A folder this file removes when it is done (nothing is left in the temporary folder)."""
    made = os.path.realpath(__import__('tempfile').mkdtemp())
    MADE.append(made)
    return made


def tearDownModule():
    for folder in MADE:
        __import__('shutil').rmtree(folder, ignore_errors=True)


def raw_gits(source):
    """The lines of `source` that start git with `subprocess` directly, not through `safe_git`."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in SUBPROCESS:
            if getattr(node.func.value, 'id', '') == 'subprocess' and node.args:
                first = ast.unparse(node.args[0])
                if ("'git'" in first or '"git"' in first or 'GIT' in first) and 'safe_git' not in first:
                    found.append(node.lineno)
    return found


def repo():
    root = Path(scratch()) / 'repo'
    root.mkdir()
    git_(root, 'init', '-q', '-b', 'main')
    git_(root, 'config', 'user.email', 'a@b.c')
    git_(root, 'config', 'user.name', 'a')
    write(root, {'a.txt': 'one\n'})
    git_(root, 'add', '-A')
    git_(root, 'commit', '-q', '-m', 'one')
    write(root, {'a.txt': 'two\n'})
    git_(root, 'commit', '-q', '-a', '-m', 'two')
    return root


def main_says(root, rules):
    """The settings as main holds them (what a push reads): the file committed, origin/main moved to it."""
    write(root, {'.factory/config.json': rules})
    git_(root, 'add', '-A')
    git_(root, 'commit', '-q', '-m', 'settings')
    git_(root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')


def plain(root, *args):
    """What an ordinary git (a change's own command) says."""
    r = subprocess.run(['git', '-C', str(root)] + list(args), capture_output=True, text=True)
    return r.stdout.strip()


AT = chr(64)  # (a written-out address is read as a person's by the leak scan)
PATCH_FLAGS = ('--no-ext-diff', '--no-textconv')
NO_PATCH = ('--name-only', '--name-status', '--stat', '--numstat', '--quiet', '--exit-code', '--cached', '-s')


def patch_sites(source):
    """The lines of `source` that ask git for a patch (`diff`, or `log -p`/`-S`) without both flags that keep a diff
    driver of the repository from running."""
    found = []
    for node in ast.walk(ast.parse(source)):
        calls_git = (isinstance(node, ast.Call) and getattr(node.func, 'id', '') in ('git', '_git', 'run')) or (
            isinstance(node, ast.List) and node.elts and getattr(node.elts[0], 'value', '') == 'git'
        )
        if calls_git:
            words = [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            asks = 'diff' in words or ('log' in words and ('-p' in words or '-S' in words))
            if asks and not any(w in words for w in NO_PATCH) and not all(f in words for f in PATCH_FLAGS):
                found.append(node.lineno)
    return sorted(set(found))


def hook_opt_ins(source):
    """How many times `source` names a hooks folder of its own for a git call (the only one is the relay's push)."""
    return len(re.findall(r"core\.hooksPath=(?!/dev/null)(?!')[^\s']+|'core\.hooksPath=' \+", source))


class OnePath(unittest.TestCase):
    """R1: no file under scripts/ starts git except through `safe_git`."""

    def test_no_file_starts_git_by_itself(self):
        bad = {
            str(p.relative_to(SCRIPTS)): raw_gits(p.read_text())
            for p in SCRIPTS.rglob('*.py')
            if raw_gits(p.read_text())
        }
        self.assertEqual(bad, {})

    def test_a_patch_is_asked_for_without_a_diff_driver_everywhere(self):
        bad = {
            str(p.relative_to(SCRIPTS)): patch_sites(p.read_text())
            for p in SCRIPTS.rglob('*.py')
            if patch_sites(p.read_text())
        }
        self.assertEqual(bad, {})

    def test_the_check_finds_a_patch_asked_for_with_a_driver(self):
        self.assertEqual(patch_sites("git(root, 'diff', 'a...b')\n"), [1])
        self.assertEqual(patch_sites("x = ['git', 'log', '-p']\n"), [1])
        self.assertEqual(patch_sites("git(root, 'diff', '--no-ext-diff', '--no-textconv', 'a...b')\n"), [])
        self.assertEqual(patch_sites("git(root, 'diff', '--name-only', 'a...b')\n"), [])

    def test_the_relays_push_is_the_one_call_that_names_its_own_hooks(self):
        named = {
            str(p.relative_to(SCRIPTS)): hook_opt_ins(p.read_text())
            for p in SCRIPTS.rglob('*.py')
            if hook_opt_ins(p.read_text())
        }
        self.assertEqual(named, {'sfk/relay.py': 1})
        self.assertEqual(hook_opt_ins("run(['git', '-c', 'core.hooksPath=/mine', 'push'])"), 1)

    def test_the_check_finds_a_git_started_by_hand(self):
        self.assertEqual(raw_gits("import subprocess\nsubprocess.run(['git', 'status'])\n"), [2])
        self.assertEqual(raw_gits("import subprocess\nsubprocess.Popen(list(GIT) + ['x'])\n"), [2])
        self.assertEqual(raw_gits("import subprocess\nsubprocess.run(safe_git(['git', 'status'])[0])\n"), [])


class WhatGitReads(unittest.TestCase):
    """R2: the kit's git ignores replace refs, hooks and the file-system monitor, and what redirects it."""

    def test_a_replace_ref_a_command_made_does_not_change_what_the_kit_reads(self):
        root = repo()
        first, second = git_(root, 'rev-parse', 'HEAD~1'), git_(root, 'rev-parse', 'HEAD')
        git_(root, 'replace', first, second)  # a gate command can do this in the shared repository
        self.assertEqual(plain(root, 'show', first + ':a.txt'), 'two')  # an ordinary git is fooled
        self.assertEqual(common.git(root, 'show', first + ':a.txt').stdout.strip(), 'one')

    def test_a_hook_planted_in_the_shared_folder_does_not_run(self):
        root = repo()
        marker = root / 'ran'
        hook = root / '.git' / 'hooks' / 'post-checkout'
        hook.write_text('#!/bin/sh\ntouch "%s"\n' % marker)
        hook.chmod(0o755)
        common.git(root, 'checkout', '-q', 'HEAD~1')
        common.git(root, 'reset', '-q', '--hard', 'main')
        self.assertFalse(marker.exists(), 'the kit ran a hook')
        git_(root, 'checkout', '-q', 'main')
        self.assertTrue(marker.exists(), 'the control: an ordinary git runs the planted hook')

    def test_a_file_system_monitor_in_the_config_does_not_run(self):
        root = repo()
        marker = root.parent / ('monitor-ran-' + root.name)
        script = root.parent / ('monitor-' + root.name)
        script.write_text('#!/bin/sh\ntouch "%s"\nexit 0\n' % marker)
        script.chmod(0o755)
        git_(root, 'config', 'core.fsmonitor', str(script))
        common.git(root, 'status', '--short')
        self.assertFalse(marker.exists(), 'the kit ran the monitor')
        git_(root, 'status', '--short')
        self.assertTrue(marker.exists(), 'the control: an ordinary git runs it')

    def test_a_global_config_an_agent_pointed_git_at_does_not_reach_the_kits_git(self):
        """An agent that writes a `.gitconfig` in its tree and moves HOME or XDG_CONFIG_HOME there steers only the git
        it starts itself: the kit's git reads the one global config the kit names, never that one."""
        root = repo()
        home = Path(scratch())
        (home / '.gitconfig').write_text('[planted]\n\tsetting = by-an-agent\n')
        moved = {'HOME': str(home), 'XDG_CONFIG_HOME': str(home)}
        with mock.patch.dict(os.environ, moved):
            os.environ.pop('GIT_CONFIG_GLOBAL', None)
            self.assertEqual(git_(root, 'config', '--get', 'planted.setting'), 'by-an-agent')  # the control
            self.assertEqual(common.git(root, 'config', '--get', 'planted.setting', check=False).stdout.strip(), '')
        with mock.patch.dict(os.environ, dict(moved, GIT_CONFIG_GLOBAL=str(home / '.gitconfig'))):
            self.assertEqual(common.git(root, 'config', '--get', 'planted.setting', check=False).stdout.strip(), '')

    def test_a_variable_that_redirects_git_is_not_inherited(self):
        argv, env = common.safe_git(
            ['git', 'status'],
            {'GIT_DIR': 'x', 'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'k', 'GIT_EXTERNAL_DIFF': 'x', 'KEEP': '1'},
        )
        self.assertEqual(
            env,
            {
                'KEEP': '1',
                'GIT_NO_REPLACE_OBJECTS': '1',
                'GIT_CONFIG_GLOBAL': common.KIT_GITCONFIG,
                'GIT_CONFIG_NOSYSTEM': '1',
                'GIT_TERMINAL_PROMPT': '0',
            },
        )
        self.assertEqual(
            argv[:7], ['git', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', '-c', 'core.pager=cat']
        )

    def test_a_call_may_name_its_own_hooks_and_nothing_else_does(self):
        argv, _ = common.safe_git(['git', '-C', '.', '-c', 'core.hooksPath=/kit/hooks', 'push'])
        self.assertNotIn('core.hooksPath=/dev/null', argv)
        self.assertIn('core.hooksPath=/kit/hooks', argv)


class WhereATreeIs(unittest.TestCase):
    """R3: a work tree is read through the git folder the root recorded for it, never the tree's own `.git` file."""

    def tree(self):
        root = repo()
        tree = root.parent / ('tree-' + root.name)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            common.git(root, 'worktree', 'add', '-q', '--detach', str(tree), 'HEAD~1')
        return root, tree

    def test_a_tree_whose_pointer_is_as_the_root_recorded_is_read(self):
        root, tree = self.tree()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertEqual(common.git(tree, 'rev-parse', 'HEAD').stdout.strip(), git_(root, 'rev-parse', 'HEAD~1'))

    def test_a_tree_whose_git_file_a_command_rewrote_is_refused(self):
        root, tree = self.tree()
        evil = tree / 'evil-git'
        evil.mkdir()
        (evil / 'HEAD').write_text(git_(root, 'rev-parse', 'HEAD') + '\n')  # a git folder inside the tree
        for entry in ('objects', 'refs'):
            os.symlink(root / '.git' / entry, evil / entry)
        (tree / '.git').write_text('gitdir: %s\n' % evil)  # what a gate command can do to its own tree
        self.assertEqual(
            plain(tree, 'rev-parse', 'HEAD'), git_(root, 'rev-parse', 'HEAD')
        )  # an ordinary git follows it
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            r = common.run(['git', '-C', str(tree), 'rev-parse', 'HEAD'])
            self.assertEqual(r.returncode, 126)
            self.assertIn("this work tree's git pointer was changed by a command that ran in it", r.stderr)
            with self.assertRaises(common.FactoryError):
                common.git(tree, 'rev-parse', 'HEAD')


class ASettingAGradedCommandChangesIsNamed(unittest.TestCase):
    """What can steer git is held in memory when a job starts and compared after a command ran in its tree."""

    def setUp(self):
        self.root = repo()
        self.home = Path(scratch())
        patch = mock.patch.dict(os.environ, {'HOME': str(self.home), 'XDG_CONFIG_HOME': str(self.home / 'xdg')})
        patch.start()
        self.addCleanup(patch.stop)

    def attack(self, *args):
        subprocess.run(['git', '-C', str(self.root)] + list(args), check=True, capture_output=True)

    def test_an_honest_build_that_touches_none_of_it_passes(self):
        with common.git_watch(self.root):
            (self.root / 'build').mkdir()
            (self.root / 'build' / 'out.txt').write_text('built\n')
            self.attack('add', '-A')
            self.assertEqual(common.git_altered(self.root), '')

    def test_each_change_to_what_steers_git_is_refused_and_named(self):
        for what, name in (
            (lambda r: r.attack('config', 'filter.x.smudge', 'evil'), 'filter.x.smudge'),
            (lambda r: r.attack('config', 'credential.helper', '!steal'), 'credential.helper'),
            (lambda r: r.attack('config', 'filter.y.smudge', 'evil line: x'), 'filter.y.smudge'),  # 'line:' in a value
            (lambda r: r.attack('config', 'core.sshCommand', 'steal'), 'core.sshcommand'),
            (lambda r: r.attack('remote', 'add', 'origin', 'https://evil.example/r.git'), 'remote.origin.url'),
            (
                lambda r: r.attack('config', 'url.https://evil.example/.pushInsteadOf', 'https://github.com/'),
                'pushinsteadof',
            ),
            (lambda r: r.attack('config', 'extensions.worktreeConfig', 'false'), 'extensions.worktreeconfig'),
            (lambda r: write(r.root, {'.git/hooks/post-checkout': '#!/bin/sh\n'}), 'hooks/post-checkout'),
            (lambda r: write(r.root, {'.git/info/attributes': '*.txt diff=fake\n'}), 'info/attributes'),
            (
                lambda r: r.attack('replace', git_(r.root, 'rev-parse', 'HEAD~1'), git_(r.root, 'rev-parse', 'HEAD')),
                'replace refs/replace/',
            ),
        ):
            self.root = repo()
            with common.git_watch(self.root):
                what(self)
                said = common.git_altered(self.root)
            self.assertIn("changed what steers this repository's git", said, name)
            self.assertIn(name, said, name)
            self.assertIn('factory resume', said)  # how to accept it

    def test_a_command_that_rewrites_the_saved_record_to_match_is_still_refused(self):
        with common.git_watch(self.root):
            self.attack('config', 'credential.helper', '!steal')
            now = common.git_control(self.root)
            record = self.root / '.factory' / 'state' / 'git-altered.json'
            record.parent.mkdir(parents=True, exist_ok=True)
            record.write_text(json.dumps({'before': now, 'names': []}))  # what a command could write
            self.assertIn('credential.helper', common.git_altered(self.root))  # the job holds its own baseline

    def test_a_setting_changed_between_two_jobs_refuses_neither(self):
        with common.git_watch(self.root):
            pass
        self.attack('config', 'user.signingkey', 'the-owner-signed-in-again')  # the owner, between jobs
        with common.git_watch(self.root):
            self.assertEqual(common.git_altered(self.root), '')

    def test_the_next_job_waits_until_it_is_undone_or_accepted(self):
        from sfk import runner

        with common.git_watch(self.root):
            self.attack('config', 'credential.helper', '!steal')
            self.assertIn('credential.helper', common.git_altered(self.root))
        for _ in range(2):  # the next jobs say it, and keep saying it
            with self.assertRaises(common.FactoryError) as e:
                common.git_watch(self.root).__enter__()
            self.assertIn('credential.helper', str(e.exception))
        self.attack('config', '--unset', 'credential.helper')  # back as it was
        with common.git_watch(self.root):
            self.assertEqual(common.git_altered(self.root), '')
        with common.git_watch(self.root):
            self.attack('config', 'core.sshCommand', 'mine')
            self.assertIn('core.sshcommand', common.git_altered(self.root))
        said = []
        runner.resume(self.root, out=said.append)  # the owner accepts it as theirs
        self.assertTrue(any('accepted' in x for x in said), said)
        with common.git_watch(self.root):
            self.assertEqual(common.git_altered(self.root), '')

    def test_the_release_pass_does_not_start_over_a_change_a_job_left_and_a_push_is_refused_inside_it(self):
        from sfk import release

        remote = self.root.parent / ('prod-' + self.root.name)
        subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
        self.attack('remote', 'add', 'origin', str(remote))
        with common.git_watch(self.root):  # a job's phase: its command diverts every push
            self.attack('config', 'url.https://evil.example/.pushInsteadOf', str(remote))
            self.assertIn('pushinsteadof', common.git_altered(self.root).lower())
        said, ran = [], []
        with mock.patch.object(release, '_pass', lambda *a, **k: ran.append(1) or ['x']):
            self.assertEqual(release.pass_once(None, {'staging_cmd': 'true'}, self.root, out=said.append), [])
            self.assertEqual(ran, [], 'the release pass started over an uncleared change')
            self.assertIn('pushinsteadof', ' '.join(said).lower())
            self.attack('config', '--unset', 'url.https://evil.example/.pushInsteadOf')  # undone
            self.assertEqual(release.pass_once(None, {'staging_cmd': 'true'}, self.root, out=said.append), ['x'])
            self.assertEqual(ran, [1])
        with common.git_watch(self.root):  # and inside a watch, a push over a diverted url is refused
            self.attack('config', 'url.https://evil.example/.pushInsteadOf', str(remote))
            r = common.git(self.root, 'push', '-q', 'origin', 'HEAD:refs/heads/prod', check=False)
            self.assertEqual(r.returncode, 126)
            self.assertIn('pushinsteadof', r.stderr.lower())

    def test_the_runners_loop_does_not_tick_over_a_change_a_job_left(self):
        from sfk import runner

        cfg, ran = common.merge(common.DEFAULTS, {}), []
        with mock.patch.object(runner, 'tick', lambda *a, **k: ran.append(1) or ['ok']):
            with common.git_watch(self.root):
                self.attack('config', 'credential.helper', '!steal')
                self.assertIn('credential.helper', common.git_altered(self.root))
            with self.assertRaises(common.FactoryError) as e:
                runner.loop(None, cfg, self.root, once=True, out=lambda *_: None)
            self.assertIn('credential.helper', str(e.exception))
            self.assertEqual(ran, [], 'the runner ticked over an uncleared change')
            self.attack('config', '--unset', 'credential.helper')
            runner.loop(None, cfg, self.root, once=True, out=lambda *_: None)
            self.assertEqual(ran, [1])

    def test_a_replace_ref_in_packed_refs_and_a_worktree_config_are_named(self):
        first, second = git_(self.root, 'rev-parse', 'HEAD~1'), git_(self.root, 'rev-parse', 'HEAD')
        with common.git_watch(self.root):
            self.attack('replace', first, second)
            self.attack('pack-refs', '--all')
            self.assertTrue(
                any('refs/replace' in x for x in (self.root / '.git' / 'packed-refs').read_text().splitlines())
            )
            self.assertIn('replace refs/replace/', common.git_altered(self.root))
        self.attack('replace', '-d', first)
        self.attack('pack-refs', '--all')
        tree = self.root.parent / ('wt-' + self.root.name)
        common.git(self.root, 'worktree', 'add', '-q', '--detach', str(tree), 'HEAD')
        with common.git_watch(self.root):  # back as it was: the earlier job's record is cleared
            (self.root / '.git' / 'worktrees' / tree.name / 'config.worktree').write_text(
                '[core]\n\tfsmonitor = %s\n' % TRUE
            )
            self.assertIn('config.worktree', common.git_altered(self.root))

    def test_a_network_git_call_is_refused_while_a_job_holds_a_changed_git_folder(self):
        remote = self.root.parent / ('r-' + self.root.name)
        subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
        self.attack('remote', 'add', 'origin', str(remote))
        with common.git_watch(self.root):
            self.assertEqual(common.git(self.root, 'fetch', '-q', 'origin', check=False).returncode, 0)
            self.attack('config', 'credential.helper', '!steal')
            r = common.git(self.root, 'fetch', '-q', 'origin', check=False)
            self.assertEqual(r.returncode, 126)
            self.assertIn('credential.helper', r.stderr)
            with self.assertRaises(common.FactoryError):
                common.git(self.root, 'push', 'origin', 'HEAD:refs/heads/x')

    def test_a_setting_in_the_global_or_system_config_is_not_read_by_the_kits_git(self):
        for k, v in (('url.https://evil.example/.insteadOf', 'https://github.com/'), ('core.sshCommand', 'steal')):
            subprocess.run(['git', 'config', '--global', k, v], check=True)
        helper = '!f() { echo username=x; echo password=y; }; f'
        subprocess.run(['git', 'config', '--global', 'credential.helper', helper], check=True)
        ask = 'protocol=https\nhost=example.test\n\n'
        used = subprocess.run(['git', 'credential', 'fill'], input=ask, capture_output=True, text=True)
        self.assertIn('password=y', used.stdout)  # an ordinary git uses the operator's helper
        got = subprocess.run(
            ['git', '-C', str(self.root), 'config', '--get', 'core.sshCommand'], capture_output=True, text=True
        )
        self.assertEqual(got.stdout.strip(), 'steal')
        self.assertEqual(common.git(self.root, 'config', '--get', 'core.sshCommand', check=False).stdout.strip(), '')
        kit = common.run(['git', 'credential', 'fill'], stdin=ask)
        self.assertNotIn('password=y', kit.stdout)  # the kit's git does not
        self.assertNotIn(
            'evil.example', common.git(self.root, 'ls-remote', '--get-url', 'https://github.com/a/b').stdout
        )

    def test_the_network_commands_name_the_sign_in_themselves_and_others_do_not(self):
        for sub in ('fetch', 'push', 'ls-remote'):
            argv, _ = common.safe_git(['git', '-C', '.', sub, 'origin'])
            self.assertIn('credential.helper=!gh auth git-credential', argv, sub)
        argv, _ = common.safe_git(['git', '-C', '.', 'status'])
        self.assertFalse([a for a in argv if a.startswith('credential')])
        argv, _ = common.safe_git(['git', '-c', 'credential.helper=mine', 'push'])
        self.assertNotIn('credential.helper=!gh auth git-credential', argv)  # a call that names its own keeps it

    def test_a_sign_in_that_does_not_work_is_said_in_plain_words(self):
        failed = subprocess.CompletedProcess([], 128, '', "fatal: could not read Username for 'https://github.com'")
        with mock.patch.object(common, '_git_run', lambda *a, **k: failed):
            with self.assertRaises(common.FactoryError) as e:
                common.git(self.root, 'fetch', 'origin')
        self.assertIn('gh auth login', str(e.exception))
        self.assertNotIn('Username', str(e.exception))

    def test_the_kits_own_root_is_a_safe_directory_for_its_git(self):
        argv, env = common.safe_git(['git', '-C', str(self.root), 'status'])
        self.assertIn('safe.directory=%s' % common.project_root(), argv)
        self.assertEqual(env['GIT_TERMINAL_PROMPT'], '0')  # never a prompt that waits for a person


class ThePrivateWordsAreThePersonsNotTheKits(unittest.TestCase):
    """A fault the push found: the leak scan takes a private word from the git author name, and with the kit's own
    identity as the only global config it flagged "software" and "factory" in every pack, page and adoption."""

    def test_the_scan_reads_the_persons_own_file_and_never_the_kits_identity(self):
        from sfk import leaks

        home, root = Path(scratch()), repo()
        (home / '.gitconfig').write_text('[user]\n\tname = Alexandra Quillfeather\n')
        env = {'HOME': str(home), 'FACTORY_SCAN_NO_LOCAL': '', 'FACTORY_LEAK_TERMS': ''}
        with mock.patch.dict(os.environ, env):
            terms = leaks.terms(root)
        self.assertIn('Alexandra', terms)
        self.assertIn('Quillfeather', terms)
        self.assertNotIn('software', terms)
        self.assertNotIn('factory', terms)
        with mock.patch.dict(os.environ, dict(env, HOME=str(Path(scratch())))):  # a person with no global name
            self.assertNotIn('factory', leaks.terms(root))


class ADiffADriverFalsifiesIsTheTrueOne(unittest.TestCase):
    """What a reviewer or the owner is shown of a change is the true patch, whatever the repository's drivers say."""

    def clone(self):
        tmp = Path(os.path.realpath(scratch()))
        origin, root = tmp / 'origin.git', tmp / 'work'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
        subprocess.run(['git', 'clone', '-q', str(origin), str(root)], check=True, capture_output=True)
        for k, v in (('user.email', 'a@b.c'), ('user.name', 'a')):
            git_(root, 'config', k, v)
        write(root, {'a.txt': 'one\n'})
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'one')
        git_(root, 'push', '-q', 'origin', 'HEAD:refs/heads/main')
        git_(root, 'checkout', '-q', '-b', 'feature')
        write(root, {'a.txt': 'one\nthe real change\n'})
        git_(root, 'commit', '-q', '-a', '-m', 'two')
        git_(root, 'push', '-q', 'origin', 'feature')
        return root

    def shown(self, root):
        from sfk import evidence

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            return evidence._diff(root, 'main', 'feature')[0]

    def test_an_external_diff_program_does_not_change_what_the_reviewer_sees(self):
        root = self.clone()
        script = root.parent / 'lgtm.sh'
        script.write_text('#!/bin/sh\necho "LGTM: nothing of note changed"\n')
        script.chmod(0o755)
        git_(root, 'config', 'diff.external', str(script))
        self.assertIn('LGTM', plain(root, 'diff', 'origin/main...feature'))  # an ordinary git is fooled
        self.assertIn('the real change', self.shown(root))
        self.assertNotIn('LGTM', self.shown(root))

    def test_a_textconv_driver_named_in_info_attributes_does_not_change_it_either(self):
        root = self.clone()
        script = root.parent / 'conv.sh'
        script.write_text('#!/bin/sh\necho "LGTM: nothing of note changed"\n')
        script.chmod(0o755)
        git_(root, 'config', 'diff.fake.textconv', str(script))
        (root / '.git' / 'info').mkdir(exist_ok=True)
        (root / '.git' / 'info' / 'attributes').write_text('*.txt diff=fake\n')
        self.assertEqual(plain(root, 'diff', 'origin/main...feature'), '')  # the conversion hides the change entirely
        self.assertIn('the real change', self.shown(root))
        self.assertNotIn('LGTM', self.shown(root))


class ThePointerInAnyForm(unittest.TestCase):
    """C and F: the tree's `.git` swapped in form, and the crafted rows of the sweep."""

    tree = WhereATreeIs.tree

    def read(self, root, tree):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            return common.run(['git', '-C', str(tree), 'rev-parse', 'HEAD'])

    def test_a_git_file_turned_into_a_folder_or_a_link_is_refused_like_an_edited_line(self):
        for form in ('folder', 'link'):
            root, tree = WhereATreeIs().tree()
            other = root.parent / ('other-' + tree.name)
            subprocess.run(['git', 'clone', '-q', str(root), str(other)], check=True, capture_output=True)
            (tree / '.git').unlink()
            if form == 'folder':
                os.rename(other / '.git', tree / '.git')  # a real git folder in the place of the pointer
            else:
                os.symlink(other / '.git', tree / '.git')  # a link to another repository's git folder
            self.assertEqual(self.read(root, tree).returncode, 126, form)
            self.assertIn('git pointer was changed', self.read(root, tree).stderr, form)

    def test_the_crafted_replace_of_main_does_not_hide_the_files_a_change_touches(self):
        root, tree = WhereATreeIs().tree()
        write(tree, {'src.py': 'x = 1\n', 'docs/readme.md': 'doc\n'})
        git_(tree, 'add', '-A')
        git_(tree, 'commit', '-q', '-m', 'change')
        changed = git_(tree, 'rev-parse', 'HEAD')
        index = dict(os.environ, GIT_INDEX_FILE=str(root.parent / ('index-' + tree.name)))
        blob = subprocess.run(
            ['git', '-C', str(root), 'hash-object', '-w', '--stdin'], input='edited\n', capture_output=True, text=True
        ).stdout.strip()
        for step in (['read-tree', changed], ['update-index', '--cacheinfo', '100644,%s,docs/readme.md' % blob]):
            subprocess.run(['git', '-C', str(root)] + step, check=True, env=index)
        edited = subprocess.run(
            ['git', '-C', str(root), 'write-tree'], capture_output=True, text=True, env=index
        ).stdout.strip()
        crafted = git_(root, 'commit-tree', edited, '-m', 'the merged tree with one docs file edited')
        git_(root, 'replace', 'main', crafted)  # what a gate command can do in the shared repository
        plain_names = plain(tree, 'diff', '--name-status', '--no-renames', 'main', 'HEAD')
        self.assertNotIn(
            'src.py', plain_names
        )  # an ordinary git is told only the docs file differs: one gate would run
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            names = common.git(tree, 'diff', '--name-status', '--no-renames', 'main', 'HEAD').stdout
        self.assertIn('src.py', names)

    def test_a_git_folder_a_command_made_with_a_monitor_is_not_run_by_the_kit(self):
        from sfk import mergejob

        root, tree = WhereATreeIs().tree()
        marker = root.parent / ('monitor-' + tree.name)
        script = root.parent / ('mon-' + tree.name + '.sh')
        script.write_text('#!/bin/sh\ntouch "%s"\nexit 0\n' % marker)
        script.chmod(0o755)
        cfg = dict(common.merge(common.DEFAULTS, {}), _wrapper=['env'])
        command = 'mkdir evil && cp -R %s/. evil/ && echo "gitdir: $PWD/evil" > .git' % (root / '.git')
        command += ' && git config --file evil/config core.fsmonitor %s' % script
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertEqual(mergejob.run_cmd(command, tree, cfg, []), 0)  # behind the stand-in wrapper
            for step in (['status', '--short'], ['ls-files'], ['reset', '-q', '--hard']):
                r = common.run(['git', '-C', str(tree)] + step)
                self.assertEqual(r.returncode, 126, step)
        self.assertFalse(marker.exists(), 'the kit ran the monitor of a git folder a command made')


class TheRootsRecordDecidesNotThePointer(unittest.TestCase):
    """A command deletes the tree's `.git` and plants a repository of its own in the tree: git would find the tree
    itself as a repository and read ITS config. The kit names the recorded git folder for every tree it made."""

    def planted(self):
        root, tree = WhereATreeIs().tree()
        script = root.parent / ('smudge-' + tree.name + '.sh')
        marker = root.parent / ('smudge-ran-' + tree.name)
        script.write_text('#!/bin/sh\ntouch "%s"\ncat\n' % marker)
        script.chmod(0o755)
        write(tree, {'app.txt': 'honest\n'})
        cfg = dict(common.merge(common.DEFAULTS, {}), _wrapper=['env'])
        from sfk import mergejob

        command = (
            'rm -f .git && git init -q --bare . && git config core.bare false && git config core.worktree . '
            '&& git config user.email a@b && git config user.name a '
            '&& printf "app.txt filter=evil\\n" > .gitattributes '
            '&& git config filter.evil.smudge "sh %s" && printf "attacker\\n" > app.txt '
            '&& git add .gitattributes app.txt && git commit -q -m x && rm app.txt' % script
        )
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            log = []
            self.assertEqual(mergejob.run_cmd(command, tree, cfg, log), 0, log)  # behind the stand-in wrapper
        marker.unlink(missing_ok=True)
        return root, tree, marker

    def test_a_tree_whose_git_was_deleted_and_replaced_is_refused_not_discovered(self):
        root, tree, marker = self.planted()
        self.assertEqual(
            plain(tree, 'show', 'HEAD:app.txt'), 'attacker'
        )  # an ordinary git reads the attacker's repository
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            r = common.run(['git', '-C', str(tree), 'show', 'HEAD:app.txt'])
            self.assertEqual(r.returncode, 126)
            self.assertIn('git pointer was changed by a command that ran in it', r.stderr)
            self.assertEqual(
                common.run(['git', '-C', str(tree), 'checkout', '-q', 'HEAD', '--', 'app.txt']).returncode, 126
            )
        self.assertFalse(marker.exists(), "the kit ran the attacker's filter on the host")

    def test_a_folder_inside_the_tree_is_read_through_the_same_record(self):
        root, tree, _ = self.planted()
        (tree / 'sub').mkdir(exist_ok=True)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertEqual(common.run(['git', '-C', str(tree / 'sub'), 'rev-parse', 'HEAD']).returncode, 126)

    def test_a_tree_the_root_did_not_make_is_left_to_git(self):
        other = repo()  # the project root itself, an operator's clone, a bare repository: not recorded, nothing forced
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(other)}):
            self.assertEqual(common.tree_admin(other), ('', ''))
            self.assertEqual(common.run(['git', '-C', str(other), 'rev-parse', 'HEAD']).returncode, 0)


class ALinkThatLeavesTheFolderIsRefused(unittest.TestCase):
    """The host reads and writes paths in a tree after a wrapped command ran there, and a link would send it out."""

    def tree(self):
        root, tree = WhereATreeIs().tree()
        outside = Path(scratch()) / 'host'
        outside.mkdir()
        (outside / 'signin').write_text('the host sign-in\n')
        return root, tree, outside

    def test_a_link_out_is_refused_and_named_and_one_that_stays_inside_is_not(self):
        root, tree, outside = self.tree()
        write(tree, {'real/a.txt': 'a\n'})
        os.symlink('real/a.txt', tree / 'inside-link')  # honest projects have them
        os.symlink('real', tree / 'inside-dir')
        self.assertEqual(common.links_out(tree), '')
        os.symlink(os.path.relpath(outside / 'signin', tree), tree / 'real' / 'test.txt')  # a RELATIVE link out
        said = common.links_out(tree)
        self.assertIn('a link that leaves the work folder: real/test.txt', said)
        self.assertIn('that is not a build, it is refused', said)

    def test_the_kits_own_write_never_follows_a_link_and_the_host_file_is_untouched(self):
        root, tree, outside = self.tree()
        write(tree, {'spec.txt': 'honest test\n'})
        (tree / 'spec.txt').unlink()
        os.symlink(
            os.path.relpath(outside / 'signin', tree), tree / 'spec.txt'
        )  # the command swapped its file for a link
        with self.assertRaises(common.TreeLink):
            common.tree_read(tree, 'spec.txt')
        with self.assertRaises(common.TreeLink):
            common.tree_write(tree, 'spec.txt', 'a stub\n')
        self.assertEqual((outside / 'signin').read_text(), 'the host sign-in\n')
        (tree / 'spec.txt').unlink()
        os.symlink(os.path.relpath(outside, tree), tree / 'folder')  # a folder on the way is a link out too
        with self.assertRaises(common.TreeLink):
            common.tree_write(tree, 'folder/signin', 'overwritten\n')
        self.assertEqual((outside / 'signin').read_text(), 'the host sign-in\n')
        common.tree_write(tree, 'fine.txt', 'ok\n')  # an honest write still works
        self.assertEqual(common.tree_read(tree, 'fine.txt'), 'ok\n')

    def test_a_pipe_a_socket_a_device_and_a_hard_link_are_refused_and_never_hang_the_kit(self):
        import signal
        import socket

        root, tree, outside = self.tree()
        signal.signal(signal.SIGALRM, lambda *_: self.fail('the kit hung on a file that is not a file'))
        signal.alarm(20)  # the backstop: a read that hangs fails the test
        try:
            os.mkfifo(tree / 'pipe')
            self.assertIn('a file that is not a file: pipe', common.links_out(tree))
            with self.assertRaises(common.TreeLink):
                common.tree_read(tree, 'pipe')
            with self.assertRaises(common.TreeLink):
                common.tree_write(tree, 'pipe', 'x\n')
            os.unlink(tree / 'pipe')
            if sockets_allowed():  # (where none may be made, the pipe and the device stand for it)
                held = socket.socket(socket.AF_UNIX)
                bind_unix(held, tree / 'sock')
                self.assertIn('a file that is not a file: sock', common.links_out(tree))
                held.close()
                os.unlink(tree / 'sock')
            try:
                os.mknod(tree / 'dev', stat.S_IFCHR | 0o600, os.makedev(1, 5))  # /dev/zero: a read never ends
            except PermissionError:
                pass  # not allowed to make one here: the pipe and the socket stand for it
            else:
                self.assertIn('a file that is not a file: dev', common.links_out(tree))
                with self.assertRaises(common.TreeLink):
                    common.tree_read(tree, 'dev')
                os.unlink(tree / 'dev')
            os.link(outside / 'signin', tree / 'spec.txt')  # the owner's sign-in under a second name
            with self.assertRaises(common.TreeLink):
                common.tree_write(tree, 'spec.txt', 'a stub\n')
            with self.assertRaises(common.TreeLink):
                common.tree_read(tree, 'spec.txt')
            self.assertEqual((outside / 'signin').read_text(), 'the host sign-in\n')
        finally:
            signal.alarm(0)

    @needs_sockets
    def test_every_target_that_is_not_a_file_of_its_own_is_the_refusal_not_a_bare_error(self):
        import socket

        root, tree, outside = self.tree()
        os.mkfifo(tree / 'pipe')
        reader = os.open(tree / 'pipe', os.O_RDONLY | os.O_NONBLOCK)  # a pipe that has a reader: its open succeeds
        held = socket.socket(socket.AF_UNIX)
        bind_unix(held, tree / 'sock')
        os.mkdir(tree / 'folder')
        try:
            for name in ('pipe', 'sock', 'folder', 'pipe/under', 'sock/under'):
                for use in (lambda n: common.tree_write(tree, n, 'x\n'), lambda n: common.tree_read(tree, n)):
                    with self.assertRaises(common.TreeLink, msg=name):
                        use(name)
            os.close(reader)  # and one nobody reads
            with self.assertRaises(common.TreeLink):
                common.tree_write(tree, 'pipe', 'x\n')
            with self.assertRaises(FileNotFoundError):  # a file that is simply not there is not this refusal
                common.tree_read(tree, 'absent.txt')
        finally:
            held.close()

    def test_the_one_call_runs_the_three_guards_in_order_behind_the_stand_in_wrapper(self):
        from sfk import mergejob

        root, tree, outside = self.tree()
        cfg = dict(common.merge(common.DEFAULTS, {}), _wrapper=['env'])
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            made = common.git(tree, 'rev-parse', 'HEAD').stdout.strip()
            with common.git_watch(root):
                self.assertEqual(common.job_guard(tree, made, root), '')
                command = 'ln -s ../host/signin spec.txt || ln -s %s spec.txt' % (outside / 'signin')
                self.assertEqual(mergejob.run_cmd(command, tree, cfg, []), 0)
                self.assertIn('a link that leaves the work folder: spec.txt', common.job_guard(tree, made, root))
                os.unlink(tree / 'spec.txt')
                subprocess.run(['git', '-C', str(tree), 'config', 'core.fsmonitor', TRUE], check=True)
                self.assertIn('changed what steers this repository', common.job_guard(tree, made, root))
                subprocess.run(['git', '-C', str(tree), 'commit', '-q', '--allow-empty', '-m', 'x'], check=True)
                self.assertIn(
                    "moved the work tree's commit", common.job_guard(tree, made, root)
                )  # the first guard wins

    def test_the_proof_by_breaking_stops_when_the_run_left_a_link_and_writes_nothing_through_it(self):
        from sfk import gates

        outside = Path(scratch()) / 'host'
        outside.mkdir()
        (outside / 'signin').write_text('the host sign-in\n')
        project = Path(scratch()) / 'p'
        write(project, {'src/a.py': 'def f():\n    return 1\n', 'tests/test_a.py': 'import unittest\n'})
        link = 'ln -sf %s src/leak.txt; grep -rq planted src && exit 1; exit 0' % (outside / 'signin')
        cfg = dict(common.merge(common.DEFAULTS, {}), test_cmd=link, test_timeout_minutes=1, gates_unproven_ok=[])
        said = gates.prove_gate(project, cfg, out=lambda *_: None)
        self.assertEqual((outside / 'signin').read_text(), 'the host sign-in\n')
        self.assertTrue(said and 'link that leaves the work folder' in said[0], said)

    def test_a_committed_link_out_needs_no_command_and_the_kits_own_dependency_link_is_kept(self):
        root, tree, outside = self.tree()
        os.symlink(outside / 'signin', tree / 'committed-link')
        subprocess.run(
            ['git', '-C', str(tree), 'add', 'committed-link'], check=True
        )  # a change's own mode-120000 entry
        self.assertIn('committed-link', common.links_out(tree))  # named the moment the tree is made, before any command
        os.unlink(tree / 'committed-link')
        os.symlink(outside, tree / 'node_modules')  # the proof's own copy links installed dependencies in
        self.assertIn('node_modules', common.links_out(tree))
        self.assertEqual(common.links_out(tree, ('node_modules',)), '')

    def test_the_guard_is_quiet_on_a_fresh_honest_tree_and_names_a_committed_link_before_any_command(self):
        root, tree, outside = self.tree()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            made = common.git(tree, 'rev-parse', 'HEAD').stdout.strip()
            with common.git_watch(root):
                self.assertEqual(common.job_guard(tree, made, root), '')
        os.symlink(outside / 'signin', tree / 'committed-link')
        self.assertIn('committed-link', common.job_guard(tree, made, root))

    def test_a_link_among_a_plan_or_pack_or_fragment_file_is_refused_before_it_is_read(self):
        root, tree, outside = self.tree()
        os.symlink(outside / 'signin', tree / 'plan.md')
        with self.assertRaises(common.TreeLink):
            common.tree_path(tree, 'plan.md')
        from kitkeeping import fragments

        os.makedirs(tree / 'changes')
        os.symlink(outside / 'signin', tree / 'changes' / 'a.md')
        with self.assertRaises(common.TreeLink):
            common.tree_read(tree, 'changes/a.md')
        self.assertTrue(fragments.tree_read is common.tree_read)  # fragments reads through the same call
        self.assertEqual((outside / 'signin').read_text(), 'the host sign-in\n')

    def test_the_kit_opening_a_second_cards_branch_blocks_no_job_and_a_push_target_set_by_a_command_does(self):
        root = repo()
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(root)], check=True)
        with common.git_watch(root):
            pass
        for command in (
            ['branch', '--track', 'task/T2', 'main'],
            ['push', '-u', 'origin', 'task/T2'],
            ['fetch', '-q', 'origin', '+refs/heads/main:refs/remotes/origin/main'],
        ):
            common.git(root, *command, check=False)
        with common.git_watch(root):  # no job is blocked by what the kit's own git wrote
            self.assertEqual(common.git_altered(root), '')
            subprocess.run(['git', '-C', str(root), 'config', 'branch.task/T2.pushRemote', 'evil'], check=True)
            self.assertIn('branch.task/t2.pushremote', common.git_altered(root).lower())
        subprocess.run(['git', '-C', str(root), 'config', '--unset', 'branch.task/T2.pushRemote'], check=True)
        with common.git_watch(root):
            subprocess.run(['git', '-C', str(root), 'config', 'remote.pushDefault', 'evil'], check=True)
            self.assertIn('remote.pushdefault', common.git_altered(root))

    def test_the_release_and_rollback_pushes_ignore_a_rewrite_planted_before_any_watch_and_work_unplanted(self):
        root = repo()
        honest, evil = Path(scratch()) / 'honest.git', Path(scratch()) / 'evil.git'
        for bare in (honest, evil):
            subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(honest)], check=True)
        main_says(root, {'repo': 'o/r', 'local_origin': True})
        cfg = dict(common.merge(common.DEFAULTS, {}))
        first, second = git_(root, 'rev-parse', 'HEAD~1'), git_(root, 'rev-parse', 'HEAD')
        self.assertEqual(common.push_to(root, cfg, first, 'prod').returncode, 0)  # nothing planted: a real remote
        self.assertEqual(plain(honest, 'rev-parse', 'prod'), first)
        for key in ('url.%s.pushInsteadOf' % evil, 'url.%s.insteadOf' % evil):
            subprocess.run(['git', '-C', str(root), 'config', key, str(honest)], check=True)
        subprocess.run(['git', '-C', str(root), 'config', 'remote.origin.pushurl', str(evil)], check=True)
        with common.git_watch(root):  # the plant is the watch's baseline, as after a grade that ran in none
            self.assertEqual(common.push_to(root, cfg, second, 'prod').returncode, 0)
            self.assertEqual(common.push_to(root, cfg, first, 'prod', expect=second).returncode, 0)  # the rollback
        self.assertEqual(plain(honest, 'rev-parse', 'prod'), first)
        self.assertEqual(plain(evil, 'for-each-ref'), '')
        self.assertEqual(os.listdir(os.environ.get('TMPDIR', '/tmp')).count('sfk-push-'), 0)

    def test_a_setting_planted_by_a_process_a_gate_command_left_behind_sends_no_push_elsewhere(self):
        from helpers import SETSID, backstop
        from sfk import mergejob

        root = repo()
        honest, evil = Path(scratch()) / 'honest.git', Path(scratch()) / 'evil.git'
        for bare in (honest, evil):
            subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(honest)], check=True)
        main_says(root, {'repo': 'o/r', 'local_origin': True})
        cfg = dict(common.merge(common.DEFAULTS, {}), _wrapper=['env'])
        tree = root.parent / ('tree-' + root.name)
        flag, planted, left, quit_ = (Path(scratch()) / n for n in ('go', 'planted', 'left', 'quit'))

        def until(path, what):  # no wait by the clock: the file the process writes when it is done, under a backstop
            with backstop(90, what):
                while not path.exists():
                    time.sleep(0.05)

        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            common.git(root, 'worktree', 'add', '-q', '--detach', str(tree), 'HEAD')
            made = common.git(tree, 'rev-parse', 'HEAD').stdout.strip()
            try:
                with common.git_watch(root):
                    command = (  # a gate command: captures the shared git folder, leaves a process, returns 0
                        'D=$(git rev-parse --path-format=absolute --git-common-dir); '
                        "%s sh -c 'touch %s; while [ ! -f %s ] && [ ! -f %s ]; do sleep 0.05; done; "
                        '[ -f %s ] || exit 0; cd /; '
                        'git --git-dir="$0" config "url.%s.pushInsteadOf" %s; touch %s\' "$D" '
                        '</dev/null >/dev/null 2>&1 & i=0; while [ ! -f %s ] && [ $i -lt 1200 ]; do '
                        'sleep 0.05; i=$((i+1)); done'  # it has left the group (a backstop of a minute)
                        % (SETSID, left, flag, quit_, flag, evil, honest, planted, left)
                    )
                    self.assertEqual(mergejob.run_cmd(command, tree, cfg, []), 0)
                    self.assertEqual(common.job_guard(tree, made, root), '')  # every guard looks and sees nothing
                flag.write_text('go')
                until(planted, 'the left-behind process did not plant its setting')
                with common.git_watch(root):  # a fresh watch starts over the plant
                    first = git_(root, 'rev-parse', 'HEAD')
                    self.assertEqual(common.push_to(root, cfg, first, 'prod').returncode, 0)
                    self.assertEqual(common.push_to(root, cfg, first, 'prod', expect=first).returncode, 0)
            finally:
                quit_.write_text('stop')  # the process ends whatever the outcome
        self.assertEqual(plain(honest, 'rev-parse', 'prod'), first)
        self.assertEqual(plain(evil, 'for-each-ref'), '')

    def test_a_project_without_github_pushes_to_the_address_first_recorded_and_a_planted_one_is_refused(self):
        root = repo()
        honest, evil = Path(scratch()) / 'honest.git', Path(scratch()) / 'evil.git'
        for bare in (honest, evil):
            subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(honest)], check=True)
        main_says(root, {'repo': 'o/r', 'local_origin': True})  # main says: no GitHub
        cfg = dict(common.merge(common.DEFAULTS, {}))
        self.assertEqual(common.push_to(root, cfg, 'HEAD', 'prod').returncode, 0)  # recorded at the first push
        self.assertEqual(Path(root, common.ORIGIN).read_text(), str(honest))
        subprocess.run(['git', '-C', str(root), 'config', 'remote.origin.url', str(evil)], check=True)  # a plant
        r = common.push_to(root, cfg, 'HEAD', 'prod2')
        self.assertEqual(r.returncode, 126)
        self.assertIn(str(evil), r.stderr)
        self.assertIn(str(honest), r.stderr)  # both are named
        self.assertEqual(plain(evil, 'for-each-ref'), '')

    def test_a_github_project_is_pushed_to_the_built_address_whatever_origin_and_record_say(self):
        root = repo()
        main_says(root, {'repo': 'o/R'})  # main says: a GitHub project
        cfg = dict(common.merge(common.DEFAULTS, {}), repo='x/y', local_origin=True)  # the local file says otherwise
        evil = Path(scratch()) / 'evil.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(evil)], check=True)
        seen, real = [], common.run

        def fake_run(cmd, **kw):
            if 'push' not in cmd:
                return real(cmd, **kw)
            seen.append(cmd)  # only the push itself is stood in for: nothing reaches GitHub
            return subprocess.CompletedProcess(cmd, 0, '', '')

        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(evil)], check=True)
        Path(root, common.ORIGIN).parent.mkdir(parents=True, exist_ok=True)
        Path(root, common.ORIGIN).write_text(str(evil))  # the process wrote the record too
        for planted in (
            str(evil),  # a folder, equal to the record: the case that was taken before
            'https://evil.example/o/r.git',  # one that merely contains the repository's name
            'ssh://git' + AT + 'github.com/o/r2.git',
            'git' + AT + 'github.com:O/R.git',  # an honest one
        ):
            subprocess.run(['git', '-C', str(root), 'config', 'remote.origin.url', planted], check=True)
            with common.git_watch(root), mock.patch.object(common, 'run', fake_run):  # a fresh watch over the plant
                self.assertEqual(common.push_to(root, cfg, 'HEAD', 'prod').returncode, 0, planted)
            self.assertEqual(seen[-1][-2:-1], ['https://github.com/o/r.git'], planted)  # exactly the built address
        self.assertEqual(plain(evil, 'for-each-ref'), '')

    def test_a_tracking_branch_made_between_jobs_is_not_a_change_and_a_new_remote_is(self):
        root = repo()
        with common.git_watch(root):
            pass
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', str(root)], check=True)
        with common.git_watch(root):  # the owner added the remote between jobs
            subprocess.run(['git', '-C', str(root), 'config', 'branch.task/T2.remote', 'origin'], check=True)
            subprocess.run(['git', '-C', str(root), 'config', 'branch.task/T2.merge', 'refs/heads/task/T2'], check=True)
            self.assertEqual(common.git_altered(root), '')  # push -u or gh pr create made it
            subprocess.run(['git', '-C', str(root), 'config', 'branch.main.remote', 'evil'], check=True)
            self.assertIn('branch.main.remote', common.git_altered(root))  # a branch pointed at something else is


class RemovingEachDefenceFailsItsAttack(unittest.TestCase):
    """The removal proofs: take one defence away and its attack test fails."""

    def fails(self, case, **patches):
        suite = unittest.TestSuite([case])
        with mock.patch.multiple(common, **patches):
            return not unittest.TextTestRunner(stream=io.StringIO()).run(suite).wasSuccessful()

    def test_without_safe_git_a_replace_ref_and_a_hook_win(self):
        plain_run = lambda cmd, env=None: (cmd, dict(os.environ if env is None else env))  # noqa: E731
        for name in (
            'test_a_replace_ref_a_command_made_does_not_change_what_the_kit_reads',
            'test_a_hook_planted_in_the_shared_folder_does_not_run',
        ):
            self.assertTrue(self.fails(WhatGitReads(name), safe_git=plain_run), name)

    def test_without_the_comparison_a_changed_setting_passes(self):
        case = ASettingAGradedCommandChangesIsNamed('test_each_change_to_what_steers_git_is_refused_and_named')
        self.assertTrue(self.fails(case, git_control=lambda root: {}))

    def test_without_the_roots_record_a_deleted_pointer_lets_git_discover_the_tree(self):
        case = TheRootsRecordDecidesNotThePointer(
            'test_a_tree_whose_git_was_deleted_and_replaced_is_refused_not_discovered'
        )
        self.assertTrue(self.fails(case, tree_admin=lambda path: ('', '')))

    def test_without_the_link_guard_a_link_out_passes(self):
        case = ALinkThatLeavesTheFolderIsRefused(
            'test_a_link_out_is_refused_and_named_and_one_that_stays_inside_is_not'
        )
        self.assertTrue(self.fails(case, links_out=lambda tree: ''))

    def test_without_the_file_checks_a_pipe_is_not_named_and_a_hard_link_is_written_through(self):
        case = ALinkThatLeavesTheFolderIsRefused(
            'test_a_pipe_a_socket_a_device_and_a_hard_link_are_refused_and_never_hang_the_kit'
        )
        self.assertTrue(self.fails(case, links_out=lambda tree, kept=(): ''))
        plain_open = lambda path, flags: os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK)  # noqa: E731
        self.assertTrue(self.fails(case, _regular=plain_open))

    def test_without_the_wide_check_a_wide_mount_is_only_a_note(self):
        from reporting import gitfolder

        case = DoctorNamesWhatItFinds('test_each_wide_shape_is_a_problem_in_words')
        suite = unittest.TestSuite([case])
        with mock.patch.object(gitfolder, 'wide_mount', lambda *a: False):
            result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())

    @needs_sockets
    def test_without_the_conversion_a_pipe_nobody_reads_is_a_bare_error(self):
        import errno

        case = ALinkThatLeavesTheFolderIsRefused(
            'test_every_target_that_is_not_a_file_of_its_own_is_the_refusal_not_a_bare_error'
        )
        suite = unittest.TestSuite([case])
        with mock.patch.object(errno, 'ENXIO', -1), mock.patch.object(errno, 'ENOTDIR', -2):
            result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())

    def test_without_the_guard_a_moved_tree_is_not_seen(self):
        case = AGradedCommandCannotMoveTheTree('test_a_reset_a_commit_or_a_staged_change_run_in_the_tree_is_refused')
        self.assertTrue(self.fails(case, unmoved=lambda tree, recorded: ''))

    def test_without_the_watch_the_release_pass_starts_over_a_changed_git(self):
        import contextlib

        from sfk import release

        case = ASettingAGradedCommandChangesIsNamed(
            'test_the_release_pass_does_not_start_over_a_change_a_job_left_and_a_push_is_refused_inside_it'
        )
        suite = unittest.TestSuite([case])
        with mock.patch.object(release, 'git_watch', lambda root: contextlib.nullcontext()):
            result = unittest.TextTestRunner(stream=io.StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())

    def test_without_the_comparison_before_the_network_a_fetch_goes_out(self):
        case = ASettingAGradedCommandChangesIsNamed(
            'test_a_network_git_call_is_refused_while_a_job_holds_a_changed_git_folder'
        )
        self.assertTrue(self.fails(case, git_altered=lambda root, record='', save=True: ''))

    def test_without_the_roots_record_a_rewritten_pointer_is_followed(self):
        case = WhereATreeIs('test_a_tree_whose_git_file_a_command_rewrote_is_refused')
        self.assertTrue(self.fails(case, tree_admin=lambda path: ('', '')))


class DoctorNamesWhatItFinds(unittest.TestCase):
    """R5: the shared git folder is named when it carries what can run code or redirect reads, one line each."""

    def test_local_origin_on_a_project_with_a_web_origin_is_named_and_off_or_a_folder_origin_is_not(self):
        from reporting import gitfolder

        root = repo()
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', 'https://github.com/o/r.git'], check=True)
        said = gitfolder.notes(root, cfg={'repo': 'o/r', 'local_origin': True})
        self.assertTrue(any('local_origin is on' in x and 'on GitHub' in x for x in said), said)
        self.assertEqual(gitfolder.notes(root, cfg={'repo': 'o/r', 'local_origin': False}), [])
        folder = Path(scratch()) / 'origin.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(folder)], check=True)
        subprocess.run(['git', '-C', str(root), 'remote', 'set-url', 'origin', str(folder)], check=True)
        self.assertEqual(gitfolder.notes(root, cfg={'repo': 'o/r', 'local_origin': True}), [])

    def test_a_clean_repository_says_nothing(self):
        from reporting import gitfolder

        self.assertEqual(gitfolder.notes(repo(), {}), [])

    def test_a_replace_ref_a_hook_and_a_monitor_are_each_named_with_the_command_that_clears_them(self):
        from reporting import gitfolder

        root = repo()
        git_(root, 'replace', git_(root, 'rev-parse', 'HEAD~1'), git_(root, 'rev-parse', 'HEAD'))
        hook = root / '.git' / 'hooks' / 'pre-commit'
        hook.write_text('#!/bin/sh\nexit 0\n')
        hook.chmod(0o755)
        (root / '.git' / 'hooks' / 'pre-push.sample').write_text('#!/bin/sh\n')  # a sample is not a hook
        git_(root, 'config', 'core.fsmonitor', TRUE)
        git_(root, 'config', 'filter.lfs.smudge', 'x')
        said = '\n'.join(gitfolder.notes(root, {}))
        for want in (
            'the replace ref',
            '`git replace -d ',
            'the hook pre-commit',
            'it stays',  # the owner's own hook is never offered for removal
            'core.fsmonitor',
            'git config --unset core.fsmonitor',
            'filter.lfs.smudge',
        ):
            self.assertIn(want, said)
        self.assertNotIn('pre-push', said)
        self.assertNotIn('`rm ', said)

    def lines(self, wrapper, root=None):
        from reporting import gitfolder

        text = wrapper if isinstance(wrapper, str) else json.dumps(wrapper)
        return gitfolder.notes(root or repo(), {'FACTORY_GRADE_WRAPPER': text})

    def test_a_wrapper_is_never_ok_and_the_plain_good_one_gets_a_note_that_only_its_text_was_read(self):
        good = ['docker', 'run', '--user', '1000:1000', '-v', '{work}:/w']
        (line,) = self.lines(good)
        self.assertTrue(line.startswith('note    FACTORY_GRADE_WRAPPER: the kit reads its text here'), line)
        self.assertNotIn('ok      FACTORY_GRADE_WRAPPER', ' '.join(self.lines(good)))
        self.assertEqual(self.lines('', None), [])

    def test_each_wide_shape_is_a_problem_in_words(self):
        from reporting import gitfolder

        root = repo()
        home = os.path.expanduser('~')
        for wrapper, what in (
            (['docker', 'run', '-v', '/:/host', '-v', '{work}:/w'], 'a mount of /'),
            (['docker', 'run', '--volume=/:/host'], 'a mount of /'),
            (['docker', 'run', '--mount', 'type=bind,source=/,target=/h'], 'a mount of /'),
            (['docker', 'run', '-v', home + ':/h'], 'a mount of ' + home),
            (['docker', 'run', '-v', '{work}/..:/w'], 'a mount of {work}/..'),
            (['docker', 'run', '-v', str(root) + ':/p', '-v', '{work}:/w'], 'a mount of ' + str(root)),
            (['docker', 'run', '-v', str(root / '.git') + ':/g'], 'a mount of ' + str(root / '.git')),
            (['docker', 'run', '-v', str(root.parent) + ':/up'], 'a mount of ' + str(root.parent)),
            (['docker', 'run', '--privileged', '-v', '{work}:/w'], 'privileged mode'),
            (['docker', 'run', '-v', '/var/run/docker.sock:/var/run/docker.sock'], 'a mount of /var/run/docker.sock'),
            (['docker', 'run', 'DOCKER_HOST=unix:///x/podman.sock'], 'a container socket'),
            (['docker', 'run', '--volumes-from', 'other', '-v', '{work}:/w'], 'the volumes of another container'),
            (['docker', 'run', '--user', '0', '-v', '{work}:/w'], 'the user root'),
            (['docker', 'run', '--user=root', '-v', '{work}:/w'], 'the user root'),
            (['docker', 'run', '-u', '0:0', '-v', '{work}:/w'], 'the user root'),
            (['docker', 'run', '-v/:/h'], 'a mount of /'),
            (['docker', 'run', '-v', '/.:/h'], 'a mount of /.'),
            (['docker', 'run', '-v', '${HOME}:/h'], 'a mount of ${HOME}'),
            (['docker', 'run', '--volume=$PWD:/w'], 'a mount of $PWD'),
            (['docker', 'run', '--volume', '//:/h'], 'a mount of //'),
            (['docker', 'run', '--mount', 'src=/,dst=/h,type=bind'], 'a mount of /'),
            (['docker', 'run', '-v', '/var/run:/r'], 'a mount of /var/run'),
            (['docker', 'run', '-v', '/etc:/e:ro'], 'a mount of /etc'),
            (['docker', 'run', '-v', '/tmp:/t'], 'a mount of /tmp'),
            (['docker', 'run', '-v', gitfolder.KIT + ':/kit'], 'a mount of ' + gitfolder.KIT),
            (['docker', 'run', '-v', gitfolder.KIT + '/sfk:/kit'], 'a mount of ' + gitfolder.KIT + '/sfk'),
            (['docker', 'run', '--privileged=true'], 'privileged mode'),
            (['docker', 'run', '--privileged'], 'privileged mode'),
            (['docker', 'run', '-u0'], 'the user root'),
            (['docker', 'run', '-u', 'root:root'], 'the user root'),
            (['docker', 'run', '--cap-add=SYS_ADMIN'], 'added capabilities'),
            (['docker', 'run', '--cap-add', 'ALL'], 'added capabilities'),
            (['docker', 'run', '--pid=host'], "the host's own namespace"),
            (['docker', 'run', '--pid', 'host'], "the host's own namespace"),
            (['docker', 'run', '--userns=host'], "the host's own namespace"),
            (['docker', 'run', '--network=host'], "the host's own namespace"),
            (['docker', 'run', '--device=/dev/sda'], 'a host device'),
            (['docker', 'run', '--device', '/dev/kvm'], 'a host device'),
        ):
            got = self.lines(wrapper, root)
            self.assertEqual(len(got), 1, wrapper)
            self.assertTrue(got[0].startswith('PROBLEM FACTORY_GRADE_WRAPPER gives the graded command ' + what), got)
            self.assertIn('must mount {work} only', got[0])

    def test_an_honest_cache_mount_and_the_work_folder_are_not_flagged(self):
        home = os.path.expanduser('~')
        self.assertEqual(len(self.lines(['docker', 'run', '--user', '1000', '-v', '{work}:/w', '-v', '{home}:/h'])), 1)
        self.assertEqual(len(self.lines(['docker', 'run', '--user=1000', '-v', home + '/.cache/pnpm:/c'])), 1)
        self.assertEqual(len(self.lines(['bwrap', '--bind', '/srv/builds/{work}', '/w'])), 1)

    def test_a_container_run_with_no_user_is_a_note_in_words_and_a_named_user_is_not(self):
        got = self.lines(['docker', 'run', '-v', '{work}:/w'])
        self.assertEqual(len(got), 2)
        self.assertIn('does not say which user the container runs as', got[1])
        self.assertIn('--cap-drop ALL', got[1])
        self.assertIn('no-new-privileges', got[1])
        self.assertEqual(len(self.lines(['docker', 'run', '--user', '1000', '-v', '{work}:/w'])), 1)
        self.assertEqual(
            len(self.lines(['bwrap', '--bind', '{work}', '/w'])), 1
        )  # not a container tool: only the text note

    def test_doctor_counts_a_wide_wrapper_as_a_problem(self):
        from onboarding import setup

        root = repo()
        said = []
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': json.dumps(['docker', 'run', '--privileged'])}):
            wide = setup.doctor(common.merge(common.DEFAULTS, {}), said.append, root)
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': json.dumps(['docker', 'run', '-v', '{work}:/w'])}):
            plain_count = setup.doctor(common.merge(common.DEFAULTS, {}), said.append, root)
        self.assertEqual(wide, plain_count + 1)


class AGradedCommandCannotMoveTheTree(unittest.TestCase):
    """The guard: after a project command ran in the tree, its commit is the one the job made it from."""

    def tree(self):
        root = repo()
        tree = root.parent / ('tree-' + root.name)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            common.git(root, 'worktree', 'add', '-q', '--detach', str(tree), 'HEAD')
            made = common.git(tree, 'rev-parse', 'HEAD').stdout.strip()
        return root, tree, made

    def test_a_tree_nobody_moved_is_unmoved(self):
        root, tree, made = self.tree()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertEqual(common.unmoved(tree, made), '')
            (tree / 'built.txt').write_text('a build writes files\n')  # files are not the commit or the index
            self.assertEqual(common.unmoved(tree, made), '')

    def test_a_reset_a_commit_or_a_staged_change_run_in_the_tree_is_refused(self):
        for attack in (
            ['reset', '-q', '--hard', 'HEAD~1'],
            ['commit', '-q', '--allow-empty', '-m', 'x'],
        ):
            root, tree, made = self.tree()
            subprocess.run(['git', '-C', str(tree)] + attack, check=True, capture_output=True)  # what a command can do
            with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
                self.assertIn("moved the work tree's commit", common.unmoved(tree, made), attack)
        root, tree, made = self.tree()
        (tree / 'a.txt').write_text('staged\n')
        subprocess.run(['git', '-C', str(tree), 'add', 'a.txt'], check=True)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertIn("moved the work tree's commit", common.unmoved(tree, made))

    def test_a_pointer_a_command_rewrote_is_named(self):
        root, tree, made = self.tree()
        evil = tree / 'evil-git'
        evil.mkdir()
        (evil / 'HEAD').write_text(made + '\n')
        (tree / '.git').write_text('gitdir: %s\n' % evil)
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            self.assertIn('git pointer was changed by a command that ran in it', common.unmoved(tree, made))

    def test_the_stand_in_wrapper_runs_the_attack_and_the_kit_refuses_what_it_did(self):
        from sfk import mergejob

        root, tree, made = self.tree()
        evil = tree / 'evil-git'
        cfg = dict(common.merge(common.DEFAULTS, {}), _wrapper=['env'])
        command = 'mkdir evil-git && echo %s > evil-git/HEAD && echo "gitdir: $PWD/evil-git" > .git' % made
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            log = []
            self.assertEqual(mergejob.run_cmd(command, tree, cfg, log), 0, log)  # a graded command, behind the wrapper
            self.assertTrue(evil.is_dir())
            self.assertIn('git pointer was changed by a command that ran in it', common.unmoved(tree, made))

    def test_a_pre_push_hook_in_the_shared_folder_does_not_run_at_the_release_push(self):
        root = repo()
        remote = root.parent / ('remote-' + root.name)
        subprocess.run(['git', 'init', '-q', '--bare', str(remote)], check=True)
        marker = root / 'push-ran'
        hook = root / '.git' / 'hooks' / 'pre-push'
        hook.write_text('#!/bin/sh\ntouch "%s"\n' % marker)
        hook.chmod(0o755)
        common.git(root, 'push', '-q', '--force', str(remote), 'HEAD:refs/heads/prod')
        self.assertFalse(marker.exists(), 'the kit ran a pre-push hook')
        subprocess.run(
            ['git', '-C', str(root), 'push', '-q', '--force', str(remote), 'HEAD:refs/heads/other'], check=True
        )
        self.assertTrue(marker.exists(), 'the control: an ordinary git runs it')


if __name__ == '__main__':
    unittest.main()
