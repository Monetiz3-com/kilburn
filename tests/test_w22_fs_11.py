"""The project's own master document is never displaced: one wording, checked first, and nothing is written."""

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import madeby, older
from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin, sh
from sfk import common, plan
from sfk.common import FactoryError


class TheProjectsOwnMasterDocument(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.doc = Path(self.root) / plan.PRD
        self.doc.parent.mkdir(parents=True, exist_ok=True)
        self.doc.write_text('# Our own requirements\n\nThe app must be fast.\n')

    def run_set_up(self, ask):
        said = []
        try:
            wizard.run(self.root, ask=ask, out=said.append, answers=None, env={})
        except FactoryError as e:
            said.append(str(e))
        return said

    def test_it_shows_the_two_lines_before_the_first_question_and_with_no_terminal_writes_nothing(self):
        asked, before = [], self.doc.read_text()
        said = self.run_set_up(lambda *a: asked.append(a) or '')
        self.assertEqual(asked, [])
        self.assertEqual(said[-1], common.CHAT_SAYS)  # the yes is the owner's, typed at a terminal
        self.assertIn('  ' + plan.REQ_BEGIN, said)
        self.assertIn('  ' + plan.REQ_END, said)
        self.assertEqual(self.doc.read_text(), before)
        self.assertFalse((Path(self.root) / '.factory' / 'config.json').exists())

    def test_it_is_said_even_when_the_settings_cannot_be_read(self):
        (Path(self.root) / '.factory').mkdir()
        (Path(self.root) / '.factory' / 'config.json').write_text('[1]')  # would raise a different refusal later
        said = self.run_set_up(lambda *a: '')
        self.assertEqual(said[-1], common.CHAT_SAYS)

    def test_the_markers_in_the_file_let_set_up_go_on(self):
        self.doc.write_text(self.doc.read_text() + '\n%s\n%s\n' % (plan.REQ_BEGIN, plan.REQ_END))
        self.assertEqual(plan.master_collision(self.root), '')
        self.assertIsNone(older.old_master(self.root))
        said = []
        older.master_stop(self.root, said.append)
        self.assertEqual(said, [])

    def test_the_seam_names_the_file_a_new_home_would_move(self):
        self.assertEqual(older.old_master(self.root), self.doc)


class SetUpAddsTheMarkersWithTheOwnersYes(unittest.TestCase):
    """The first stop of set-up on a project with its own master document: the kit adds the two lines, after one typed
    yes, at the end of the file or under a heading the owner names; nothing else in the file changes."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.doc = Path(self.root) / plan.PRD
        self.doc.parent.mkdir(parents=True, exist_ok=True)

    def stop(self, answer, typed='yes', terminal=True):
        said = []
        with (
            _paths.real_owner_checks(),
            mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: terminal)),
            mock.patch('builtins.input', lambda prompt='': typed),
        ):
            older.master_stop(self.root, said.append, lambda prompt: answer)
        return said

    def pair(self, eol=b'\n'):
        return plan.REQ_BEGIN.encode() + eol + plan.REQ_END.encode() + eol

    def test_at_the_end_of_the_file_exactly_the_two_lines_are_added_and_nothing_else_changes(self):
        before = b'# Ours\n\nThe app must be fast.\n'
        self.doc.write_bytes(before)
        self.stop('')
        self.assertEqual(self.doc.read_bytes(), before + self.pair())
        self.assertEqual(plan.master_collision(self.root), '')  # set-up goes on
        self.assertTrue(madeby.made_record(self.root).get('master_markers'))  # the kit's record, for `fresh uninstall`

    def test_in_git_the_change_is_the_two_lines_and_no_other(self):
        import subprocess

        self.doc.write_bytes(b'# Ours\n\nThe app must be fast.\n')
        for cmd in (['add', '-A'], ['-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-qm', 'x']):
            subprocess.run(['git', '-C', str(self.root), *cmd], check=True)
        self.stop('')
        out = subprocess.run(
            ['git', '-C', str(self.root), 'diff', '--numstat'], capture_output=True, text=True, check=True
        ).stdout
        self.assertEqual(out.split()[:2], ['2', '0'])

    def test_a_file_with_no_last_line_end_gets_one_and_set_up_says_so(self):
        self.doc.write_bytes(b'# Ours\r\n\r\nFast')
        said = self.stop('')
        self.assertTrue(any('has no line end' in x for x in said))
        self.assertEqual(self.doc.read_bytes(), b'# Ours\r\n\r\nFast\r\n' + self.pair(b'\r\n'))

    def test_under_a_heading_in_a_file_with_crlf_the_two_lines_follow_the_heading_with_its_own_line_end(self):
        self.doc.write_bytes(b'# Ours\r\n\r\n## Requirements\r\n\r\nFast.\r\n## Later\r\nNone')
        self.stop('requirements')
        want = b'# Ours\r\n\r\n## Requirements\r\n%s\r\nFast.\r\n## Later\r\nNone' % self.pair(b'\r\n')
        self.assertEqual(self.doc.read_bytes(), want)

    def test_mixed_line_ends_take_the_line_end_of_the_line_they_follow(self):
        self.doc.write_bytes(b'# Ours\r\n## A\n- one\n## B\r\n- two\r\n')
        self.stop('A')
        self.assertEqual(self.doc.read_bytes(), b'# Ours\r\n## A\n%s- one\n## B\r\n- two\r\n' % self.pair(b'\n'))

    def test_a_byte_order_mark_before_the_first_heading_does_not_hide_it(self):
        self.doc.write_bytes(b'\xef\xbb\xbf# Ours\n\ntext\n')
        self.stop('Ours')
        self.assertEqual(self.doc.read_bytes(), b'\xef\xbb\xbf# Ours\n' + self.pair() + b'\ntext\n')

    def test_a_heading_that_stands_twice_is_refused_naming_the_lines_and_a_line_number_picks_one(self):
        self.doc.write_bytes(b'# Ours\n## Notes\nx\n## Notes\ny\n')
        with self.assertRaises(FactoryError) as e:
            self.stop('Notes')
        self.assertIn('lines 2 and 4', str(e.exception))
        self.assertEqual(self.doc.read_bytes(), b'# Ours\n## Notes\nx\n## Notes\ny\n')
        self.stop('4')
        self.assertEqual(self.doc.read_bytes(), b'# Ours\n## Notes\nx\n## Notes\n' + self.pair() + b'y\n')

    def test_a_heading_inside_a_fenced_block_is_refused_the_markers_would_not_be_read_there(self):
        before = b'# Ours\n```\n## Inside\n```\n'
        self.doc.write_bytes(before)
        with self.assertRaises(FactoryError) as e:
            self.stop('Inside')
        self.assertIn('inside a fenced code block', str(e.exception))
        self.assertEqual(self.doc.read_bytes(), before)

    def test_one_marker_alone_is_refused_with_its_line_and_nothing_is_written(self):
        for text in ('# Ours\n%s\nx\n' % plan.REQ_BEGIN, '# Ours\n%s\nx\n' % plan.REQ_END):
            self.doc.write_text(text)
            with self.assertRaises(FactoryError) as e:
                self.stop('')
            self.assertIn('marker stands in docs/program/PRD.md (line 2)', str(e.exception))
            self.assertEqual(self.doc.read_text(), text)

    def test_a_link_to_a_file_outside_the_project_is_never_followed_nor_any_second_name_of_one(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            outside = Path(t) / 'outside.md'
            outside.write_bytes(b'# not ours\n')
            for make in (os.symlink, os.link):
                self.doc.unlink(missing_ok=True)
                make(outside, self.doc)
                with self.assertRaises(FactoryError) as e:
                    self.stop('')
                self.assertIn('is a link', str(e.exception))
                self.assertEqual(outside.read_bytes(), b'# not ours\n')
            self.doc.unlink()
            self.doc.parent.rmdir()
            os.symlink(t, self.doc.parent)  # the folder on the way is the link
            (Path(t) / 'PRD.md').write_bytes(b'# not ours either\n')
            with self.assertRaises(FactoryError):
                self.stop('')
            self.assertEqual((Path(t) / 'PRD.md').read_bytes(), b'# not ours either\n')

    def test_a_stale_temporary_file_or_a_link_in_its_place_does_not_stop_nor_redirect_the_write(self):
        import os
        import tempfile

        before = b'# Ours\n'
        self.doc.write_bytes(before)
        with tempfile.TemporaryDirectory() as t:
            os.symlink(Path(t) / 'elsewhere', self.doc.with_name('PRD.md.kit-tmp'))  # left where the write will go
            self.stop('')
            self.assertEqual(os.listdir(t), [])  # nothing was written through the link
        self.assertEqual(self.doc.read_bytes(), before + self.pair())

    def test_a_write_that_fails_leaves_the_file_whole_not_cut_short(self):
        before = b'# Ours\n\nThe app must be fast.\n'
        self.doc.write_bytes(before)
        with mock.patch('os.replace', side_effect=OSError('disk')):
            with self.assertRaises(FactoryError):  # one sentence, not the raw error
                self.stop('')
        self.assertEqual(self.doc.read_bytes(), before)
        self.assertEqual(os.listdir(self.doc.parent), ['PRD.md'])  # no temporary file left

    def test_set_up_says_the_file_is_the_owners_to_commit_and_not_in_the_settings_pull_request(self):
        self.doc.write_bytes(b'# Ours\n')
        said = self.stop('')
        self.assertIn('not in the settings pull request', ' '.join(said))
        self.assertIn('until you commit it', ' '.join(said))

    def test_the_working_copy_line_does_not_claim_the_file_as_it_was_when_set_up_added_the_markers(self):
        from chatstart import endings

        from sfk.common import run

        sh('git', '-C', str(self.root), 'add', '-A')
        self.doc.write_bytes(b'# Ours\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'ours')
        before = endings.pull_line(self.root, [], run)
        self.assertNotIn('PRD.md', before)
        self.stop('')
        after = endings.pull_line(self.root, [], run)
        self.assertIn('but for docs/program/PRD.md', after)
        self.assertIn('it is not in the pull request', after)

    def test_the_plan_check_says_where_the_sections_go(self):
        got = plan.section_problems('# Ours\n')
        self.assertIn('anywhere outside the two marker lines', got[0])

    def test_a_file_changed_while_the_owner_answered_is_not_overwritten(self):
        self.doc.write_bytes(b'# Ours\n')
        said = []

        def answers(prompt):
            self.doc.write_bytes(b'# Ours\n\nA line the owner added meanwhile.\n')
            return ''

        with (
            _paths.real_owner_checks(),
            mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: True)),
            mock.patch('builtins.input', lambda prompt='': 'yes'),
        ):
            with self.assertRaises(FactoryError) as e:
                older.master_stop(self.root, said.append, answers)
        self.assertIn('the file changed while you answered: nothing was written; run it again', str(e.exception))
        self.assertEqual(self.doc.read_bytes(), b'# Ours\n\nA line the owner added meanwhile.\n')

    def test_a_read_only_master_file_is_refused_in_one_sentence(self):
        self.doc.write_bytes(b'# Ours\n')
        self.doc.chmod(0o444)
        with self.assertRaises(FactoryError) as e:
            self.stop('')
        self.assertIn('not writable: nothing written', str(e.exception))
        self.assertEqual(self.doc.read_bytes(), b'# Ours\n')

    def test_a_typed_word_that_is_not_yes_and_no_terminal_write_nothing(self):
        self.doc.write_bytes(b'# Ours\n')
        for kw in ({'typed': 'no'}, {'terminal': False}):
            with self.assertRaises(FactoryError):
                self.stop('', **kw)
            self.assertEqual(self.doc.read_bytes(), b'# Ours\n')

    def test_the_look_says_beforehand_what_set_up_will_ask(self):
        from freshstart import looking

        self.assertIn('asks for one typed yes', older.MASTER_LOOK)
        self.assertIn('the two marker lines', older.MASTER_LOOK)
        self.assertIs(looking.older, older)


if __name__ == '__main__':
    unittest.main()
