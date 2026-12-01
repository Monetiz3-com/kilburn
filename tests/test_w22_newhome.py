"""The new folder: made from one commit, verified, under a marker, with a state record. Real git on scratch folders;
no network. Each guard has a test that fails when the guard is removed."""

import hashlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from freshstart import newhome, steps

from sfk import setupstops
from sfk.common import FactoryError

KEY = 'AKIA' + 'IOSFODNN7EXAMPLE'
TOKEN = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'


def sh(cwd, *argv):
    return subprocess.run(['git', '-C', str(cwd)] + list(argv), capture_output=True, text=True, check=True).stdout


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.src = self.tmp / 'old'
        self.src.mkdir()
        sh(self.src, 'init', '-q', '-b', 'main')
        sh(self.src, 'config', 'user.email', 'a@b.c')
        sh(self.src, 'config', 'user.name', 'n')
        sh(self.src, 'remote', 'add', 'origin', 'https://example.invalid/old.git')
        files = {
            'src/app.py': 'print(1)\n',
            'README.md': 'hello\n',
            'run.sh': '#!/bin/sh\n',
            'CLAUDE.md': 'old rules\n',
            '.claude/settings.json': '{}\n',
            'records/old.md': 'old record\n',
            '.github/workflows/ci.yml': 'name: ci\n',
            '.github/workflows/nightly.yml': 'on:\n  schedule:\n    - cron: "0 3 * * *"\n',
            '.github/CODEOWNERS': '* @old-team\n',
            'config/prod.env': 'KEY=%s\n' % KEY,
            'docs/program/PRD.md': 'the old master\n',
        }
        for name, text in files.items():
            p = self.src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        (self.src / 'run.sh').chmod(0o755)
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'one')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        self.target = self.tmp / 'new'
        self.said = []

    def make(self, **kw):
        return newhome.make(
            self.src, self.commit, self.target, kw.pop('leave_out', ['records/']), out=self.said.append, **kw
        )

    def snapshot(self):
        refs = sh(self.src, 'for-each-ref')
        conf = (self.src / '.git' / 'config').read_bytes()
        tree = {
            str(p.relative_to(self.src)): p.read_bytes()
            for p in self.src.rglob('*')
            if p.is_file() and '.git' not in p.parts
        }
        return refs, conf, tree

    def leftovers(self):
        return [p.name for p in self.tmp.iterdir() if p.name not in ('old',)]


class Making(Project):
    def test_left_out_and_kept(self):
        before = self.snapshot()
        got = self.make()
        self.assertEqual(Path(got['home']), self.target.resolve())
        for gone in (
            'CLAUDE.md',
            '.claude/settings.json',
            'records/old.md',
            '.github/workflows/ci.yml',
            '.github/workflows/nightly.yml',
            '.github/CODEOWNERS',
            'config/prod.env',
            'docs/program/PRD.md',
        ):
            self.assertFalse((self.target / gone).exists(), gone)
            self.assertIn(gone, got['left_out'])
            self.assertIn(gone, '\n'.join(self.said), gone)
        self.assertEqual((self.target / 'docs/history/old-way/PRD.md').read_text(), 'the old master\n')
        self.assertEqual((self.target / 'src/app.py').read_text(), 'print(1)\n')
        self.assertTrue(os.access(str(self.target / 'run.sh'), os.X_OK))
        self.assertEqual(sh(self.target, 'rev-list', '--count', 'HEAD').strip(), '1')
        self.assertIn(self.commit, sh(self.target, 'log', '-1', '--format=%B'))
        self.assertEqual(sh(self.target, 'remote').strip(), '')
        self.assertFalse(Path(self.tmp / '.new.takeover-unfinished.json').exists())
        self.assertEqual(self.leftovers(), ['new'])
        self.assertEqual(self.snapshot(), before)  # the source is byte-identical: refs, configuration, working folder

    def test_the_list_is_printed_before_the_folder_is_final(self):
        seen = []
        self.said = type(
            'S', (list,), {'append': lambda s, x: (seen.append((x, self.target.exists())), list.append(s, x))}
        )()
        self.make()
        listed = [exists for text, exists in seen if 'left out' in text]
        self.assertTrue(listed and not any(listed))

    def test_uncommitted_work_is_listed_not_copied(self):
        (self.src / 'src/app.py').write_text('print(2)\n')
        (self.src / 'new.txt').write_text('x\n')
        got = self.make()
        self.assertEqual((self.target / 'src/app.py').read_text(), 'print(1)\n')
        self.assertFalse((self.target / 'new.txt').exists())
        self.assertEqual(sorted(got['dirty']), ['new.txt', 'src/app.py'])
        self.assertIn('new.txt', '\n'.join(self.said))

    def test_dirty_choice_commit_first_refuses(self):
        (self.src / 'new.txt').write_text('x\n')
        with self.assertRaises(FactoryError):
            newhome.make(self.src, self.commit, self.target, out=self.said.append, ask=lambda q: 'c')
        self.assertEqual(self.leftovers(), [])

    def test_a_kept_workflow_is_named_and_stays(self):
        self.make(keep_workflows=['.github/workflows/ci.yml'])
        self.assertTrue((self.target / '.github/workflows/ci.yml').is_file())
        self.assertFalse((self.target / '.github/workflows/nightly.yml').exists())

    def test_secret_is_found_in_the_commit_not_the_working_folder(self):
        (self.src / 'config/prod.env').write_text('clean\n')  # uncommitted change: the commit still holds the secret
        got = self.make()
        self.assertEqual(got['left_out']['config/prod.env'], 'secret')

    def test_removal_proof_the_secret_scan(self):
        with mock.patch.object(newhome.leaving, 'value_secret', lambda text: ''):
            self.make()
        self.assertTrue((self.target / 'config/prod.env').exists())  # without the guard the secret is copied

    def test_removal_proof_the_workflow_rule(self):
        with mock.patch.object(newhome, 'WORKFLOWS', ()):
            self.make()
        self.assertTrue((self.target / '.github/workflows/nightly.yml').exists())


class Links(Project):
    def test_a_link_out_of_the_project_is_left_out_and_named(self):
        (self.src / 'out').symlink_to('/etc/hostname')
        (self.src / 'up').symlink_to('../elsewhere')
        (self.src / 'src' / 'in').symlink_to('app.py')
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'links')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        got = self.make()
        self.assertEqual((got['left_out']['out'], got['left_out']['up']), ('link', 'link'))
        self.assertFalse((self.target / 'out').is_symlink() or (self.target / 'up').is_symlink())
        self.assertTrue((self.target / 'src' / 'in').is_symlink())  # a link inside the project is carried

    def test_the_quick_check_knows_a_makefile_test_target(self):
        (self.src / 'Makefile').write_text('test:\n\tfalse\n')
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'make')
        commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        got = steps.run_steps(
            self.src, commit, self.target, out=self.said.append, hooks={'yes': lambda h, s: True}, ask=lambda q: 'y'
        )
        self.assertIn('red: make test', got['steps']['checks']['result'])


class Refusals(Project):
    def refused(self, *a, **k):
        with self.assertRaises(FactoryError) as c:
            newhome.make(*a, out=self.said.append, **k)
        return str(c.exception)

    def test_target_not_empty(self):
        self.target.mkdir()
        (self.target / 'x').write_text('x')
        self.assertIn('not empty', self.refused(self.src, self.commit, self.target))
        self.assertEqual((self.target / 'x').read_text(), 'x')

    def test_empty_target_is_allowed(self):
        self.target.mkdir()
        self.make()
        self.assertTrue((self.target / 'README.md').is_file())

    def test_target_inside_source(self):
        self.assertIn('inside', self.refused(self.src, self.commit, self.src / 'sub'))

    def test_not_a_repository(self):
        plain = self.tmp / 'plain'
        plain.mkdir()
        self.assertIn('not a git repository', self.refused(plain, 'HEAD', self.target))

    def test_missing_commit(self):
        self.refused(self.src, 'deadbeef' * 5, self.target)
        self.assertEqual(self.leftovers(), [])

    def test_disk_too_small_refuses_with_the_numbers(self):
        with mock.patch.object(newhome.shutil, 'disk_usage', return_value=mock.Mock(free=0)):
            self.assertIn('0 MB are free', self.refused(self.src, self.commit, self.target))
        self.assertEqual(self.leftovers(), [])


class Verified(Project):
    def test_a_copy_cut_short_is_not_complete(self):
        real = newhome.unpack

        def half(archive, dest):
            real(archive, dest)
            os.unlink(str(Path(dest, 'src/app.py')))
            raise OSError('the disk went away')

        with mock.patch.object(newhome, 'unpack', half), self.assertRaises(OSError):
            self.make()
        self.assertEqual(self.leftovers(), [])

    def test_a_copy_missing_a_file_quietly_is_refused(self):
        real = newhome.unpack

        def short(archive, dest):
            real(archive, dest)
            os.unlink(str(Path(dest, 'src/app.py')))

        with mock.patch.object(newhome, 'unpack', short), self.assertRaises(FactoryError) as c:
            self.make()
        self.assertIn('src/app.py', str(c.exception))
        self.assertEqual(self.leftovers(), [])

    def test_a_corrupt_file_is_refused(self):
        real = newhome.unpack

        def corrupt(archive, dest):
            real(archive, dest)
            Path(dest, 'src/app.py').write_text('print(9)\n')

        with mock.patch.object(newhome, 'unpack', corrupt), self.assertRaises(FactoryError) as c:
            self.make()
        self.assertIn('src/app.py', str(c.exception))
        self.assertEqual(self.leftovers(), [])


class Marked(Project):
    def killed(self):
        with mock.patch.object(newhome, 'unpack', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.make()

    def stale(self, source=None, commit=None, name='.new.new-1', token='tok', marker_token='tok'):
        """A folder an unfinished take-over left, with its made-by token, and the marker it wrote."""
        (self.tmp / name / '.git').mkdir(parents=True, exist_ok=True)
        (self.tmp / name / '.git' / newhome.MADE).write_text(token)
        (self.tmp / name / 'f').write_text('x')
        newhome.marker_path(self.target).write_text(
            json.dumps(
                {'source': str(source or self.src.resolve()), 'commit': commit or self.commit, 'token': marker_token}
            )
        )

    def test_a_marker_is_written_before_the_first_file(self):
        seen = []
        real = newhome.git

        def spy(root, *a, **k):
            if 'archive' in a:
                seen.append(newhome.marker_path(self.target).exists())
            return real(root, *a, **k)

        with mock.patch.object(newhome, 'git', spy):
            self.make()
        self.assertEqual(seen, [True])

    def test_an_unfinished_run_is_said_and_taken_back(self):
        self.stale()
        with self.assertRaises(FactoryError):
            self.make()
        self.assertTrue((self.tmp / '.new.new-1').exists())  # without a yes nothing is touched
        newhome.make(self.src, self.commit, self.target, out=self.said.append, ask=lambda q: 'y')
        self.assertIn('did not finish', '\n'.join(self.said))
        self.assertFalse((self.tmp / '.new.new-1').exists())
        self.assertTrue((self.target / 'README.md').is_file())

    def test_another_source_refuses(self):
        self.stale(source=self.tmp / 'other')
        with self.assertRaises(FactoryError) as c:
            newhome.make(self.src, self.commit, self.target, out=self.said.append, ask=lambda q: 'y')
        self.assertIn('never mixed', str(c.exception))
        self.assertTrue((self.tmp / '.new.new-1').exists())

    def test_another_commit_refuses(self):
        self.stale(commit='0' * 40)
        with self.assertRaises(FactoryError):
            newhome.make(self.src, self.commit, self.target, out=self.said.append, ask=lambda q: 'y')

    def test_a_marker_naming_the_source_and_a_neighbour_removes_neither(self):
        keep = self.tmp / 'keep'
        keep.mkdir()
        (keep / 'f').write_text('x')
        self.stale()
        newhome.marker_path(self.target).write_text(
            json.dumps(
                {'source': str(self.src), 'commit': self.commit, 'made': [str(self.src), '../keep', 'keep', 'old']}
            )
        )
        newhome.take_back(self.target, self.said.append)
        self.assertTrue((keep / 'f').exists() and (self.src / 'README.md').exists())
        self.assertTrue((self.tmp / '.new.new-1').exists())  # no token in this marker: nothing is removed at all

    def test_only_a_folder_with_the_matching_token_beside_the_target_is_taken_back(self):
        self.stale()
        self.stale(name='.new.new-2', token='other', marker_token='tok')  # the marker's token is 'tok'
        (self.tmp / '.new.new-3').mkdir()  # no token at all
        (self.tmp / 'real').mkdir()
        (self.tmp / '.new.new-4').symlink_to(self.tmp / 'real')
        newhome.take_back(self.target, self.said.append)
        self.assertEqual(
            sorted(p.name for p in self.tmp.iterdir() if p.name.startswith('.new.')),
            ['.new.new-2', '.new.new-3', '.new.new-4'],
        )
        self.assertTrue((self.tmp / 'real').is_dir() and (self.src / 'README.md').exists())

    def test_a_kill_leaves_a_marker_and_a_folder_that_the_next_run_takes_back(self):
        with mock.patch.object(newhome, 'unpack', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.make()
        self.assertEqual(self.leftovers(), [])  # the folder this run made is removed even on a kill
        self.stale()  # a hard kill could not remove it: the folder stays with the marker
        self.make_with_yes()
        self.assertFalse((self.tmp / '.new.new-1').exists())

    def make_with_yes(self):
        return newhome.make(self.src, self.commit, self.target, out=self.said.append, ask=lambda q: 'y')

    def test_a_run_removes_only_the_folder_it_made(self):
        (self.tmp / ('.new.new-%d' % os.getpid())).mkdir()  # the old predictable name: not ours
        with mock.patch.object(newhome, 'unpack', side_effect=OSError('x')), self.assertRaises(OSError):
            self.make()
        self.assertTrue((self.tmp / ('.new.new-%d' % os.getpid())).is_dir())
        with mock.patch.object(newhome.tempfile, 'mkdtemp', side_effect=OSError('x')), self.assertRaises(OSError):
            self.make()
        self.assertTrue((self.tmp / ('.new.new-%d' % os.getpid())).is_dir())

    def test_the_archive_is_inside_the_folder_that_is_taken_back(self):
        seen = []
        real = newhome.unpack

        def spy(archive, dest):
            seen.append(Path(archive).parent.parent == Path(dest) and Path(dest).name.startswith('.new.new-'))
            return real(archive, dest)

        with mock.patch.object(newhome, 'unpack', spy):
            self.make()
        self.assertEqual(seen, [True])
        self.assertEqual(self.leftovers(), ['new'])


class Stepping(Project):
    def go(self, **k):
        k['hooks'] = dict({'yes': lambda h, s: True}, **k.get('hooks', {}))
        k.setdefault('ask', lambda q: 'y')
        return steps.run_steps(self.src, self.commit, self.target, ['records/'], out=self.said.append, **k)

    def test_steps_run_once_and_wait_for_the_others(self):
        calls = []
        got = self.go(
            commands=[['sh', '-c', 'echo bad >&2; exit 3']], hooks={'yes': lambda h, s: calls.append('yes') or True}
        )
        self.assertTrue(got['steps']['checks']['done'])
        self.assertIn('red', got['steps']['checks']['result'])
        self.assertIn('red', '\n'.join(self.said))
        self.assertTrue(got['steps']['yes']['done'])
        self.assertFalse(got['steps']['repository']['done'])
        self.assertIn('waiting for the owner of repository', got['steps']['repository']['result'])
        self.assertFalse(got['steps']['note']['done'])
        self.assertFalse((self.src / steps.NOTE).exists())
        self.assertEqual(got['steps']['note']['result'], 'waits for push')
        self.said.clear()
        self.go(commands=[['false']], hooks={'yes': lambda h, s: calls.append('again') or True})
        self.assertEqual(calls, ['yes', 'again'])  # the yes is asked on every run; a step that is done is not redone
        self.assertNotIn('red:', '\n'.join(self.said))
        self.assertIn('Next: repository', '\n'.join(self.said))
        self.assertTrue(json.loads((self.target / '.git' / newhome.STATE).read_text())['steps']['copy']['done'])

    def test_the_command_says_the_state_and_an_unfinished_marker(self):
        self.go(commands=[])
        factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
        r = subprocess.run(
            ['python3', str(factory), 'fresh', '--state', str(self.target)],
            capture_output=True,
            text=True,
            cwd=str(self.tmp),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        for want in ('copy: done', 'repository: waiting', 'left out of the copy: 8 file(s)', self.commit):
            self.assertIn(want, r.stdout)
        newhome.marker_path(self.target).write_text('{}')  # a record stands beside it: the take-over did finish
        r = subprocess.run(
            ['python3', str(factory), 'fresh', '--state', str(self.target)], capture_output=True, text=True
        )
        self.assertNotIn('did not finish', r.stdout)
        r = subprocess.run(
            ['python3', str(factory), 'fresh', '--state', str(self.tmp / 'none')], capture_output=True, text=True
        )
        self.assertEqual(r.returncode, 1)

    def test_note_is_written_only_with_a_yes(self):
        hooks = {n: (lambda h, s: 'ok') for n in steps.STEPS if n not in ('copy', 'checks', 'note', 'yes')}
        hooks['yes'] = lambda h, s: True
        got = self.go(commands=[], hooks=hooks, ask=lambda q: 'y')
        self.assertTrue(got['steps']['note']['done'])
        text = (self.src / steps.NOTE).read_text()
        self.assertIn('moved to %s' % self.target.resolve(), text)
        self.assertEqual(self.said[-1], 'Next: nothing: every step is done.')

    def test_note_without_a_yes_is_a_proposal(self):
        hooks = {n: (lambda h, s: 'ok') for n in steps.STEPS if n not in ('copy', 'checks', 'note', 'yes')}
        hooks['yes'] = lambda h, s: True
        got = self.go(commands=[], hooks=hooks, ask=lambda q: 'n')
        self.assertFalse(got['steps']['note']['done'])
        self.assertFalse((self.src / steps.NOTE).exists())
        self.assertIn('Proposed, not written', '\n'.join(self.said))

    def test_a_different_commit_asks(self):
        self.go(commands=[])
        (self.src / 'more.txt').write_text('m')
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'two')
        sha2 = sh(self.src, 'rev-parse', 'HEAD').strip()
        with self.assertRaises(FactoryError) as c:
            steps.run_steps(self.src, sha2, self.target, out=self.said.append, hooks={'yes': lambda h, s: True})
        self.assertIn('Use that commit', str(c.exception))

    def test_a_kill_between_steps_leaves_a_state_that_resumes(self):
        with self.assertRaises(KeyboardInterrupt):
            self.go(commands=[], hooks={'yes': mock.Mock(side_effect=KeyboardInterrupt)})
        got = self.go(commands=[], hooks={'yes': lambda h, s: True})
        self.assertTrue(got['steps']['yes']['done'])
        self.assertTrue(got['steps']['checks']['done'])


def cli(*argv):
    factory = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'
    return subprocess.run(['python3', str(factory)] + list(argv), capture_output=True, text=True)


class Review(Project):
    """The review's findings, each with the test that fails when its guard is removed."""

    def go(self, **k):
        k['hooks'] = dict({'yes': lambda h, s: True}, **k.get('hooks', {}))
        k.setdefault('ask', lambda q: 'y')
        return steps.run_steps(self.src, self.commit, self.target, ['records/'], out=self.said.append, **k)

    def write_record(self, edit):
        path = self.target / '.git' / newhome.STATE
        path.write_text(edit(json.loads(path.read_text())) if callable(edit) else edit)

    def test_a_submodule_is_left_out_and_named_with_no_traceback(self):
        sh(self.src, 'update-index', '--add', '--cacheinfo', '160000,%s,sub' % self.commit)
        sh(self.src, 'commit', '-q', '-m', 'sub')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        got = self.make()
        self.assertEqual(got['left_out']['sub'], 'link')
        self.assertFalse((self.target / 'sub').exists())

    def test_a_stale_marker_after_the_rename_is_cleared_and_not_said(self):
        self.go(commands=[])
        newhome.marker_path(self.target).write_text('{}')
        self.assertNotIn('did not finish', '\n'.join(cli('fresh', '--state', str(self.target)).stdout.splitlines()))
        self.go(commands=[])
        self.assertFalse(newhome.marker_path(self.target).exists())

    def test_the_record_is_written_whole_or_not_at_all(self):
        self.go(commands=[])
        before = (self.target / '.git' / newhome.STATE).read_text()
        with mock.patch.object(newhome.os, 'replace', side_effect=OSError('killed')), self.assertRaises(OSError):
            newhome.write_state(self.target, {'half': 'a record'})
        self.assertEqual((self.target / '.git' / newhome.STATE).read_text(), before)

    def test_nothing_is_copied_or_run_without_the_owners_recorded_yes(self):
        for hooks in ({}, {'yes': lambda h, s: ''}):
            with self.assertRaises(FactoryError):
                steps.run_steps(self.src, self.commit, self.target, hooks=hooks, out=self.said.append)
            self.assertFalse(self.target.exists())
            self.assertEqual(self.leftovers(), [])

    def test_the_checks_run_with_the_kits_cleaned_environment_and_say_so(self):
        probe = ['sh', '-c', 'test -z "$MY_SECRET_TOKEN"']
        with mock.patch.dict(os.environ, {'MY_SECRET_TOKEN': 's3cret'}):
            got = self.go(commands=[probe])
        self.assertEqual(got['steps']['checks']['result'], 'red: none; passed: sh -c test -z "$MY_SECRET_TOKEN"')
        said = '\n'.join(self.said)
        self.assertIn('They run as you: they can read your home folder and change any file you can', said)
        self.assertIn('only your tokens and keys are left out', said)
        self.assertNotIn('cleaned', said)

    def test_a_malformed_record_is_not_readable_and_never_a_traceback(self):
        self.go(commands=[])
        bad = ['[]', '"x"', '{}', '{"steps": []}', '[' * 200000, '{"steps": {"yes": "done"}}']
        bad.append(json.dumps(dict(json.loads((self.target / '.git' / newhome.STATE).read_text()), dirty='x')))
        for text in bad:
            self.write_record(text)
            r = cli('fresh', '--state', str(self.target))
            self.assertEqual((r.returncode, 'Traceback' in r.stderr), (1, False), text[:30])
            self.assertIn('not readable', r.stdout)
            with self.assertRaises(FactoryError):
                self.go(commands=[])

    def test_a_record_from_another_home_or_forged_is_not_this_folders(self):
        self.go(commands=[])
        other = self.tmp / 'other'
        shutil.copytree(str(self.target), str(other), symlinks=True)
        self.assertIn("not this folder's", cli('fresh', '--state', str(other)).stdout)
        self.write_record(lambda r: json.dumps(dict(r, left_out={})))
        self.assertIn("not this folder's", cli('fresh', '--state', str(self.target)).stdout)

    def test_control_characters_in_a_record_are_not_printed(self):
        self.go(commands=[])
        self.write_record(
            lambda r: json.dumps(dict(r, steps=dict(r['steps'], yes={'done': True, 'result': 'ok\x1b[31mred'})))
        )
        out = cli('fresh', '--state', str(self.target)).stdout
        self.assertIn('ok?[31mred', out)
        self.assertNotIn('\x1b', out)

    def test_leave_out_patterns_are_refused_when_they_could_leave_the_project(self):
        for bad in ('records/', [''], ['.'], ['..'], ['/etc'], ['a/../../b'], [1], None):
            with self.assertRaises(FactoryError, msg=repr(bad)):
                newhome.make(self.src, self.commit, self.target, bad, out=self.said.append)
        self.assertEqual(self.leftovers(), [])

    def test_the_count_of_copied_files_is_said_after_the_check(self):
        self.make()
        said = '\n'.join(self.said)
        self.assertNotIn('copied:', said)
        self.assertRegex(said.splitlines()[-1], r'complete: .* \(4 files; the commit and each file were checked')

    def test_an_export_rule_that_changes_the_archive_is_named_as_the_cause(self):
        (self.src / '.gitattributes').write_text('src/app.py export-ignore\n')
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'attrs')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        with self.assertRaises(FactoryError) as c:
            self.make()
        self.assertIn('export-ignore', str(c.exception))
        self.assertEqual(self.leftovers(), [])

    def test_a_link_whose_target_is_a_link_that_leaves_the_project_is_named(self):
        (self.src / 'hop').symlink_to('/etc/hostname')
        (self.src / 'first').symlink_to('hop')
        sh(self.src, 'add', '-A')
        sh(self.src, 'commit', '-q', '-m', 'chain')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()
        got = self.make()
        self.assertEqual((got['left_out']['first'], got['left_out']['hop']), ('link', 'link'))

    def test_a_target_that_is_a_link_is_refused_with_a_sentence(self):
        (self.tmp / 'real').mkdir()
        self.target.symlink_to(self.tmp / 'real')
        with self.assertRaises(FactoryError) as c:
            self.make()
        self.assertIn('is a link', str(c.exception))
        self.assertEqual(list((self.tmp / 'real').iterdir()), [])

    def test_a_note_already_in_the_old_folder_is_said_and_replaced_only_on_a_yes(self):
        (self.src / steps.NOTE).write_text('mine\n')
        asked = []
        got = self.go(
            commands=[],
            hooks={n: (lambda h, s: 'ok') for n in steps.STEPS if n not in ('yes', 'copy', 'checks', 'note')},
            ask=lambda q: asked.append(q) or 'n',
        )
        self.assertFalse(got['steps']['note']['done'])
        self.assertEqual((self.src / steps.NOTE).read_text(), 'mine\n')
        self.assertIn('already has a', '\n'.join(self.said))
        self.assertTrue(any('replaces the file' in q for q in asked))


class Round3(Project):
    go, stale = Review.go, Marked.stale

    def test_a_target_name_with_a_glob_takes_back_only_its_own_folders(self):
        mark = self.tmp / 'a*'
        self.stale(name='.ab.new-1')  # another target's folder, with this marker's token
        newhome.marker_path(mark).write_text(
            json.dumps({'source': str(self.src), 'commit': self.commit, 'token': 'tok'})
        )
        newhome.take_back(mark, self.said.append)
        self.assertTrue((self.tmp / '.ab.new-1').exists())

    def test_a_folder_with_another_token_is_named_as_left_alone(self):
        self.stale(name='.new.new-5', token='other', marker_token='tok')
        newhome.take_back(self.target, self.said.append)
        self.assertTrue((self.tmp / '.new.new-5').exists())
        self.assertRegex(self.said[-1], r'Left alone.*\.new\.new-5')

    def test_the_checks_are_asked_first_and_not_run_on_a_no(self):
        asked = []
        got = self.go(commands=[['sh', '-c', 'touch ran']], ask=lambda q: asked.append(q) or 'n')
        self.assertFalse((self.target / 'ran').exists())
        self.assertEqual((got['steps']['checks']['done'], got['steps']['checks']['result']), (False, 'not run'))
        self.assertTrue(any('can read your home folder and change any file you can' in q for q in asked))
        self.go(commands=[['sh', '-c', 'touch ran']])  # a later yes runs them
        self.assertTrue((self.target / 'ran').exists())

    def test_the_yes_must_be_exactly_true_and_sees_the_plan(self):
        seen = []
        for said in ('yes', 1, None):
            with self.assertRaises(FactoryError):
                self.go(hooks={'yes': lambda h, s, said=said: said})
            self.assertFalse(self.target.exists())
        self.go(commands=[], hooks={'yes': lambda h, s: seen.append(s['plan']) or True})
        self.assertEqual(seen[0]['commit'], self.commit)
        self.assertEqual(seen[0]['leave_out'], ['records/'])
        rec = json.loads((self.target / '.git' / newhome.STATE).read_text())
        self.assertEqual(rec['plan'], seen[0])

    def test_another_plan_is_refused_on_a_rerun(self):
        self.go(commands=[])
        with self.assertRaises(FactoryError) as c:
            steps.run_steps(
                self.src, self.commit, self.target, ['docs/'], hooks={'yes': lambda h, s: True}, out=self.said.append
            )
        self.assertIn('another plan', str(c.exception))

    def test_a_dangling_link_at_the_notes_name_is_not_written_through(self):
        outside = self.tmp / 'outside.txt'
        (self.src / steps.NOTE).symlink_to(outside)
        hooks = {n: (lambda h, s: 'ok') for n in steps.STEPS if n not in ('yes', 'copy', 'checks', 'note')}
        got = self.go(commands=[], hooks=hooks)
        self.assertFalse(outside.exists())
        self.assertFalse(got['steps']['note']['done'])
        self.assertIn('will not write to it', '\n'.join(self.said))

    def test_a_pattern_that_matches_nothing_is_said_and_the_record_is_a_report_not_a_proof(self):
        newhome.make(self.src, self.commit, self.target, ['records/', 'nothing-here/'], out=self.said.append)
        self.assertIn('this pattern left out nothing: nothing-here/', '\n'.join(self.said))
        self.assertNotIn('left out nothing: records/', '\n'.join(self.said))
        self.go(commands=[])
        self.assertIn(
            'a report of what the kit did here, not a proof', cli('fresh', '--state', str(self.target)).stdout
        )


class Round4(Project):
    go, write_record = Review.go, Review.write_record

    def test_the_checks_question_needs_a_terminal_for_the_real_input_and_a_non_text_reply_is_no(self):
        with mock.patch('sys.stdin', io.StringIO('y\n')), self.assertRaises(FactoryError):
            self.go(commands=[['sh', '-c', 'touch ran']], ask=input)
        self.assertFalse((self.target / 'ran').exists())
        for reply in (None, 5, b'y'):
            got = self.go(commands=[['sh', '-c', 'touch ran']], ask=lambda q, reply=reply: reply)
            self.assertEqual(got['steps']['checks']['result'], 'not run')
        self.assertFalse((self.target / 'ran').exists())

    def test_a_forged_record_is_not_a_yes_and_not_a_copy(self):
        self.go(commands=[])
        forged = self.tmp / 'forged'
        shutil.copytree(str(self.target), str(forged), symlinks=True)
        rec = json.loads((forged / '.git' / newhome.STATE).read_text())
        rec['home'] = str(forged.resolve())
        (forged / '.git' / newhome.STATE).write_text(json.dumps(rec))
        (forged / '.git' / newhome.MADE).unlink()
        with self.assertRaises(FactoryError) as c:  # no token file: the kit never copied this folder
            steps.run_steps(
                self.src, self.commit, forged, ['records/'], hooks={'yes': lambda h, s: True}, out=self.said.append
            )
        self.assertIn("not made by the kit's copy", str(c.exception))
        with self.assertRaises(FactoryError):  # and with no yes step given nothing goes on
            steps.run_steps(self.src, self.commit, self.target, ['records/'], out=self.said.append)

    def test_the_yes_is_asked_on_every_run_whatever_the_record_says(self):
        self.go(commands=[])
        with self.assertRaises(FactoryError):
            self.go(commands=[], hooks={'yes': lambda h, s: False})

    def test_an_edited_key_or_plan_in_the_record_is_refused(self):
        self.go(commands=[])
        for edit in (lambda r: dict(r, plan_key='0' * 64), lambda r: dict(r, plan=dict(r['plan'], leave_out=['x/']))):
            self.write_record(lambda r, edit=edit: json.dumps(edit(r)))
            with self.assertRaises(FactoryError) as c:
                self.go(commands=[])
            self.assertIn('another plan', str(c.exception))
            self.write_record(
                lambda r: json.dumps(
                    dict(
                        r,
                        plan_key=hashlib.sha256(
                            json.dumps(dict(r['plan'], leave_out=['records/']), sort_keys=True).encode()
                        ).hexdigest(),
                        plan=dict(r['plan'], leave_out=['records/']),
                    )
                )
            )

    def test_the_hosted_workflows_kept_are_part_of_the_plan(self):
        seen = []
        self.go(
            commands=[],
            keep_workflows=['.github/workflows/ci.yml'],
            hooks={'yes': lambda h, s: seen.append(s['plan']) or True},
        )
        self.assertEqual(seen[0]['keep_workflows'], ['.github/workflows/ci.yml'])
        with self.assertRaises(FactoryError) as c:
            self.go(commands=[])
        self.assertIn('another plan', str(c.exception))

    def test_a_folder_at_the_notes_name_is_said_not_a_traceback(self):
        (self.src / steps.NOTE).mkdir()
        hooks = {n: (lambda h, s: 'ok') for n in steps.STEPS if n not in ('yes', 'copy', 'checks', 'note')}
        got = self.go(commands=[], hooks=hooks)
        self.assertFalse(got['steps']['note']['done'])
        self.assertIn('I will not write to it', '\n'.join(self.said))

    def tree_with_two_cases(self):
        """The commit holds `.claude/settings.json` and `.CLAUDE/x.json`: made through git's index, never on the disk
        (a disk that keeps one name for both, as a Mac's does, cannot hold the two folders to make it from)."""
        blob = subprocess.run(
            ['git', '-C', str(self.src), 'hash-object', '-w', '--stdin'], input='{}\n', capture_output=True, text=True
        ).stdout.strip()
        sh(self.src, 'update-index', '--add', '--cacheinfo', '100644,%s,.CLAUDE/x.json' % blob)
        sh(self.src, 'commit', '-q', '-m', 'case')
        self.commit = sh(self.src, 'rev-parse', 'HEAD').strip()

    def test_a_tool_folder_in_another_case_is_left_out(self):
        self.tree_with_two_cases()
        if (self.src / '.CLAUDE').is_dir() and (self.src / '.claude').samefile(self.src / '.CLAUDE'):
            self.skipTest(
                'this disk keeps .claude and .CLAUDE as one folder: the take-over refuses such a project with a '
                'sentence before it copies anything (test_a_disk_that_folds_case_refuses_two_names_before_it_copies)'
            )
        got = self.make()
        self.assertEqual(got['left_out']['.CLAUDE/x.json'], 'tool')
        self.assertFalse((self.target / '.CLAUDE').exists())

    def test_a_disk_that_folds_case_refuses_two_names_before_it_copies(self):
        self.tree_with_two_cases()
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        (tmp / '.git').mkdir()
        if not (tmp / '.GIT').exists():  # a disk that really folds case needs no stand-in: this is the real refusal
            os.symlink('.git', str(tmp / '.GIT'))  # `.GIT` is `.git`: what a disk that folds case shows
        with self.assertRaises(FactoryError) as c:
            newhome._stage(
                str(self.src), self.commit, newhome.tree(self.src, self.commit), tmp, (), (), lambda *a: None
            )
        self.assertIn('differ only by letter case', str(c.exception))
        self.assertIn('nothing was copied', str(c.exception))
        self.assertEqual({p.name.lower() for p in tmp.iterdir()}, {'.git'})  # nothing was unpacked


class Matching(Project):
    def plan(self, **k):
        return dict(
            {'source': str(self.src), 'commit': self.commit, 'folder': str(self.target), 'repo': 'o/r',
             'leave_out': ['records/'], 'keep_workflows': []}, **k)  # fmt: skip

    def test_the_kits_own_copy_matches_and_a_forged_bystander_folder_does_not(self):
        self.make()
        self.assertEqual(setupstops.matches(self.target, self.plan()), (True, ''))
        other = self.tmp / 'bystander'
        other.mkdir()
        sh(other, 'init', '-q', '-b', 'main')
        sh(other, 'config', 'user.email', 'a@b.c')
        sh(other, 'config', 'user.name', 'n')
        (other / 'mine.txt').write_text('mine\n')
        sh(other, 'add', '-A')
        sh(other, 'commit', '-q', '-m', 'mine')
        shutil.copy(str(self.target / '.git' / newhome.STATE), str(other / '.git' / newhome.STATE))  # a forged record
        (other / '.git' / newhome.MADE).write_text((self.target / '.git' / newhome.MADE).read_text())  # and its token
        ok, why = setupstops.matches(other, self.plan(folder=str(other)))
        self.assertFalse(ok)
        self.assertIn('not the copy of the plan', why)

    def test_one_extra_commit_or_one_changed_file_does_not_match(self):
        self.make()
        (self.target / 'extra.txt').write_text('x\n')
        sh(self.target, '-c', 'user.name=n', '-c', 'user.email=a@b.c', 'commit', '-q', '--allow-empty', '-m', 'empty')
        ok, why = setupstops.matches(self.target, self.plan())
        self.assertEqual((ok, 'more than the one commit' in why), (False, True))
        shutil.rmtree(str(self.target))
        self.make()
        (self.target / 'src' / 'app.py').write_text('print(2)\n')
        sh(self.target, 'add', '-A')
        sh(self.target, '-c', 'user.name=n', '-c', 'user.email=a@b.c', 'commit', '-q', '--amend', '-m', 'changed')
        ok, why = setupstops.matches(self.target, self.plan())
        self.assertEqual((ok, 'src/app.py' in why), (False, True))

    def test_another_plan_or_a_folder_inside_another_repository_does_not_match(self):
        self.make()
        self.assertFalse(setupstops.matches(self.target, self.plan(leave_out=[]))[0])  # records/ would have to be there
        self.assertFalse(setupstops.matches(self.target, self.plan(keep_workflows=['.github/workflows/ci.yml']))[0])
        self.assertFalse(setupstops.matches(self.target, self.plan(leave_out='records/'))[0])
        self.assertFalse(setupstops.matches(self.target, {'source': str(self.src)})[0])  # a plan with no commit
        (self.target / 'sub').mkdir()  # inside the kit's own copy, which is a repository that would match
        self.assertFalse(setupstops.matches(self.target / 'sub', self.plan())[0])

    def test_a_git_folder_that_hides_its_history_is_refused(self):
        self.make()
        git = self.target / '.git'
        sh(self.target, '-c', 'user.name=n', '-c', 'user.email=a@b.c', 'commit', '-q', '--allow-empty', '-m', 'second')
        first = sh(self.target, 'rev-list', '--max-parents=0', 'HEAD').strip()
        head = sh(self.target, 'rev-parse', 'HEAD').strip()
        for hide in ('grafts', 'shallow', 'replace'):
            if hide == 'grafts':
                (git / 'info').mkdir(exist_ok=True)
                (git / 'info' / 'grafts').write_text('%s\n' % head)  # the second commit now has no parent
            elif hide == 'shallow':
                (git / 'shallow').write_text('%s\n' % head)
            else:
                sh(self.target, 'replace', head, first)
            ok, why = setupstops.matches(self.target, self.plan())
            self.assertEqual((ok, 'hides what its history is' in why), (False, True), hide)
            for gone in (git / 'info' / 'grafts', git / 'shallow'):
                gone.unlink(missing_ok=True)
            sh(self.target, 'replace', '-d', head) if hide == 'replace' else None

    def test_a_token_file_with_other_content_is_not_a_copy_by_the_kit(self):
        steps_run = lambda: steps.run_steps(  # noqa: E731
            self.src, self.commit, self.target, ['records/'], hooks={'yes': lambda h, s: True}, out=self.said.append
        )
        Review.go(self, commands=[])
        (self.target / '.git' / newhome.MADE).write_text('someone else')
        with self.assertRaises(FactoryError) as c:
            steps_run()
        self.assertIn("not made by the kit's copy", str(c.exception))


class Keyed(Project):
    def test_the_stored_key_is_the_cores_one_definition_and_the_repository_is_part_of_it(self):
        from sfk import setupstops

        def run(**k):
            return steps.run_steps(
                self.src, self.commit, self.target, ['records/'], hooks={'yes': lambda h, s: True}, ask=lambda q: 'n',
                out=self.said.append, **k)  # fmt: skip

        got = run(repo='o/one')
        self.assertEqual(got['plan_key'], setupstops.plan_key(got['plan'])[1])
        self.assertEqual((got['plan']['folder'], got['plan']['repo']), (str(self.target.resolve()), 'o/one'))
        with self.assertRaises(FactoryError) as c:
            run(repo='o/two')
        self.assertIn('another plan', str(c.exception))


class Named(Project):
    def test_a_commit_that_is_not_a_full_id_is_refused_before_anything_else(self):
        called = []
        for name in ('HEAD', 'main', self.commit[:12], self.commit.upper(), '', None):
            with self.assertRaises(FactoryError) as c:
                steps.run_steps(self.src, name, self.target, hooks={'yes': lambda h, s: called.append(1) or True})
            self.assertIn('by its id', str(c.exception))
        self.assertEqual((called, self.leftovers()), ([], []))


if __name__ == '__main__':
    unittest.main()
