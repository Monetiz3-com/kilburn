"""The adoption record says what a project's documents say, and no more: the requirements document beats a status
note, a state word inside a sentence is not a state, a path a document names is looked for where the document means it
(or not at all when it is no path of the project), a key-shaped name is never copied into the record, and a failing
install step is called one. Through `adopt.as_is`, the function `factory adopt` writes the record from."""

import copy
import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_adopt
from adoption import adopt
from test_page import commit

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import leaks, plan

T0 = 1_700_000_000


class Record(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        plan.use_id_pattern('')  # the ids of the kit, whatever an earlier test left set
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        commit(self.root, 'src/app.py', 'x = 1\n', T0)

    def doc(self, path, text):
        commit(self.root, path, text, T0 + 100)

    def facts(self):
        return adopt.as_is(self.root, self.cfg, self.gh)


class WhichDocumentDefinesARequirement(Record):
    def test_a_status_note_and_the_requirements_document_naming_one_id_are_two_records_never_merged(self):
        self.doc('docs/STATUS.md', '- R-1: still being looked at this week\n')
        self.doc('docs/requirements.md', '- R-1: users can export a report (done)\n')
        found = {(r['doc'], r['served']) for r in self.facts()['requirements'] if r['id'] == 'R-1'}
        self.assertEqual(found, {('docs/requirements.md', True), ('docs/STATUS.md', False)})

    def test_a_requirement_only_a_status_note_names_is_still_found(self):
        self.doc('docs/STATUS.md', '- R-9: still being looked at this week\n')
        self.assertEqual([r['doc'] for r in self.facts()['requirements'] if r['id'] == 'R-9'], ['docs/STATUS.md'])


class AStateWordInASentenceIsNotAState(Record):
    def disagreements(self):
        return [d['names'] for d in self.facts()['disagreements'] if d['names'].startswith('T4')]

    def test_a_requirement_sentence_with_the_word_done_does_not_disagree_with_not_started(self):
        self.doc('docs/a.md', 'T4: users can mark a task as done\n')
        self.doc('docs/b.md', 'T4: not started\n')
        self.assertEqual(self.disagreements(), [])

    def test_a_real_state_in_a_status_position_still_disagrees(self):
        self.doc('docs/a.md', 'T4: done\n')
        self.doc('docs/b.md', '| T4 | not started |\n')
        self.assertEqual(self.disagreements(), ['T4: done vs not started'])
        self.doc('docs/c.md', 'T4 (dropped)\n')
        self.assertEqual(self.facts()['disagreements_counted']['findings'], 3)  # three states, three pairs


class AStateWrittenTheWayStatusFilesWriteIt(Record):
    """Bold, italics, a dash and a tick or an emoji before the word are how a status file says a state."""

    def test_emphasis_and_marks_do_not_hide_the_state(self):
        for line in ('T4: **done**', '- T4 \u2014 *done*', '| T4 | \u2705 done |', '| T4 | `done` |', 'T4: _done_.'):
            self.assertEqual(adopt.doc_states(line + '\n'), {'T4': 'done'}, line)

    def test_a_hyphen_inside_a_word_is_not_a_dash_before_a_state(self):
        for line in ('REQ-4: allow users to re-open', 'T4: half-done', 'T4: pre-merged'):
            self.assertEqual(adopt.doc_states(line + '\n'), {}, line)
        self.assertEqual(adopt.doc_states('T4 - done\n'), {'T4': 'done'})  # a spaced dash still is one

    def test_two_documents_that_differ_only_in_bold_and_a_tick_still_disagree(self):
        self.doc('docs/a.md', '- T4 \u2014 **done**\n')
        self.doc('docs/b.md', '| T4 | \u2705 not started |\n')
        found = [d['names'] for d in self.facts()['disagreements'] if d['names'].startswith('T4')]
        self.assertEqual(found, ['T4: done vs not started'])


class WhatCountsAsAMissingFile(Record):
    def test_only_a_path_the_document_means_and_the_project_lacks_is_missing(self):
        self.doc(
            'docs/guide/setup.md',
            'See `../../src/app.py` and `./notes.md` and `src/missing.py`, the pattern `src/*.py`, '
            '`/etc/app/hosts.conf`, `~/notes/todo.txt`, the image `myorg/service:1.4.2` and '
            '`https://x.example/a/b.html`.\n',
        )
        self.doc('docs/guide/notes.md', 'notes\n')
        found = [(d['doc'], d['names']) for d in self.facts()['disagreements']]
        self.assertEqual(found, [('docs/guide/setup.md', 'src/missing.py')])


class NoKeyIsCopiedIntoTheRecord(Record):
    SHAPE = 'AKIA' + 'IOSFODNN7EXAMPLE'  # a key's shape, built here so that the tree holds none
    KEY = 'keys/%s.pem' % SHAPE

    def test_a_key_shaped_name_is_not_written_to_the_record_and_the_scan_of_the_record_is_clean(self):
        self.doc('docs/ops.md', 'Rotate `%s` and `src/missing.py`.\n' % self.KEY)
        facts = self.facts()
        text = json.dumps(facts)
        self.assertNotIn(self.SHAPE, text)
        self.assertEqual(leaks.scan_text(text, [], leaks.engine(self.cfg)), [])
        self.assertEqual(facts['disagreements_counted']['findings'], 2)  # the missing file still counts


class AFailingInstallStepIsCalledOne(Record):
    def test_a_grade_setup_that_fails_is_not_reported_as_the_projects_tests_failing(self):
        self.cfg.update(
            test_cmd=test_adopt.script('exit 0'), grade_setup_cmd=test_adopt.script('echo no registry; exit 3')
        )
        gate = self.facts()['gate']
        self.assertTrue(all(r.get('setup') for r in gate['runs']), gate)
        said = adopt.gate_words(gate)
        self.assertIn('install step', said)
        self.assertNotIn('tests fail', said)

    def test_a_failing_test_with_a_working_install_is_still_the_tests_failing(self):
        self.cfg.update(test_cmd=test_adopt.script('exit 1'), grade_setup_cmd=test_adopt.script('exit 0'))
        said = adopt.gate_words(self.facts()['gate'])
        self.assertIn('tests fail', said)
        self.assertNotIn('install step', said)


class TheInstallHintFollowsTheExitCode(Record):
    def hint(self, command):
        self.cfg.update(test_cmd=test_adopt.script(command))
        return adopt.gate_words(self.facts()['gate'])

    def test_a_missing_tool_exits_127_and_the_hint_names_the_install_step(self):
        self.assertIn('grade_setup_cmd', self.hint('echo "jest: not found" >&2; exit 127'))
        self.assertIn('grade_setup_cmd', self.hint('exit 126'))  # found, but cannot be run

    def test_a_tool_that_says_not_found_about_something_else_and_exits_one_gets_no_hint(self):
        said = self.hint('echo "tests/user.spec: file not found" >&2; exit 1')
        self.assertNotIn('grade_setup_cmd', said)
        self.assertIn('Fix main first', said)

    def test_the_shells_own_words_beside_another_failing_code_are_a_second_sign(self):
        self.assertIn('grade_setup_cmd', self.hint('echo "sh: jest: command not found" >&2; exit 2'))


if __name__ == '__main__':
    unittest.main()
