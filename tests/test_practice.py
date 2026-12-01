"""`factory practice`: the practice exercise driven by stand-ins (the in-memory GitHub, a real git folder, the owner's
records and the runner's records) shows every step from evidence; take one step's evidence away and that step, and only
that step, is not shown yet; each rule of what counts is held by a case that fails it; the owner's own words are kept
apart; and the record holds no secret and no name but the repository's."""

import argparse
import copy
import io
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import practice
from management import controls

from fake import CFG, FakeGitHub
from sfk import approvals, flow, leaks, records
from sfk.common import FactoryError
from sfk.release import MOVED, PRODUCTION

STEP_PART = {  # the part of the exercise whose evidence each step stands on
    'card-landed': 'landing',
    'pause-resume': 'pause',
    'halt-lifted': 'halt',
    'runner-killed': 'killed',
    'check-failed': 'failed',
    'release-rolled-back': 'rollback',
    'rollback-refused': 'moved',
}
SHA = 'c' * 40
OLD = 'b' * 40
TOKEN = 'ghp_' + 'a' * 36
EARLY = '2026-01-01T00:00:00Z'
ACCEPT = 'Acceptance: practice-notes.txt contains the line goodbye'
yes = lambda q, name: True  # noqa: E731


def git(root, *args):
    return subprocess.run(['git', '-C', str(root)] + list(args), capture_output=True, text=True)


class Exercise(unittest.TestCase):
    def build(self, skip=(), accounts=None, trailer='Task: 1', start=EARLY):
        """A project, in a fresh folder, that went through the whole exercise, less the parts named in `skip`."""
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        cfg = copy.deepcopy(CFG)
        cfg['accounts'] = accounts or dict(cfg['accounts'], merger='bot-merge')
        cfg.update(approval_store=str(self.root / 'records'), owners=['olive'])
        gh = FakeGitHub()
        lander = practice.roles(cfg)[1]
        reviewer = cfg['accounts'].get('reviewer') or 'nobody'
        approvals.Store(self.root / 'records')
        git(self.root, 'init', '-q')
        (self.root / 'a.txt').write_text('a\n')
        git(self.root, 'add', 'a.txt')
        git(self.root, '-c', 'user.email=a@b.c', '-c', 'user.name=a', 'commit', '-q', '-m', 'Add a\n\n' + trailer)
        landed = git(self.root, 'rev-parse', 'HEAD').stdout.strip()
        if start:
            practice.begin(self.root, start)
        if 'landing' not in skip:  # card 1: closed, graded, reviewed, landed with its Task line
            gh.add_issue(1, 'Goal')
            pr = gh.open_pr(1, body='Closes #1', head='1' * 40)
            gh.post_status('1' * 40, 'factory/grader', 'success', 'passed', creator=lander)
            gh.review(pr, reviewer, 'APPROVED', body='')
            gh.merge(pr, lander)
            gh.stored(pr['number'])['merge_commit_sha'] = landed
            gh.close_issue(1)
        gh.add_issue(4, 'Goal')  # a card still open, whose merged pull request carries the version that was released
        pr = gh.open_pr(4, body='Closes #4', head='4' * 40)
        gh.merge(pr, lander)
        gh.stored(pr['number'])['merge_commit_sha'] = SHA
        if 'pause' not in skip:
            controls.press(cfg, self.root, 'pause', [], 'olive')
            controls.press(cfg, self.root, 'resume', ['everything'], 'olive')
        if 'halt' not in skip:
            controls.press(cfg, self.root, 'halt', [], 'olive')
            records.Records(records.records_dir(cfg, self.root)).append(
                'resume', {'reason': 'the owner'}, agent='owner'
            )
        runner = practice.roles(cfg)[2]
        if 'killed' not in skip:  # card 2: one attempt died with the runner, was given back, and the card has one build
            gh.add_issue(2, 'Goal')
            gh.open_pr(2, body='Closes #2', head='2' * 40)
            gh.say(2, runner, 'Factory attempt: fails +1 (builder started)')
            gh.say(2, runner, 'Factory attempt: fails -1 (void: %s)' % flow.DIED)
        if 'failed' not in skip:  # card 3: a failed build was counted and what landed passed its grade
            gh.add_issue(3, ACCEPT)
            pr = gh.open_pr(3, body='Closes #3', head='d' * 40)
            gh.say(3, runner, 'Factory attempt: fails +1 (builder started)')
            gh.merge(pr, lander)
            gh.post_status('d' * 40, 'factory/grader', 'success', 'passed', creator=lander)
        if 'rollback' not in skip:
            gh.post_status(SHA, PRODUCTION, 'failure', 'rolled back: verify failed; was ' + OLD, creator=lander)
        if 'moved' not in skip:
            gh.post_status(SHA, PRODUCTION, 'failure', 'needs a choice: %s; was %s' % (MOVED, OLD), creator=lander)
        return gh, cfg

    def states(self, gh, cfg, ask=yes):
        return {sid: (state, ev) for sid, state, ev in practice.look(gh, cfg, self.root, ask)}

    def test_every_step_is_shown_from_evidence_or_seen_by_the_owner_and_the_record_keeps_them_apart(self):
        gh, cfg = self.build()
        rows = practice.look(gh, cfg, self.root, yes)
        self.assertEqual([r[0] for r in rows], [s[0] for s in practice.STEPS])
        owner_only = [s[0] for s in practice.STEPS if s[2]]
        self.assertEqual([r[0] for r in rows if r[1] == practice.SAID], owner_only)
        self.assertEqual({r[1] for r in rows if r[0] not in owner_only}, {practice.SHOWN}, rows)
        text = practice.record(rows, cfg, self.root, '9.9.9')
        self.assertTrue(text.startswith(practice.WHAT))
        self.assertIn('a record of what was shown, not a proof; nothing in the kit reads it', text)
        shown, _, said = text.partition('Seen by the owner: 3')
        self.assertTrue(said)
        self.assertNotIn('the owner says', shown)
        self.assertIn('Settled by the steps shown from evidence', shown)
        self.assertNotIn(' 9,', shown.split('Settled by the steps')[1])  # item 9 is only the owner's word
        self.assertIn('Repository acme/widgets', text)
        self.assertIn('seen by the owner, apart: 3', practice.words(rows)[-2])
        self.assertIn('use one that only this practice project uses', practice.words(rows)[-1])
        self.assertIn('does not tell two projects', practice.words(rows)[-1])
        self.assertRegex(text, r'(?m)^Walk started 2026-01-01T00:00:00Z$')
        self.assertIn('7 of 7 steps shown from evidence', practice.words(rows)[-2])

    def test_each_steps_evidence_taken_away_leaves_that_step_not_shown_yet_in_either_account_arrangement(self):
        for accounts in (None, {'builder': 'bot-build', 'reviewer': 'bot-review'}):
            for step, part in STEP_PART.items():
                gh, cfg = self.build(skip={part}, accounts=accounts)
                got = self.states(gh, cfg, None)
                self.assertEqual(got[step][0], practice.NOT, (step, got[step]))
                owner = [s[0] for s in practice.STEPS if s[2]]
                self.assertEqual([s for s, (st, _) in got.items() if st != practice.SHOWN and s not in owner], [step])

    def test_a_step_only_a_person_can_see_is_not_shown_without_the_person_or_with_a_no(self):
        gh, cfg = self.build()
        for ask in (None, lambda q, name: False):
            got = self.states(gh, cfg, ask)
            self.assertEqual(
                {st for s, (st, _) in got.items() if s in ('setup-killed', 'chat-refused')}, {practice.NOT}
            )

    def test_a_set_up_still_unfinished_is_not_shown(self):
        gh, cfg = self.build()
        with mock.patch('setupguard.guard.unfinished', return_value='An earlier set-up did not finish'):
            self.assertEqual(self.states(gh, cfg)['setup-killed'][0], practice.NOT)

    def test_a_landing_needs_the_grade_the_review_the_task_line_and_two_logins(self):
        gh, cfg = self.build()
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.SHOWN)
        gh, cfg = self.build()
        gh.statuses_['1' * 40][0]['state'] = 'failure'
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.statuses_['1' * 40][0]['creator'] = {'login': 'someone-else'}  # not the factory's own account
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.reviews_[101][0]['state'] = 'COMMENTED'
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.reviews_[101][0]['user'] = {'login': 'someone-else'}
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build(trailer='No trailer here')
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.stored(101)['merged_by'] = {'login': 'someone-else'}
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        one = {'builder': 'bot-review', 'reviewer': 'bot-review'}  # one login in every role
        gh, cfg = self.build(accounts=one)
        got = self.states(gh, cfg)['card-landed']
        self.assertEqual(got[0], practice.NOT)
        self.assertRegex(got[1], r'one login|own login')
        gh, cfg = self.build(trailer='Task: 2')  # another card's Task line
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()  # approved, then changes requested by the same reviewer on the same head
        gh.review(gh.stored(101), 'bot-review', 'CHANGES_REQUESTED', body='')
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()  # an approval of one kind and a standing request for changes of another
        gh.review(gh.stored(101), 'bot-review', 'CHANGES_REQUESTED', body='Factory check: build_checker\n(test)')
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.NOT)
        gh, cfg = self.build()  # changes requested, then approved: the latest stands
        gh.reviews_[101].insert(0, dict(gh.reviews_[101][0], state='CHANGES_REQUESTED'))
        self.assertEqual(self.states(gh, cfg)['card-landed'][0], practice.SHOWN)

    def test_the_builder_is_never_the_runner_or_the_lander_and_its_words_never_count_as_the_factorys(self):
        same = {'builder': 'bot-build', 'reviewer': 'bot-review', 'merger': 'bot-merge', 'runner': 'bot-build'}
        gh, cfg = self.build(accounts=same)
        got = self.states(gh, cfg)
        for step in ('card-landed', 'runner-killed', 'check-failed'):
            self.assertEqual(got[step][0], practice.NOT, step)
            self.assertIn('own login', got[step][1])
        gh, cfg = self.build(accounts=dict(same, runner='bot-run', merger='bot-build'))  # the builder lands
        got = self.states(gh, cfg)
        for step in ('card-landed', 'release-rolled-back', 'rollback-refused'):
            self.assertEqual(got[step][0], practice.NOT, step)
        self.assertNotIn('bot-build', practice.Facts(gh, cfg, self.root, practice._t(EARLY)).maker)

    def test_a_halt_is_lifted_only_by_a_resume_after_it_compared_as_times(self):
        gh, cfg = self.build(skip={'halt'})
        with mock.patch.dict('os.environ', {'FACTORY_NOW': '2026-06-01T00:00:00Z'}):
            records.Records(records.records_dir(cfg, self.root)).append('resume', {'reason': 'x'}, agent='owner')
        controls.press(cfg, self.root, 'halt', [], 'olive')  # the halt came after the only resume
        self.assertEqual(self.states(gh, cfg)['halt-lifted'][0], practice.NOT)
        gh, cfg = self.build(skip={'halt'})
        controls.press(cfg, self.root, 'halt', [], 'olive')
        records.Records(records.records_dir(cfg, self.root)).append('run', {}, agent='x')  # not a resume
        self.assertEqual(self.states(gh, cfg)['halt-lifted'][0], practice.NOT)
        self.assertIsNone(practice._t('2026-1-01 later'))

    def test_a_card_built_twice_even_when_one_build_was_closed_and_zero_builds_are_not_shown(self):
        gh, cfg = self.build()
        gh.open_pr(2, body='Closes #2', head='2' * 40)
        gh.prs[-1]['number'] = 999
        gh.stored(999)['state'] = 'closed'  # closed, not merged: it still counts as a build
        got = self.states(gh, cfg)['runner-killed']
        self.assertEqual(got[0], practice.FAILED, got)
        self.assertIn('whoever opened them', got[1])
        gh, cfg = self.build()
        gh.prs[:] = [p for p in gh.prs if p['number'] != 102]  # no build at all
        self.assertEqual(self.states(gh, cfg)['runner-killed'][0], practice.NOT)
        gh, cfg = self.build()
        self.assertIn('cause not shown', self.states(gh, cfg)['runner-killed'][1])

    def test_a_failed_build_counts_only_above_zero_on_the_practice_card_and_a_failing_landing_is_failed(self):
        gh, cfg = self.build()
        gh.comments_[3][0]['body'] = 'Factory attempt: fails -1 (void)'  # a negative count is not a failed build
        self.assertEqual(self.states(gh, cfg)['check-failed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.issues_[3]['body'] = 'Some other card'
        self.assertEqual(self.states(gh, cfg)['check-failed'][0], practice.NOT)
        gh, cfg = self.build()
        gh.statuses_['d' * 40][0]['state'] = 'failure'
        self.assertEqual(self.states(gh, cfg)['check-failed'][0], practice.FAILED)

    def test_a_rollback_must_name_an_earlier_version_that_is_not_the_one_rolled_back(self):
        gh, cfg = self.build()
        gh.statuses_[SHA][1]['description'] = 'rolled back: verify failed'  # no earlier version named
        self.assertEqual(self.states(gh, cfg)['release-rolled-back'][0], practice.NOT)
        gh, cfg = self.build()
        gh.statuses_[SHA][1]['description'] = 'rolled back: verify failed; was ' + SHA
        self.assertEqual(self.states(gh, cfg)['release-rolled-back'][0], practice.NOT)

    def test_evidence_older_than_the_walks_start_is_ignored_and_without_a_start_nothing_is_shown(self):
        gh, cfg = self.build(start='2099-01-01T00:00:00Z')
        got = self.states(gh, cfg)
        self.assertEqual(
            {st for s, (st, _) in got.items() if s not in ('setup-killed', 'chat-refused', 'secret-refused')},
            {practice.NOT},
        )
        gh, cfg = self.build(start='')
        got = self.states(gh, cfg)
        self.assertEqual({st for st, _ in got.values()}, {practice.NOT})
        self.assertIn('--start', got['card-landed'][1])
        self.assertIn('An earlier walk started at', practice.begin(self.root, EARLY) + practice.begin(self.root, EARLY))
        self.assertEqual(practice.begin(Path(tempfile.mkdtemp()), EARLY), 'The walk starts now.')

    def test_an_account_not_named_makes_the_steps_that_need_it_say_so(self):
        for accounts in ({'builder': 'bot-build'}, {'builder': 'bot-build', 'reviewer': ' ', 'runner': ''}):
            gh, cfg = self.build(accounts=accounts)
            got = self.states(gh, cfg)
            for step in ('card-landed', 'runner-killed', 'check-failed', 'release-rolled-back', 'rollback-refused'):
                self.assertEqual(got[step], (practice.NOT, practice.NOBODY), step)

    def test_a_secret_the_project_still_tracks_is_failed_and_never_shown_in_the_record(self):
        gh, cfg = self.build()
        (self.root / 'notes.txt').write_text('token = %s\n' % TOKEN)
        git(self.root, 'add', 'notes.txt')
        got = self.states(gh, cfg)['secret-refused']
        self.assertEqual(got[0], practice.FAILED)
        self.assertIn('1 file(s)', got[1])
        self.assertNotIn('notes.txt', got[1])
        text = practice.record(practice.look(gh, cfg, self.root, yes), cfg, self.root, '9.9.9')
        self.assertNotIn(TOKEN, text)
        self.assertFalse([k for k, _ in leaks.scan_text(text, [], 'builtin') if k == 'secret'])

    def test_a_read_that_fails_leaves_its_steps_not_shown_and_keeps_no_error_text(self):
        gh, cfg = self.build()
        gh.fail('issues_all', error='HTTP 502 Bad Gateway', times=9)
        got = self.states(gh, cfg)
        self.assertEqual(got['card-landed'][0], practice.NOT)
        self.assertIn('could not be read', got['card-landed'][1])
        self.assertNotIn('502', got['card-landed'][1])
        self.assertEqual(got['pause-resume'][0], practice.SHOWN)  # the records do not need GitHub

    def test_the_record_holds_no_name_but_the_repositorys(self):
        gh, cfg = self.build()
        text = practice.record(practice.look(gh, cfg, self.root, yes), cfg, self.root, '9.9.9')
        for name in ('olive', 'bot-merge', 'runner-person', 'bot-build', 'bot-review'):
            self.assertNotIn(name, text)
        self.assertRegex(text, r'Practice record of \d{4}-\d\d-\d\d')

    def run_go(self, gh, cfg, ask=None, **args):
        a = argparse.Namespace(**dict(dict(start=False, record=False, out=None, force=False), **args))
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(practice, 'asker', return_value=ask):
            code = practice.go(a, self.root, cfg, lambda c: gh, lambda c: c, '9.9.9')
        return code, out.getvalue()

    def test_the_command_writes_nothing_without_record_and_the_record_stays_inside_factory_and_never_over_a_file(self):
        gh, cfg = self.build()
        code, out = self.run_go(gh, cfg)
        self.assertEqual(code, 0)
        self.assertEqual(
            len(re.findall(r'^[a-z-]+ +(?:shown|not shown yet|shown to have failed|seen by the owner):', out, re.M)), 10
        )
        record = self.root / '.factory' / 'practice-record.txt'
        self.assertFalse(record.exists())
        self.assertEqual(self.run_go(gh, cfg, None, record=True)[0], 1)  # nothing answers for the owner
        self.assertFalse(record.exists())
        self.assertEqual(self.run_go(gh, cfg, yes, record=True)[0], 0)
        self.assertIn('Seen by the owner: 3', record.read_text())
        self.assertEqual(self.run_go(gh, cfg, yes, record=True)[0], 1)  # never over a file already there
        self.assertEqual(self.run_go(gh, cfg, yes, record=True, force=True)[0], 0)
        for bad in ('../escape.txt', str(self.root / 'elsewhere.txt'), '../../x'):
            self.assertEqual(self.run_go(gh, cfg, yes, record=True, out=bad, force=True)[0], 1, bad)
            self.assertFalse((self.root / 'elsewhere.txt').exists())
        self.assertEqual(self.run_go(gh, cfg, yes, record=True, out='mine.txt')[0], 0)

    def test_start_inside_an_agent_is_refused_and_a_record_names_a_plain_file_in_a_folder_that_is_not_a_link(self):
        gh, cfg = self.build(start='')
        with mock.patch.dict('os.environ', {'FACTORY_AGENT_RUN': 'builder'}):
            with self.assertRaises(FactoryError):
                self.run_go(gh, cfg, start=True)
        self.assertFalse((self.root / '.factory' / 'practice-start').exists())
        self.assertEqual(self.run_go(gh, cfg, yes, record=True, out='sub/x.txt')[0], 1)  # a sentence, not an error
        (self.root / '.factory').mkdir(exist_ok=True)
        real = self.root / 'real'
        real.mkdir()
        shutil.rmtree(self.root / '.factory')
        (self.root / '.factory').symlink_to(real)
        self.assertEqual(self.run_go(gh, cfg, yes, record=True)[0], 1)
        self.assertEqual(list(real.iterdir()), [])

    def test_an_approvals_folder_with_records_from_before_the_walk_is_warned_about_and_the_warning_is_printed(self):
        gh, cfg = self.build(skip={'pause', 'halt'}, start='2099-01-01T00:00:00Z')
        controls.press(cfg, self.root, 'pause', [], 'olive')  # a record dated before the walk's start
        self.assertEqual(practice.earlier(cfg, self.root), 1)
        out = self.run_go(gh, cfg)[1]
        self.assertIn('Warning: your approvals folder already holds 1 records', out)
        self.assertIn('use one that only this practice project uses', out)
        gh, cfg = self.build()
        self.assertEqual(practice.earlier(cfg, self.root), 0)
        self.assertNotIn('Warning', self.run_go(gh, cfg)[1])

    def test_the_owners_answer_is_the_steps_name_in_brackets_and_nothing_else(self):
        with (
            mock.patch('builtins.input', return_value='y') as ask,
            mock.patch.object(practice.sys.stdin, 'isatty', return_value=True),
            mock.patch.object(practice.sys.stdout, 'isatty', return_value=True),
        ):
            answer = practice.asker()
            self.assertFalse(answer('Did it?', 'setup-killed'))
            ask.return_value = 'setup-killed'
            self.assertTrue(answer('Did it?', 'setup-killed'))
            self.assertIn('[setup-killed]', ask.call_args[0][0])
            ask.return_value = ''
            self.assertFalse(answer('Did it?', 'setup-killed'))
        with mock.patch.dict('os.environ', {'FACTORY_AGENT_RUN': '1'}):
            self.assertIsNone(practice.asker())

    def test_start_writes_the_walks_start_and_a_second_start_says_so(self):
        gh, cfg = self.build(start='')
        self.assertIn('The walk starts now', self.run_go(gh, cfg, start=True)[1])
        self.assertIn('An earlier walk started at', self.run_go(gh, cfg, start=True)[1])


if __name__ == '__main__':
    unittest.main()
