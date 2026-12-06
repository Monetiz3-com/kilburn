"""Set-up, adopt and doctor speak plainly: no label in brackets, no `later` for a level, no jargon of the build, no
tool's own text in a message, and a gate that was not run is said. Each through the real entry, with the stand-in `gh`
that is never signed in (tests/_paths.py)."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_owner_messages import assert_plain, problems
from unfit import unfit

from fake import CFG
from sfk import github
from sfk.common import FactoryError


def build_words(text):
    return [why for why in unfit(text) if why == 'a word of the build']


class DoctorSaysItInWords(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        (self.root / '.factory').mkdir()  # a project the factory is set up in
        p = mock.patch.dict(
            os.environ, {'FACTORY_BUILDER_TOKEN': 'b1', 'FACTORY_REVIEWER_TOKEN': 'r1', 'FACTORY_ROOT': str(self.root)}
        )
        p.start()
        self.addCleanup(p.stop)

    def lines(self, cfg=None):
        lines = []
        setup.doctor(cfg or copy.deepcopy(CFG), out=lines.append)
        return lines

    def test_a_failed_github_call_never_shows_the_text_the_tool_printed(self):
        lines = self.lines()
        said = '\n'.join(lines)
        self.assertNotIn('tests never use', said)
        self.assertNotIn('gh api', said)
        token = [m for m in problems(lines) if m.startswith('The token for the')]
        self.assertTrue(token, lines)
        assert_plain(self, token)
        self.assertNotIn('does not work: it', '\n'.join(token))

    def test_a_missing_token_is_a_sentence_not_a_variable_name_run_into_one(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop('FACTORY_REVIEWER_TOKEN', None)
            with self.assertRaises(FactoryError) as e:
                github.GitHub('acme/widgets', 'FACTORY_REVIEWER_TOKEN').api('user')
        self.assertTrue(str(e.exception).startswith('No token is stored for this role'), str(e.exception))
        assert_plain(self, [str(e.exception)])

    def test_a_card_that_does_not_exist_is_still_an_answer_the_merge_job_reads_not_a_failure(self):
        from helpers import fake_bin
        from sfk import mergejob

        bins = fake_bin(self.root, 'gh', 'echo "gh: Not Found (HTTP 404)" >&2; exit 1')
        with mock.patch.dict(os.environ, {'PATH': bins + ':' + os.environ['PATH']}):
            gh = github.GitHub('acme/widgets', None)
            self.assertEqual(mergejob.voided_on_card(gh, {'accounts': {'runner': 'r'}}, '7'), set())
            with self.assertRaises(FactoryError) as e:  # and the message is still three sentences without the status
                gh.comments(7)
        self.assertNotIn('404', str(e.exception))
        self.assertTrue(e.exception.missing)

    def test_the_tools_own_text_is_kept_for_a_person_who_looks_but_never_said(self):
        for raw, word in (
            ('gh: not signed in (anything the tool prints)', 'did not accept the sign-in'),
            ('HTTP 404: Not Found', 'no such item'),
            ('something odd the tool said', 'could not be used'),
        ):
            e = github.refused(raw)
            self.assertIn(word, str(e))
            self.assertNotIn(raw, str(e))
            self.assertEqual(e.detail, raw)
            self.assertIn(raw, (self.root / '.factory' / 'runs' / 'github-errors.log').read_text())  # the log has it

    def test_no_line_doctor_prints_uses_a_word_of_the_build(self):
        lines = self.lines()
        lines += self.lines(dict(copy.deepcopy(CFG), relay=True))
        self.assertTrue(any('check of each action' in x for x in lines), lines)  # the guard line is there, in words
        self.assertEqual([x for x in lines if build_words(x)], [])
        self.assertTrue(any(x.startswith('info    Agents keep their GitHub token') for x in lines), lines)

    def test_the_practice_note_is_one_short_sentence_and_the_one_the_page_holds(self):
        out = []
        setup.mode_lines(dict(copy.deepcopy(CFG), mode='practice'), out.append)
        self.assertEqual(len(out), 1)
        # 440, not 420: the sentence the page holds (approvals.PRACTICE_LINE) says what is tested and what is not yet
        # run for real, and a note longer than this stops being one short sentence an owner reads through.
        self.assertLess(len(out[0]), 440, out)

    def test_the_practice_summary_of_set_up_stays_short_enough_to_read(self):
        from sfk import approvals

        self.assertLess(len(approvals.PRACTICE_SUMMARY), 520, len(approvals.PRACTICE_SUMMARY))
        self.assertTrue(approvals.PRACTICE_SUMMARY.startswith(approvals.PRACTICE_LINE))

    def test_the_oracle_refuses_the_old_wording(self):
        for text in (
            'info    credential relay: off. An agent holds its own token',
            'ok      primary runtime: codex (kit pre-tool hook: installed, not yet seen working)',
            'later   The token for the builder account does not work [one of the steps above, not done yet]',
            'gh: not signed in (the tests never use a sign-in)',
            'isolation: none (agents run as you)',
        ):
            self.assertTrue(build_words(text), text)
        self.assertEqual(build_words('The relay is on: agents hold no GitHub token (relay: true).'), [])


class AdoptSaysWhenNoTestsWereRun(unittest.TestCase):
    def test_a_project_with_no_test_command_is_told_so_in_three_sentences(self):
        import test_w14_adopt
        from adoption import adopt

        self.addCleanup(mock.patch.stopall)
        p = test_w14_adopt.project({'test_cmd': ''})
        lines = []
        adopt.run(p.root, p.cfg(), p.gh, out=lines.append)
        said = [x for x in lines if x.startswith('adopt: No command that runs the tests is set')]
        self.assertEqual(len(said), 1, lines)
        assert_plain(self, [said[0][len('adopt: ') :]])
        self.assertTrue(json.loads((p.root / adopt.AS_IS).read_text())['gate']['not_run'])


class SetUpSaysOnlyWhatIsTrue(unittest.TestCase):
    """What set-up prints and asks, through the real wizard in practice mode and in doctor: no claim that a button is
    the only way, that every file is new, or that the kit found what the owner typed."""

    def printed(self, **extra):
        from onboarding import wizard
        from test_chat_words_in_setup import FILE

        from helpers import repo_with_origin

        _, root = repo_with_origin()
        lines = []
        with (
            mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []),
            mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)),
            mock.patch.object(wizard.firstrun, 'github_problem', lambda *a, **k: ''),
            mock.patch.object(wizard.setup, 'doctor', lambda *a, **k: 0),
        ):
            wizard.run(root, out=lines.append, answers=dict(FILE, write='y', publish='n', **extra), env={})
        return '\n'.join(lines)

    def test_the_approval_sentence_names_both_modes_and_never_says_always(self):
        said = self.printed()
        self.assertIn('one line you type yourself in practice mode', said)
        self.assertNotIn('is always a button', said)

    def test_files_that_were_already_there_are_not_called_new(self):
        said = self.printed()
        self.assertNotIn('all new', said)
        self.assertNotIn('there already', said)  # nothing of the project's own is in the list of what is new
        from onboarding import wizard

        root = Path(tempfile.mkdtemp())
        mixed = [(root / 'a.md', 'new text', None), (root / 'b.md', 'new text', 'old text')]
        lines = '\n'.join(wizard.touch_lines(root, mixed, {}))
        self.assertIn('a.md, b.md (there already: changed)', lines)

    def test_what_the_owner_typed_is_said_as_said_and_what_the_kit_looked_up_as_found(self):
        said = self.printed()
        self.assertIn('You said that your tests run with npm test', said)
        self.assertIn('You said the repository is acme/widgets', said)
        self.assertNotIn('I found that your tests run with npm test', said)


if __name__ == '__main__':
    unittest.main()
