"""The owner's typed "no, nothing goes live here" can be kept in the first set-up, when main holds no settings yet,
and is still checked: it is bound to the files as they are, and voided by a change of them. Through set-up with the
real checks of who may say it and where the records are read (nothing replaced but the terminal the owner types at)."""

import json
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import wizard
from test_chat_words_in_setup import FILE, Setup

from helpers import sh
from sfk import approvals, setupstops
from sfk.common import FactoryError


class TheFirstSetUpKeepsTheNo(Setup):
    def first(self):
        self.deploy_workflow()
        with _paths.real_owner_checks(from_main=True), mock.patch('sfk.common.owner_asks'):  # the typing, not the rest
            self.by_hand([('When a change', 'no'), ('reach a cloud', 'no'), ('Write it', 'y'), ('Send the', 'n')])

    def test_a_practice_project_with_a_deploy_file_and_no_settings_on_main_is_set_up_with_the_owners_no(self):
        self.first()
        said = self.said()
        self.assertNotIn('approval_store is not set', said)
        self.assertNotIn('I keep your answer as "not sure"', said)
        self.assertIn('Your words that nothing goes live here are recorded.', said)
        self.assertEqual(self.written()['deploy_goes_live'], 'no')
        self.assertEqual(self.written()['mode'], 'practice')

    def land(self, cfg):
        """The settings land on main: committed and pushed, and fetched as the machine reads them."""
        path = self.root / '.factory' / 'config.json'
        path.write_text(json.dumps(cfg))
        sh('git', 'add', '-f', '.factory/config.json', cwd=self.root)
        sh('git', 'commit', '-qm', 'the settings land', cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'HEAD', cwd=self.root)
        sh('git', 'fetch', '-q', 'origin', cwd=self.root)

    def test_the_no_is_the_one_typed_in_the_run_and_no_other_command_believes_it_before_the_landing(self):
        from freshstart import repo

        self.first()
        cfg = self.written()
        with _paths.real_owner_checks(from_main=True):
            store = (self.root / cfg['approval_store']).resolve()
            for f in store.glob('**/*.json'):  # nothing on disk is what the run relies on
                f.unlink()
            self.assertTrue(setupstops.deploy_no_recorded(cfg, self.root))  # held in memory, typed in this run
            approvals.FIRST.clear()  # another command, another process: nothing is held
            self.assertFalse(setupstops.deploy_no_recorded(cfg, self.root))
            found = setupstops.deploy_unproven(cfg, self.root)
            self.assertTrue(found)  # doctor, the gate and the page keep counting it as yes
            self.assertIn('takes effect when its settings are on main', repo.no_needs(found))

    def test_after_the_landing_the_record_is_read_and_holds_and_a_changed_file_voids_it(self):
        self.first()
        cfg = self.written()
        approvals.FIRST.clear()  # a later command
        self.land(cfg)
        with _paths.real_owner_checks(from_main=True):
            self.assertTrue(setupstops.deploy_no_recorded(cfg, self.root))  # read from the store main names
            (self.root / '.github' / 'workflows' / 'ship.yml').write_text('name: ship\non: push\njobs: {}\n# changed\n')
            sh('git', 'commit', '-qam', 'a changed workflow', cwd=self.root)
            sh('git', 'push', '-q', 'origin', 'HEAD', cwd=self.root)
            sh('git', 'fetch', '-q', 'origin', cwd=self.root)
            self.assertFalse(setupstops.deploy_no_recorded(cfg, self.root))  # a changed file voids the owner's word

    def test_a_branchs_own_store_is_still_never_trusted(self):
        from sfk import approvals

        approvals.FIRST.clear()
        with _paths.real_owner_checks(from_main=True):
            self.assertEqual(approvals.trusted(self.root, {'approval_store': '/elsewhere/store'})['approval_store'], '')


class TheAccountsTheFileNames(Setup):
    def test_three_accounts_in_the_answers_file_are_counted_in_the_opening_words(self):
        said = []
        try:
            wizard.run(self.root, out=said.append, answers=dict(FILE, project='existing'), env={}, file=True)
        except FactoryError:
            pass  # the owner's own words are asked at a terminal; the opening has been said by then
        text = '\n'.join(said)
        self.assertNotIn('you have 0', text)
        self.assertNotIn('Practice mode needs two GitHub accounts at least', text)  # builder, reviewer, lander, runner

    def test_a_file_with_one_account_still_says_so(self):
        said = []
        try:
            wizard.run(
                self.root, out=said.append, answers={'project': 'existing', 'builder': 'solo'}, env={}, file=True
            )
        except FactoryError:
            pass
        self.assertIn('you have 1', '\n'.join(said))


class TheStopsComeFirst(Setup):
    def test_practice_with_a_deploy_file_and_a_typed_yes_is_refused_before_the_questions_that_follow(self):
        self.deploy_workflow()
        with self.assertRaises(FactoryError) as caught:
            self.by_hand(
                [('practice or real', 'practice'), ('When a change', 'yes')]
            )  # the owner types the yes the scan names
        self.assertIn('practice mode has no sandbox', str(caught.exception))
        late = [q for q in self.asked if q.startswith(('\nWrite', 'Send the')) or 'could not find how' in q]
        self.assertEqual(late, [])  # none of the later questions was asked

    def test_an_answers_file_refused_for_an_answer_the_owner_can_correct_says_which_to_give_again(self):
        self.deploy_workflow()
        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root,
                ask=lambda p='': 'practice' if 'practice or real' in p else 'yes' if 'When a change' in p else '',
                out=self.lines.append,
                answers=dict(FILE, project='existing'),
                file=True,
                env={},
            )
        text = str(caught.exception)
        self.assertIn('practice mode has no sandbox', text)
        self.assertIn('Nothing was written, so the answers file is kept', text)
        self.assertIn('correct the one this refusal is about', text)

    def test_real_work_under_the_owners_own_login_is_refused_before_the_questions_that_follow(self):
        replies = {
            'practice or real': 'real',
            'this computer': 'this computer',
            'I understand this has not run': 'yes',
            'When a change': 'no',
        }

        def ask(prompt=''):
            self.asked.append(prompt)
            return next((v for k, v in replies.items() if k in prompt), '')

        with self.assertRaises(FactoryError) as caught:
            wizard.run(
                self.root,
                ask=ask,
                out=self.lines.append,
                answers=dict(FILE, project='existing', merger='acme-runner', runner='acme-runner'),
                file=True,
                env={},
            )
        self.assertIn('real work needs its own landing account', str(caught.exception))
        # the owner's typed answers that follow the mode (the table, Write it) were never asked
        self.assertEqual([q for q in self.asked if q.startswith(('Is this table right', '\nWrite', 'Send the'))], [])


if __name__ == '__main__':
    unittest.main()


class TheOwnersFileNamesSomebodyOrIsNotOpened(unittest.TestCase):
    def go(self, **kw):
        from onboarding import setup
        from test_protect import RepoGitHub, cfg

        gh = RepoGitHub()
        for k, v in kw.pop('double', {}).items():
            setattr(gh, k, v)
        return gh, cfg(**kw), setup

    def nothing_written(self, gh):
        self.assertEqual((gh.files, gh.prot, gh.branches, gh.prs, gh.main_writes), ({}, None, {}, [], []))

    def test_when_github_does_not_say_who_has_write_access_nothing_is_written_or_opened(self):
        gh, c, setup = self.go(double={'unreadable': True})
        with self.assertRaises(FactoryError) as caught:
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.assertIn('I could not read who has write access to the repository', str(caught.exception))
        self.assertIn('nothing was changed', str(caught.exception))
        self.nothing_written(gh)

    def test_when_every_typed_owner_is_a_stranger_nothing_is_written_and_it_says_which_and_what_to_do(self):
        gh, c, setup = self.go(double={'writers': ('somebody-else',)})
        with self.assertRaises(FactoryError) as caught:
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        text = str(caught.exception)
        self.assertIn('the-owner is not an account I can vouch for', text)  # which name, and why
        self.assertIn('or give that account write access', text)  # what to do, and the words agree with one name
        self.assertIn('nothing was changed', text)
        self.nothing_written(gh)  # no protection that wants an owners' review, no owners file
        with self.assertRaises(FactoryError):  # a second run is the same refusal, not a second exit 0
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.nothing_written(gh)

    def test_two_strangers_are_said_in_the_plural(self):
        gh, c, setup = self.go(owners=['a-stranger', 'b-stranger'], double={'writers': ('somebody-else',)})
        with self.assertRaises(FactoryError) as caught:
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        text = str(caught.exception)
        self.assertIn('a-stranger, b-stranger are not accounts I can vouch for', text)
        self.assertIn('not written from them', text)
        self.assertIn('or give those accounts write access', text)

    def test_owners_that_is_one_piece_of_text_is_refused_plainly_and_not_read_letter_by_letter(self):
        from reporting import pagesays

        gh, c, setup = self.go(owners='the-owner')
        with self.assertRaises(FactoryError) as caught:
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.assertIn('owners must be a list of GitHub names', str(caught.exception))
        self.assertNotIn(' t,', str(caught.exception))  # no single letter was taken for a name
        self.nothing_written(gh)
        self.assertIn('owners must be a list of GitHub names', ' '.join(pagesays.owners_note(gh, c)))

    def test_looking_only_still_says_the_name_is_not_vouched_for(self):
        gh, c, setup = self.go(double={'writers': ('somebody-else',)})
        lines = []
        setup.protect(c, apply=False, out=lines.append, gh=gh)
        self.assertTrue(any('is not an account I can vouch for' in x for x in lines), lines)
        self.nothing_written(gh)

    def test_when_the_reading_of_who_has_access_raises_no_typed_owner_is_taken_as_vouched(self):
        from unittest import mock

        from projectasks import personal

        gh, c, setup = self.go()
        with mock.patch.object(personal, 'codeowners_owners', side_effect=FactoryError('HTTP 500')):
            with self.assertRaises(FactoryError) as caught:
                setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.assertIn('I could not read who has write access to the repository', str(caught.exception))
        self.nothing_written(gh)

    def test_one_stranger_among_two_owners_is_named_where_protect_and_the_page_say_what_was_left_out(self):
        from reporting import pagesays

        gh, c, setup = self.go(owners=['the-owner', 'a-stranger'])
        lines = []
        setup.protect(c, apply=True, out=lines.append, gh=gh)
        said = '\n'.join(lines)
        self.assertIn('a-stranger is not an account I can vouch for', said)  # who, and what was left out
        self.assertIn('CODEOWNERS is not written from it', said)
        self.assertIsNotNone(gh.prot)  # protection is written
        text = gh.files.get(setup.CODEOWNERS, '') + ' '.join(map(str, gh.branches.values()))
        self.assertIn('the-owner', text)
        self.assertNotIn('a-stranger', text)  # the owners file names only the one GitHub vouches for
        page = pagesays.owners_note(gh, c)
        self.assertEqual(len(page), 1, page)
        self.assertIn('a-stranger is not an account I can vouch for', page[0])
        self.assertEqual(pagesays.owners_note(gh, dict(c, owners=['the-owner'])), [])  # all vouched for: no line

    def test_when_the_owners_are_vouched_for_it_goes_on(self):
        gh, c, setup = self.go()
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.assertIn('the-owner', gh.files.get(setup.CODEOWNERS, '') + ' '.join(map(str, gh.branches.values())))


class TheOwnersFilePullRequestIsKnown(unittest.TestCase):
    def test_the_loop_says_the_pull_request_protect_opened_is_the_factorys_and_the_owners_to_merge(self):
        from protection.proposed import PROPOSAL, not_run_words

        self.assertIn('owners file that `protect` proposed', not_run_words({'head': {'ref': PROPOSAL}}))
        self.assertEqual(not_run_words({'head': {'ref': 'someones/branch'}}), 'not created by the factory')

    def test_the_merge_job_prints_that_line_for_it(self):
        from protection.proposed import PROPOSAL

        from fake import CFG, FakeGitHub
        from sfk import mergejob

        gh = FakeGitHub()
        pr = {'number': 3, 'head': {'ref': PROPOSAL, 'sha': 'a' * 40}, 'base': {'ref': 'main'}, 'user': {'login': 'x'}}
        said = mergejob.process(gh, dict(CFG), '.', pr)
        self.assertEqual(
            said, '#3 not run: it is the owners file that `protect` proposed: merge it yourself, the loop does not'
        )

    def test_doctor_after_protect_says_to_merge_the_pull_request_and_not_to_run_protect_again(self):
        from onboarding import setup
        from test_protect import RepoGitHub, cfg

        gh, c = RepoGitHub(), cfg()
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)  # opens the pull request, not yet merged
        lines = []
        with mock.patch.object(setup, 'GitHub', lambda *a, **k: gh):
            setup.merge_checks(c, lines.append, gh=gh)
        text = '\n'.join(lines)
        self.assertRegex(text, r'Merge pull request #\d+, which protect opened')
        self.assertNotIn('Run protect to write it', text)
