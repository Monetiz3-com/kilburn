"""A repository that is not the usual shape: a personal repository's protection holds no push restrictions and set-up
says to invite collaborators, CODEOWNERS is written only from a verified login, and an empty repository is found first
and gets its first commit only on the owner's yes. Against the in-memory GitHub."""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

from onboarding import setup
from projectasks import personal
from test_protect import RepoGitHub, cfg

from helpers import sh
from sfk import mergejob, setupstops
from sfk.common import FactoryError


class Account(RepoGitHub):
    """The reads of the account and the repository the package makes."""

    repo = 'acme/widgets'
    owner_type, branches, collaborators = 'Organization', [{'name': 'main'}], []  # a name, or a name and its role
    me_can = {'push': True, 'admin': False}  # what the signed-in account may do here

    def api(self, path, method='GET', body=None, paginate=False, ok404=False):
        tail = path.split(self.repo, 1)[1]
        if tail.startswith('/collaborators'):
            rows = [
                {'login': c, 'permissions': {'push': True}} if isinstance(c, str) else c for c in self.collaborators
            ]
            return rows if paginate else rows[:30]  # GitHub's first page holds thirty
        return {
            '': {'owner': {'type': self.owner_type}, 'permissions': self.me_can},
            '/branches?per_page=1': self.branches,
        }[tail]


def job(**kw):
    c = cfg(merge_mode='job', **kw)
    c['accounts']['merger'] = 'merge-bot'
    return c


class Personal(unittest.TestCase):
    def test_a_personal_repositorys_protection_names_nobody_who_may_push(self):
        self.assertEqual(mergejob.protection(job())['restrictions']['users'], ['merge-bot'])
        self.assertIsNone(mergejob.protection(job(personal_repo=True))['restrictions'])
        gh = Account(login='merge-bot')
        gh.collaborators = ['the-owner']  # the owner has write access: protect names no one GitHub does not vouch for
        setup.protect(job(personal_repo=True), apply=True, out=lambda *_: None, gh=gh)
        self.assertIsNone(gh.protection('main')['restrictions'])  # what GitHub would have refused is not sent

    def test_doctor_does_not_ask_for_a_restriction_that_cannot_be_made(self):
        gh = Account(login='merge-bot')
        gh.collaborators = ['the-owner']  # the owner has write access: protect names no one GitHub does not vouch for
        setup.protect(job(personal_repo=True), apply=True, out=lambda *_: None, gh=gh)
        bad = mergejob.protection_problems(gh.protection('main'), job(personal_repo=True))
        self.assertEqual([b for b in bad if 'merge' in b], [])
        bad = mergejob.protection_problems(gh.protection('main'), job())
        self.assertIn('merging is not restricted to the merge account', bad)

    def test_the_repository_is_read_as_personal_and_the_closing_step_says_to_invite_collaborators(self):
        gh = Account()
        gh.owner_type = 'User'
        self.assertEqual(personal.shape_question(gh)[0], True)
        self.assertIn('invite', personal.closing_step({'personal_repo': True}))
        self.assertIn('collaborators', personal.closing_step({'personal_repo': True}))
        self.assertEqual(personal.closing_step({}), '')
        self.assertFalse(personal.shape_question(Account())[0])


class TheOwnersFile(unittest.TestCase):
    def test_a_stranger_or_an_email_is_not_written_and_is_warned_about(self):
        gh = Account(login='real-owner')
        gh.collaborators = ['teammate', {'login': 'reader', 'permissions': {'pull': True, 'push': False}}]
        c = cfg(owners=['Real-Owner', 'teammate', 'reader', 'a-stranger', 'me' + chr(64) + 'example.test'])
        kept, said = personal.codeowners_owners(gh, c)
        self.assertEqual(kept, ['Real-Owner', 'teammate'])
        self.assertIn('a-stranger', said)
        self.assertIn('reader', said)  # a read-only collaborator is not an owner
        self.assertIn('are not accounts', said)  # several names: said in the plural
        self.assertNotIn('a-stranger, reader is', said)
        text = setup.codeowners(dict(c, owners=kept))
        self.assertIn('@Real-Owner', text)
        self.assertNotIn('a-stranger', text)
        self.assertEqual(personal.codeowners_owners(gh, cfg(owners=['real-owner']))[1], '')

    def test_the_signed_in_account_is_kept_only_with_write_access(self):
        gh = Account(login='read-only-me')
        gh.me_can = {'push': False, 'pull': True}
        kept, said = personal.codeowners_owners(gh, cfg(owners=['read-only-me']))
        self.assertEqual(kept, [])
        self.assertIn('write access', said)

    def test_every_page_of_collaborators_is_read_and_an_unreadable_list_is_said_as_such(self):
        gh = Account(login='someone-else')
        gh.collaborators = ['person%d' % i for i in range(30)] + ['late-owner']  # the thirty-first
        kept, said = personal.codeowners_owners(gh, cfg(owners=['late-owner']))
        self.assertEqual((kept, said), (['late-owner'], ''))
        gh.api = mock.Mock(side_effect=FactoryError('HTTP 403'))
        kept, said = personal.codeowners_owners(gh, cfg(owners=['late-owner']))
        self.assertEqual(kept, [])
        self.assertIn('could not read who has write access', said)  # not "a stranger"
        self.assertNotIn('not an account I can vouch for', said)

    def test_a_signed_in_account_that_cannot_be_read_does_not_crash_and_vouches_for_nobody(self):
        gh = Account()
        gh.login = mock.Mock(return_value=None)
        kept, said = personal.codeowners_owners(gh, cfg(owners=['someone']))
        self.assertEqual(kept, [])
        self.assertIn('someone', said)
        gh.login = mock.Mock(side_effect=FactoryError('no token'))
        self.assertEqual(personal.codeowners_owners(gh, cfg(owners=['someone']))[0], [])

    def test_removal_proof_the_unfiltered_names_would_reach_the_file(self):
        c = cfg(owners=['a-stranger'])
        self.assertIn('@a-stranger', setup.codeowners(c))  # what set-up wrote before: the typed name as it was
        with mock.patch.object(setupstops, 'codeowners_login', lambda typed, verified: (typed, [])):
            kept, said = personal.codeowners_owners(Account(), c)
        self.assertEqual((kept, said), (['a-stranger'], ''))


class AnEmptyRepository(unittest.TestCase):
    def test_it_is_found_and_the_offer_is_made_only_for_it(self):
        gh = Account()
        self.assertEqual(personal.first_commit_question(gh, cfg()), '')
        gh.branches = []
        self.assertIn('no commit yet', personal.first_commit_question(gh, cfg()))
        self.assertIn('Nothing is committed until you type its name', personal.first_commit_question(gh, cfg()))

    def clones(self):
        """An empty origin, and a clone of it that already holds the owner's own commit (the review's repro)."""
        tmp = Path(tempfile.mkdtemp())
        sh('git', 'init', '-q', '--bare', str(tmp / 'origin.git'))
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(tmp / 'work'))
        who = (('user.name', 'Tester'), ('user.email', 'tester' + chr(64) + 'example.test'))
        for k, v in who:
            sh('git', '-C', str(tmp / 'work'), 'config', k, v)
        (tmp / 'work' / 'mine.txt').write_text("the owner's own work\n")
        sh('git', '-C', str(tmp / 'work'), 'add', '-A')
        sh('git', '-C', str(tmp / 'work'), 'commit', '-q', '-m', 'my own local work')
        return tmp, str(tmp / 'work')

    def remote(self, tmp, *args):
        return subprocess.run(
            ['git', '-C', str(tmp / 'origin.git'), *args], capture_output=True, text=True
        ).stdout.strip()

    def typed(self, word):
        tty = mock.Mock(isatty=lambda: True)
        return mock.patch('sys.stdin', tty), mock.patch('builtins.input', lambda _: word)

    def test_nothing_is_committed_without_the_owners_typed_name_whatever_the_caller_passes(self):
        tmp, work = self.clones()
        with self.assertRaises(TypeError):
            personal.first_commit(work, 'main', True)  # there is no yes to pass
        checks = real_owner_checks()  # the real terminal and typed-name check, put back for this test
        checks.__enter__()
        self.addCleanup(checks.__exit__, None, None, None)
        with mock.patch('sys.stdin', mock.Mock(isatty=lambda: False)), self.assertRaises(FactoryError):  # a chat
            personal.first_commit(work, 'main')
        stdin, typed = self.typed('yes')
        with stdin, typed, self.assertRaises(FactoryError):  # a terminal, and the wrong word
            personal.first_commit(work, 'main')
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': '1'}), self.typed('first commit')[0]:
            with self.assertRaises(FactoryError):
                personal.first_commit(work, 'main')
        self.assertEqual(self.remote(tmp, 'rev-list', '--all', '--count'), '0')

    def test_only_one_empty_commit_is_sent_never_the_owners_own_commits(self):
        tmp, work = self.clones()
        mine = subprocess.run(['git', '-C', work, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        checks = real_owner_checks()
        checks.__enter__()
        self.addCleanup(checks.__exit__, None, None, None)
        stdin, typed = self.typed('first commit')
        with stdin, typed:
            after = personal.first_commit(work, 'main')
        self.assertIn('Your own commits were not sent', after)
        self.assertEqual(self.remote(tmp, 'rev-list', '--all', '--count'), '1')  # one commit, and it is not theirs
        sent = self.remote(tmp, 'rev-parse', 'main')
        self.assertNotEqual(sent, mine)
        self.assertEqual(self.remote(tmp, 'ls-tree', '-r', sent), '')  # on the empty tree: no file went with it
        self.assertEqual(
            subprocess.run(['git', '-C', work, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
            mine,
        )

    def follow(self, which):
        """The owner's clone after the first commit, and the sentence's `which`th command run as the owner would."""
        tmp, work = self.clones()
        checks = real_owner_checks()
        checks.__enter__()
        self.addCleanup(checks.__exit__, None, None, None)
        mine = subprocess.run(['git', '-C', work, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        stdin, typed = self.typed('first commit')
        with stdin, typed:
            after = personal.first_commit(work, 'main')
        commands = re.findall(r'`([^`]+)`', after)
        self.assertEqual(len(commands), 2, after)
        done = subprocess.run(commands[which], shell=True, cwd=work, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return tmp, work, mine, after

    def test_following_the_first_command_puts_the_owners_commits_on_top_and_says_it_rewrites_them(self):
        tmp, work, mine, after = self.follow(0)
        self.assertIn('rewrites them: new ids', after)
        log = self.remote(tmp, 'log', '--format=%s', 'main')
        self.assertIn('my own local work', log)  # the owner's commit is on the remote's branch
        self.assertIn('First commit', log)  # on top of the first commit, which stays the root
        self.assertEqual(self.remote(tmp, 'show', 'main:mine.txt'), "the owner's own work")
        self.assertNotEqual(self.remote(tmp, 'rev-parse', 'main'), mine)  # the ids are new

    def test_following_the_other_command_keeps_the_owners_commits_exactly_as_they_are(self):
        tmp, work, mine, after = self.follow(1)
        self.assertIn('exactly as they are', after)
        self.assertEqual(self.remote(tmp, 'rev-list', '--all', '--count'), '3')  # first commit, theirs, the merge
        self.assertEqual(
            subprocess.run(
                ['git', '-C', str(tmp / 'origin.git'), 'merge-base', '--is-ancestor', mine, 'main']
            ).returncode,
            0,
        )
        self.assertEqual(self.remote(tmp, 'show', 'main:mine.txt'), "the owner's own work")

    def test_a_folder_with_no_commit_of_its_own_is_told_to_pull_not_to_rebase(self):
        tmp = Path(tempfile.mkdtemp())
        sh('git', 'init', '-q', '--bare', str(tmp / 'origin.git'))
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(tmp / 'work'))
        for k, v in (('user.name', 'Tester'), ('user.email', 'tester' + chr(64) + 'example.test')):
            sh('git', '-C', str(tmp / 'work'), 'config', k, v)
        checks = real_owner_checks()
        checks.__enter__()
        self.addCleanup(checks.__exit__, None, None, None)
        stdin, typed = self.typed('first commit')
        with stdin, typed:
            after = personal.first_commit(str(tmp / 'work'), 'main')
        self.assertIn('You have no commits of your own yet', after)
        self.assertNotIn('rebase', after)
        done = subprocess.run(
            re.findall(r'`([^`]+)`', after)[0], shell=True, cwd=tmp / 'work', capture_output=True, text=True
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('First commit', self.remote(tmp, 'log', '--format=%s', 'main'))

    def test_each_refusal_is_a_sentence_and_the_remote_is_asked_again_after_the_typed_name(self):
        checks = real_owner_checks()
        checks.__enter__()
        self.addCleanup(checks.__exit__, None, None, None)
        tmp, work = self.clones()
        sh('git', '-C', work, 'remote', 'remove', 'origin')
        stdin, typed = self.typed('first commit')
        with stdin, typed, self.assertRaises(FactoryError) as e:
            personal.first_commit(work, 'main')
        self.assertIn('no remote called origin', str(e.exception))
        tmp, work = self.clones()
        sh('git', '-C', work, 'remote', 'set-url', 'origin', str(tmp / 'nowhere.git'))
        with stdin, typed, self.assertRaises(FactoryError) as e:
            personal.first_commit(work, 'main')
        self.assertIn('could not ask the remote', str(e.exception))
        tmp, work = self.clones()
        other = tmp / 'other'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(other))
        for k, v in (('user.name', 'Other'), ('user.email', 'other' + chr(64) + 'example.test')):
            sh('git', '-C', str(other), 'config', k, v)
        sh('git', '-C', str(other), 'commit', '-q', '--allow-empty', '-m', 'typed meanwhile')

        def typing(prompt):  # the branch appears while the owner is typing
            sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:refs/heads/trunk')
            return 'first commit'

        with mock.patch('sys.stdin', mock.Mock(isatty=lambda: True)), mock.patch('builtins.input', typing):
            with self.assertRaises(FactoryError) as e:
                personal.first_commit(work, 'main')
        self.assertIn('not empty', str(e.exception))
        self.assertEqual(self.remote(tmp, 'rev-list', '--all', '--count'), '1')  # only theirs
        tmp, work = self.clones()
        hook = tmp / 'origin.git' / 'hooks' / 'pre-receive'
        hook.write_text('#!/bin/sh\necho refused by a rule >&2\nexit 1\n')
        hook.chmod(0o755)
        with stdin, typed, self.assertRaises(FactoryError) as e:
            personal.first_commit(work, 'main')
        self.assertIn('did not accept the first commit', str(e.exception))
        self.assertNotIn('error: failed to push', str(e.exception).split('(')[0])  # a sentence, not git's own words

    def test_it_is_refused_when_the_remote_is_no_longer_empty(self):
        tmp, work = self.clones()
        other = tmp / 'other'
        sh('git', 'clone', '-q', str(tmp / 'origin.git'), str(other))
        for k, v in (('user.name', 'Other'), ('user.email', 'other' + chr(64) + 'example.test')):
            sh('git', '-C', str(other), 'config', k, v)
        sh('git', '-C', str(other), 'commit', '-q', '--allow-empty', '-m', 'someone was first')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:refs/heads/trunk')
        stdin, typed = self.typed('first commit')
        with stdin, typed, self.assertRaises(FactoryError) as e:
            personal.first_commit(work, 'main')
        self.assertIn('not empty', str(e.exception))
        self.assertEqual(self.remote(tmp, 'rev-list', '--all', '--count'), '1')  # only theirs

    def test_the_question_says_what_stays_local(self):
        gh = Account()
        gh.branches = []
        self.assertIn('Your own commits here are not sent', personal.first_commit_question(gh, cfg()))


if __name__ == '__main__':
    unittest.main()
