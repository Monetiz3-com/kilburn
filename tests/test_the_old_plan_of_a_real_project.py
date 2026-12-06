"""The old plan of a real project, in the shapes one had: a master requirements document of about 900 KB with long lines
and about two thousand names and links, and a task registry (a table of ids with prose round it). Through the real
`factory oldplan take`, `factory plan ids`, `factory plan check` and `factory plan open` on scratch projects built by
hand; nothing here is a real name."""

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
import unittest
from unittest import mock

import _paths  # noqa: F401

import test_change_path as cp
from chatstart import oldshape, planconvert
from test_w22_fs_34_post import main as run_in_process
from test_w22_fs_42 import factory, project, stored

from fake import FakeGitHub
from repo_helpers import git_, write
from sfk import answers, approvals, plan
from sfk.common import FactoryError

BEGIN, END = '<!-- factory-requirements:begin -->', '<!-- factory-requirements:end -->'
LONG, NAMES = 100, 2000


def master_document():
    """A master document of its own, about 900 KB: headings, short requirement lines, `LONG` lines of more than 2,000
    characters (paragraphs and table rows) and `NAMES` names and links, with the kit's two markers in it."""
    out = ['# Product Requirements Document', '', 'Owner: the founders.', '', BEGIN, END, '']
    names = iter(
        ['Zorbex%04d' % i for i in range(NAMES * 3 // 4)]
        + ['https://example.org/p/%04d' % i for i in range(NAMES // 4)]
    )
    for i in range(30):
        out += ['## Area %d' % i, '', '- Users can do thing %d.' % i, '']
    for i in range(LONG):
        words = []
        while sum(map(len, words)) < 8800:
            words += ['%s pays,' % next(names, 'plain'), 'and the report is kept for a year.']
        text = 'The product does item %d. ' % i + ' '.join(words)
        out += ['| %s |' % text if i % 2 else text, '']
    return '\n'.join(out) + '\n'


def own_project(t):
    p = project(t)
    (p / 'docs' / 'program' / 'PRD.md').write_text(master_document())
    return p


class TheMasterDocument(unittest.TestCase):
    """Points 1 and 3: the whole document is read in one run, nothing long is dropped in silence, and nothing goes into
    the project's own file before the owner says yes."""

    def setUp(self):
        import tempfile

        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.p = own_project(self.t.name)
        self.prd = self.p / 'docs' / 'program' / 'PRD.md'
        self.before = self.prd.read_bytes()

    def test_the_document_is_about_900_kb_with_100_long_lines_and_2000_names(self):
        text = self.before.decode()
        self.assertGreater(len(self.before), 880_000)
        self.assertEqual(sum(len(x) > 2000 for x in text.splitlines()), LONG)
        self.assertGreaterEqual(len(re.findall(r'Zorbex\d+|https://example\.org', text)), 1900)

    def test_all_long_lines_are_reported_in_one_run_five_and_a_count_and_the_file_is_written_only_when_stored(self):
        code, out = factory(self.p, 'oldplan', 'take', 'docs/program/PRD.md')
        self.assertEqual(code, 1, out)  # it stops for the owner's yes, not for a long line
        self.assertNotIn('cut it into items', out)
        self.assertIn('%d lines are longer than 2,000 characters' % LONG, out)
        self.assertIn('and %d more' % (LONG - 5), out)
        self.assertLess(len(out.splitlines()), 20)  # the screen is short whatever the document holds
        self.assertFalse((self.p / oldshape.LIST_FILE).exists())  # nothing was stored: no file is said to be kept
        self.assertNotIn(oldshape.LIST_FILE, out)
        code, out = run_in_process(['oldplan', 'take', str(self.prd), '--yes'], self.p, terminal=True)
        self.assertEqual(code, 0, out)
        self.assertEqual(len((self.p / oldshape.LIST_FILE).read_text().splitlines()), LONG)
        self.assertIn(oldshape.LIST_FILE, out)

    def test_without_a_yes_nothing_is_written_and_the_owners_file_is_as_it_was_byte_for_byte(self):
        code, out = factory(self.p, 'oldplan', 'take', 'docs/program/PRD.md')
        self.assertEqual(code, 1, out)
        self.assertIn('is your own file', out)
        self.assertIn('would write', out)
        self.assertRegex(out, r'write \d+ lines into it, between the markers')
        self.assertIn('factory oldplan take docs/program/PRD.md --yes', out)
        self.assertEqual(self.prd.read_bytes(), self.before)
        self.assertEqual(stored(self.p), ['docs/program/PRD.md'])

    def test_with_a_yes_only_the_lines_between_the_markers_change_and_the_old_document_is_kept_whole(self):
        code, out = run_in_process(['oldplan', 'take', str(self.prd), '--yes'], self.p, terminal=True)
        self.assertEqual(code, 0, out)
        after = self.prd.read_text()
        old = self.before.decode()
        self.assertEqual(after.split(BEGIN)[0], old.split(BEGIN)[0].replace('<!--', '<!--'))
        self.assertEqual(after.split(END)[1], old.split(END)[1])  # nothing outside the two markers moved
        between = after.split(BEGIN)[1].split(END)[0]
        self.assertGreater(between.count('- R-'), 100)
        kept = (self.p / 'docs/history/old-plan/PRD.md').read_bytes()
        self.assertEqual(kept, self.before)  # the copy is the old document, byte for byte
        self.assertRegex(between, r'the whole line is line \d+ of docs/history/old-plan/PRD\.md')

    def test_without_a_terminal_the_yes_is_refused_even_with_the_flag(self):
        code, out = factory(self.p, 'oldplan', 'take', 'docs/program/PRD.md', '--yes')
        self.assertNotEqual(code, 0)
        self.assertEqual(self.prd.read_bytes(), self.before)

    def test_a_master_document_the_kit_made_is_written_without_asking(self):
        import shutil

        shutil.copy(cp.ROOT_TEMPLATE if hasattr(cp, 'ROOT_TEMPLATE') else _template(), self.prd)
        (self.p / 'plan.md').write_text('# Plan\n\n- Users can pay.\n')
        code, out = factory(self.p, 'oldplan', 'take', 'plan.md')
        self.assertEqual(code, 0, out)


def _template():
    from pathlib import Path

    return Path(__file__).resolve().parent.parent / 'templates' / 'plan' / 'prd.md'


class PlanIdsRefusesWhatTakeRefuses(unittest.TestCase):
    def test_plan_ids_refuses_a_document_with_more_requirements_than_the_limit_as_take_does(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'big.md').write_text('# Plan\n\n' + ''.join('- Users can do thing %d.\n' % i for i in range(200)))
            prd = (p / 'docs' / 'program' / 'PRD.md').read_bytes()
            code, said = factory(p, 'oldplan', 'take', 'big.md')
            self.assertEqual(code, 1, said)
            code, out = factory(p, 'plan', 'ids', 'big.md')
            self.assertEqual(code, 1, out)
            self.assertIn('looks like a status record', out)
            self.assertEqual((p / 'docs' / 'program' / 'PRD.md').read_bytes(), prd)
            self.assertFalse((p / 'docs' / 'plan' / 'functional').exists())

    def test_plan_ids_asks_before_writing_into_the_owners_own_master_file_and_a_yes_writes_between_the_markers(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = own_project(t)
            (p / 'spec.md').write_text('# Spec\n\n- Users can pay.\n- Users can search.\n')
            prd = (p / 'docs' / 'program' / 'PRD.md').read_bytes()
            code, out = factory(p, 'plan', 'ids', 'spec.md')
            self.assertEqual(code, 1, out)
            self.assertIn('would write 2 lines into it', out)
            self.assertEqual((p / 'docs' / 'program' / 'PRD.md').read_bytes(), prd)
            self.assertFalse((p / 'docs' / 'plan' / 'functional').exists())
            code, out = run_in_process(['plan', 'ids', str(p / 'spec.md'), '--yes'], p, terminal=True)
            self.assertEqual(code, 0, out)
            after = (p / 'docs' / 'program' / 'PRD.md').read_text()
            self.assertEqual(after.split(END)[1], prd.decode().split(END)[1])
            self.assertEqual(after.split(BEGIN)[1].split(END)[0].count('- R-'), 2)


REGISTRY = """# Task registry

<a id="registry"></a>

This registry lists the tasks of the project. It was written by the founders and is kept up to date by hand.

## Tasks

<a name="tasks"></a>

| Task ID | Title | Owner | Status |
|---|---|---|---|
%s

The owners meet on Monday to go through the table above.
Nothing here is promised to a customer.

- Users can export a report.
"""


def registry(n=34):
    rows = ''.join('| TASK-%02d | Do the work of task %d | Ana | open |\n' % (i, i) for i in range(1, n + 1))
    return REGISTRY % rows.rstrip('\n')


class TheTaskRegistry(unittest.TestCase):
    def take(self, text, *more):
        import tempfile

        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = project(t.name)
        (p / 'old' / 'registry.md').write_text(text)
        code, out = factory(p, 'oldplan', 'take', 'old/registry.md', *more)
        return p, code, out

    def lines(self, p):
        lines = (p / 'docs/program/PRD.md').read_text().splitlines()
        return [x for x in lines if re.match(r'- R-\d+: ', x) and '<describe' not in x]

    def test_a_table_with_an_id_column_is_read_as_rows_and_the_projects_own_ids_are_kept(self):
        p, code, out = self.take(registry())
        self.assertEqual(code, 0, out)
        got = [x for x in self.lines(p) if 'Do the work of task' in x]
        self.assertEqual(len(got), 34)
        self.assertEqual(len(re.findall(r'\(was, in the old plan: TASK-\d\d\)', ''.join(got))), 34)
        import json

        kept = json.loads((p / 'docs/history/old-plan/ids.json').read_text())
        self.assertEqual(sorted(kept), ['TASK-%02d' % i for i in range(1, 35)])
        self.assertTrue(all(re.fullmatch(r'R-\d+', v) for v in kept.values()))

    def test_prose_round_the_table_an_anchor_and_a_heading_are_not_requirements(self):
        p, code, out = self.take(registry())
        every = '\n'.join(self.lines(p))
        self.assertNotIn('founders', every)
        self.assertNotIn('Monday', every)
        self.assertNotIn('<a ', every)
        self.assertNotIn('Task registry', every)
        self.assertNotIn('Task ID', every)  # the header row is no requirement
        self.assertEqual(len(self.lines(p)), 34 + 1)  # the rows, and the one list item (a list is requirements)

    def test_the_report_says_how_many_rows_how_many_taken_how_many_left_and_why(self):
        p, code, out = self.take(registry())
        self.assertIn('34 rows, 34 taken, 0 left', out)
        self.assertRegex(out, r'\d+ lines of prose round a table of ids are not taken: .*not a list of requirements')
        self.assertRegex(out, r'\d+ lines hold only an HTML anchor')

    def test_a_row_with_an_id_and_nothing_else_is_left_and_said_so(self):
        p, code, out = self.take(
            registry(5).replace('| TASK-03 | Do the work of task 3 | Ana | open |', '| TASK-03 |  |  |  |')
        )
        self.assertEqual(code, 0, out)
        self.assertIn('5 rows, 4 taken, 1 left', out)

    def test_the_id_column_may_be_anywhere_and_may_be_a_link(self):
        text = '# Tasks\n\n| # | Title | Key |\n|---|---|---|\n| 1 | Pay | [PAY-1](#pay-1) |\n| 2 | Search | PAY-2 |\n'
        p, code, out = self.take(text)
        self.assertEqual(code, 0, out)
        got = ''.join(self.lines(p))
        self.assertIn('(was, in the old plan: PAY-1)', got)
        self.assertIn('(was, in the old plan: PAY-2)', got)

    def test_an_html_anchor_line_is_no_requirement_in_any_plan(self):
        p, code, out = self.take('# Plan\n\n<a id="top"></a>\n\n- Users can pay.\n<div></div>\n')
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.lines(p)), 1)
        self.assertRegex(out, r'2 lines hold only an HTML anchor')

    def test_a_table_without_ids_is_read_a_row_a_requirement_and_the_header_none(self):
        p, code, out = self.take('# Plan\n\n| Thing | Why |\n|---|---|\n| Pay | money |\n| Search | find |\n')
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.lines(p)), 2)  # a row a requirement; the header row is none

    def test_a_table_id_that_looks_like_the_kits_own_is_refused_and_nothing_is_stored(self):
        p, code, out = self.take('# Tasks\n\n| ID | Title |\n|---|---|\n| R-3 | Pay |\n| R-4 | Search |\n')
        self.assertEqual(code, 1, out)
        self.assertIn("look like the kit's", out)
        self.assertEqual(stored(p), ['docs/program/PRD.md'])

    def test_an_id_used_for_two_rows_is_refused(self):
        p, code, out = self.take('# Tasks\n\n| ID | Title |\n|---|---|\n| T-1 | Pay |\n| T-1 | Search |\n')
        self.assertEqual(code, 1, out)
        self.assertIn('uses T-1 for two lines', out)


def names_text(n, prefix='Zorbex'):
    return '\n'.join('R-1: %s%04d pays the bill.' % (prefix, i) for i in range(n))


class NamesAreAskedOnceAndCheaply(cp.Repo):
    """Point 4: the real question, with the owner's records on disk (the suite replaces it everywhere else)."""

    def setUp(self):
        import tempfile

        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
            mock.patch.object(answers, 'unanswered', _paths.real_unanswered),
        ):
            p.start()
            self.addCleanup(p.stop)

    def opened(self):
        import json

        self.repo()
        self.cfg.update(approval_store=str(self.root / '.factory' / 'approvals'), owners=['olive'])
        self.land(**{'.factory/config.json': json.dumps(self.cfg)})
        approvals.make_key(self.root / '.factory' / 'approvals')

    def test_two_thousand_names_the_owner_said_yes_to_are_checked_in_seconds_with_the_real_check(self):
        self.opened()
        text = ' '.join('Zorbex%04d pays,' % i for i in range(NAMES))
        left = answers.unanswered(self.cfg, self.root, text)
        self.assertEqual(len(left), NAMES)
        for n in left:
            answers.record(self.cfg, self.root, answers.NAME_ITEM, answers.name_version(n))
        started = time.time()
        again = answers.unanswered(self.cfg, self.root, text + ' Globex Corp bills.')
        seconds = time.time() - started
        self.assertEqual(again, ['Globex Corp'])  # a new name is still asked
        self.assertLess(seconds, 5, 'two thousand names took %.1f seconds' % seconds)  # it was 772 seconds

    def test_the_card_is_titled_by_the_plan_file_not_by_the_copy_of_the_old_plan(self):
        self.opened()
        (self.root / 'docs' / 'history' / 'old-plan').mkdir(parents=True)
        (self.root / 'docs' / 'history' / 'old-plan' / 'a-plan.md').write_text('# Old plan\n')
        (self.root / 'docs' / 'plan' / 'functional').mkdir(parents=True)
        (self.root / 'docs' / 'plan' / 'functional' / 'a-plan.md').write_text('# Plan\n')
        self.edit_prd('R-1: a user can export a report as CSV', 'R-1: a user can export a report as CSV now')
        self.gh = FakeGitHub()
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        title = next(iter(self.gh.issues_.values()))['title']
        self.assertTrue(title.startswith('Plan: docs/program/PRD.md'), title)

    def test_names_already_in_the_projects_files_on_main_are_not_asked_again_and_a_new_one_is(self):
        self.opened()
        self.land(**{'docs/NOTES.md': 'Acme Widgets pays. See https://example.org/known for Acme Widgets.\n'})
        self.edit_prd(
            'R-1: a user can export a report as CSV',
            'R-1: a user can export a report as CSV. Acme Widgets pays. See https://example.org/known now.',
        )
        self.gh = FakeGitHub()
        go = lambda: plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)  # noqa: E731
        go()  # everything it repeats is on main already: nothing to ask, the change opens
        self.assertTrue(self.gh.issues_)
        self.gh = FakeGitHub()
        self.edit_prd(
            'R-1: a user can export a report as CSV',
            'R-1: a user can export a report as CSV. Acme Widgets pays. Globex Corp bills.',
        )
        with self.assertRaises(FactoryError) as e:
            go()
        self.assertIn('Globex Corp', str(e.exception))
        self.assertNotIn('Acme', str(e.exception))
        self.assertNotIn('example.org/known', str(e.exception))
        self.assertIn('this says yes to 1 names and links', str(e.exception))
        self.assertEqual(self.gh.issues_, {})


class ManyProblemsAreGrouped(cp.Repo):
    def test_a_plan_with_hundreds_of_problems_is_said_by_kind_with_counts_and_the_first_three(self):
        self.repo()
        text = (self.root / plan.PRD).read_text()
        (self.root / plan.PRD).write_text(text + ''.join('\nTBD number %d is open.' % i for i in range(300)))
        said = []
        with mock.patch.object(plan, 'check_cfg', wraps=plan.check_cfg):
            bad = plan.run(self.root, self.cfg, out=said.append)
        self.assertGreaterEqual(bad, 300)
        self.assertLess(len(said), 40)
        self.assertEqual(sum(x.startswith('PROBLEM') for x in said if 'unfinished marker' in x), 3)
        self.assertTrue(any('That kind' in x and '300 in all' in x and 'What to do' in x for x in said))
        self.assertEqual(said[-1], 'plan check: %d problem(s)' % bad)

    def test_a_few_problems_are_said_one_by_one_as_before(self):
        self.repo()
        text = (self.root / plan.PRD).read_text()
        (self.root / plan.PRD).write_text(text + '\nTBD one.\nTBD two.\n')
        said = []
        plan.run(self.root, self.cfg, out=said.append)
        self.assertEqual(sum('unfinished marker' in x for x in said), 2)
        self.assertFalse(any('That kind' in x for x in said))


class SmallThings(unittest.TestCase):
    def test_the_two_messages_about_creates_agree_with_the_rule_the_check_holds(self):
        from pathlib import Path

        from sfk import codemap, trace

        said = Path(trace.__file__).read_text().replace("'\n", '').replace("'", '').replace('  ', ' ')
        self.assertIn('list it under "creates" as well as "paths"', said)
        self.assertIn('"creates" is a list of paths the task also names in "paths"', Path(codemap.__file__).read_text())

    def test_adopt_does_not_say_it_wrote_a_file_that_a_pull_request_carries_instead(self):
        from adoption import adopt
        from test_page import PAGE, commit

        from fake import CFG
        from helpers import repo_with_origin

        self.addCleanup(mock.patch.stopall)
        _, root = repo_with_origin()
        commit(root, '.factory/config.json', '{"page_issue": %d}' % PAGE, 1_700_000_000)
        commit(root, 'src/app.py', 'x = 1\n', 1_700_000_100)
        gh, cfg = FakeGitHub(), dict(CFG, wave_dir='docs/plan', project='existing')
        gh.add_issue(PAGE, 'old', labels=('factory-page',), title='Factory page')
        gh.pushed['main'] = {'.factory/config.json': '{"page_issue": %d}' % PAGE}
        said = []
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            adopt.run(root, cfg, gh, out=said.append, builder=gh)
        line = next(x for x in said if x.startswith('adopt: .factory/as-is.json'))
        self.assertEqual((root / adopt.AS_IS).exists(), 'written' in line, line)
        self.assertIn('is not kept on this computer', line)

    def test_the_already_open_settings_pull_request_says_what_the_owner_does_next(self):
        from onboarding import publish

        builder, said = FakeGitHub(), []
        builder.create_branch('main', 'x')
        publish.open_settings_pr(builder, 'main', [('.factory/config.json', '{}\n')], said.append)
        publish.open_settings_pr(builder, 'main', [('.factory/config.json', '{}\n')], said.append)
        self.assertIn('is already open', said[-1])
        self.assertIn('merge it yourself when it looks right, then run the same command again', said[-1])


def own_master_bytes(eol=b'\n', bom=b'', final=True):
    """A master document of the project's own, as bytes: its own line end, a byte-order mark, maybe no last newline."""
    text = '# Product\n\nOwner: the founders.\n\n%s\n- R-1: an old line\n%s\n\n## Later\n\nNo end' % (BEGIN, END)
    return bom + text.replace('\n', eol.decode()).encode() + (eol if final else b'')


class WhatIsWrittenIntoTheOwnersFile(unittest.TestCase):
    """M3, S1 and S4: the bytes outside the markers stay, the template is the yardstick, the markers are checked."""

    def take(self, data, *more, terminal=False):
        import tempfile

        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = project(t.name)
        (p / 'docs/program/PRD.md').write_bytes(data)
        (p / 'old').mkdir(exist_ok=True)
        (p / 'old' / 'plan.md').write_text('# Plan\n\n- Users can pay.\n- Users can search.\n')
        argv = ['oldplan', 'take', str(p / 'old' / 'plan.md'), *more]
        code, out = run_in_process(argv, p, terminal=True) if terminal else factory(p, *argv)
        return p, code, out

    def test_crlf_a_missing_last_newline_and_a_byte_order_mark_stay_byte_for_byte_outside_the_markers(self):
        for eol, bom, final in ((b'\r\n', b'', True), (b'\n', b'', False), (b'\r\n', b'\xef\xbb\xbf', False)):
            before = own_master_bytes(eol, bom, final)
            p, code, out = self.take(before, '--yes', terminal=True)
            self.assertEqual(code, 0, out)
            after = (p / 'docs/program/PRD.md').read_bytes()
            b, e = BEGIN.encode(), END.encode()
            self.assertEqual(after.split(b)[0], before.split(b)[0])
            self.assertEqual(after[after.rindex(e) - 0 :][len(e) :], before[before.rindex(e) :][len(e) :])
            self.assertEqual(
                after.count(b'\r\n'), after.count(b'\n') if eol == b'\r\n' else 0
            )  # one line end all through
            between = after.split(b)[1].split(e)[0]
            self.assertIn(b'R-', between)
            self.assertEqual(
                between.count(b'\r\n'), between.count(b'\n') if eol == b'\r\n' else 0
            )  # the lines the kit added

    def test_a_project_file_that_has_the_kits_title_but_not_its_template_is_still_the_owners(self):
        data = b'# Master PRD\n\nOur own words here.\n\n' + BEGIN.encode() + b'\n' + END.encode() + b'\n'
        p, code, out = self.take(data)
        self.assertEqual(code, 1, out)
        self.assertIn('is your own file', out)
        self.assertEqual((p / 'docs/program/PRD.md').read_bytes(), data)

    def test_the_kits_own_template_is_written_without_asking_saved_with_lf_crlf_or_a_byte_order_mark(self):
        for data in (
            _template().read_bytes(),
            _template().read_bytes().replace(b'\n', b'\r\n'),
            b'\xef\xbb\xbf' + _template().read_bytes().replace(b'\n', b'\r\n'),
        ):
            p, code, out = self.take(data)
            self.assertEqual(code, 0, out)
            self.assertNotIn('is your own file', out)

    def test_a_master_file_that_is_a_link_or_has_one_marker_alone_is_refused_by_take_and_plan_ids(self):
        import os
        import tempfile
        from pathlib import Path

        b, e = BEGIN, END
        with tempfile.TemporaryDirectory() as t:
            outside = Path(t) / 'outside.md'
            outside.write_text('# not ours\n%s\n%s\n' % (b, e))
            before = outside.read_bytes()
            p, code, out = self.take(b'# placeholder\n')
            (p / 'docs/program/PRD.md').unlink()
            os.symlink(outside, p / 'docs/program/PRD.md')
            for argv in (
                ['oldplan', 'take', str(p / 'old' / 'plan.md'), '--yes'],
                ['plan', 'ids', str(p / 'old' / 'plan.md'), '--yes'],
            ):
                code, out = run_in_process(argv, p, terminal=True)
                self.assertEqual(code, 1, out)
                self.assertIn('is a link', out)
                self.assertEqual(outside.read_bytes(), before)
        for text in ('# P\n%s\n' % b, '# P\n%s\n' % e):
            p, code, out = self.take(text.encode())
            self.assertEqual(code, 1, out)
            self.assertIn('marker stands in docs/program/PRD.md (line 2)', out)
            self.assertEqual((p / 'docs/program/PRD.md').read_text(), text)

    def test_markers_more_than_once_in_the_wrong_order_or_in_a_fenced_block_are_refused_naming_the_lines(self):
        b, e = BEGIN, END
        for data, words in (
            ('# P\n%s\n%s\n%s\n%s\n' % (b, e, b, e), 'begin on line 2, 4, end on line 3, 5'),
            ('# P\n%s\n%s\n' % (e, b), 'end marker (line 2) stands before the begin marker (line 3)'),
            ('# P\n```\n%s\n%s\n```\n' % (b, e), 'begin marker (line 3) is inside a fenced code block'),
        ):
            p, code, out = self.take(data.encode())
            self.assertEqual(code, 1, out)
            self.assertIn(words, out)
            self.assertEqual((p / 'docs/program/PRD.md').read_bytes(), data.encode())
            self.assertEqual(stored(p), ['docs/program/PRD.md'])
            self.assertFalse((p / oldshape.LIST_FILE).exists())


class AKeyValueTableIsNoTableOfIds(unittest.TestCase):
    def test_a_settings_table_is_read_as_plain_rows_and_the_prose_round_it_is_kept(self):
        import tempfile

        rows = '| Key | Value |\n|---|---|\n| color | blue |\n| size | big |\n'
        text = '# Settings\n\n%s\nUsers can change the color.\n' % rows
        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'plan.md').write_text(text)
            code, out = factory(p, 'oldplan', 'take', 'old/plan.md')
            self.assertEqual(code, 0, out)
            prd = (p / 'docs/program/PRD.md').read_text()
            self.assertIn('Users can change the color', prd)  # not dropped as prose
            self.assertNotIn('was, in the old plan', prd)
            self.assertNotIn('rows,', out)


class TheNamesAreReadFromMainWithABound(cp.Repo):
    setUp = NamesAreAskedOnceAndCheaply.setUp
    opened = NamesAreAskedOnceAndCheaply.opened

    def asked(self, text):
        return answers.unanswered(self.cfg, self.root, text)

    def test_a_name_that_is_only_in_a_binary_a_vendored_folder_or_a_lock_file_is_still_asked(self):
        self.opened()
        (self.root / 'assets').mkdir()
        (self.root / 'assets' / 'logo.bin').write_bytes(b'\0\1 Globex Corp bills. \0')
        (self.root / 'vendor').mkdir()
        (self.root / 'vendor' / 'lib.md').write_text('Initech Systems ships.\n')
        (self.root / 'poetry.lock').write_text('Hooli Group pins.\n')
        (self.root / 'docs' / 'known.md').write_text('Acme Widgets pays.\n')
        self.land()
        left = self.asked('Globex Corp bills. Initech Systems ships. Hooli Group pins. Acme Widgets pays.')
        self.assertEqual(left, ['Globex Corp', 'Hooli Group', 'Initech Systems'])

    def test_a_file_over_the_size_bound_is_left_out(self):
        from chatstart import names

        self.opened()
        (self.root / 'docs' / 'big.md').write_text('Initech Systems ships.\n' + 'x' * 2000)
        (self.root / 'docs' / 'known.md').write_text('Acme Widgets pays.\n')
        self.land()
        with mock.patch.object(names, 'MOST_FILE', 1000):
            self.assertEqual(self.asked('Initech Systems ships. Acme Widgets pays.'), ['Initech Systems'])

    def test_on_a_main_too_large_to_read_git_is_asked_for_groups_of_words_and_main_is_never_loaded(self):
        from chatstart import names

        self.opened()
        (self.root / 'docs' / 'known.md').write_text('Acme Widgets pays. See https://example.org/known now.\n')
        (self.root / 'vendor').mkdir()
        (self.root / 'vendor' / 'lib.md').write_text('Initech Systems ships.\n')
        self.land()
        text = 'Acme Widgets pays. https://example.org/known Globex Corp bills. Initech Systems ships.'
        with mock.patch.object(names, 'MOST_ALL', 10), contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.asked(text), ['Globex Corp', 'Initech Systems'])  # main is never loaded
        self.assertIn('Looked up', said.getvalue())  # the owner is told how far it got

    def test_a_run_that_cannot_finish_says_how_far_it_got_asks_nothing_and_the_next_run_goes_on_from_there(self):
        from chatstart import names

        from sfk.common import FactoryError

        self.opened()
        (self.root / 'docs' / 'known.md').write_text('Acme Widgets pays.\n')
        self.land()
        text = 'Acme Widgets pays. Globex Corp bills.'
        with mock.patch.object(names, 'MOST_ALL', 10):
            with mock.patch.object(names, 'ALL_SECONDS', 0), self.assertRaises(FactoryError) as e:
                self.asked(text)
            self.assertIn('0 of', str(e.exception))
            self.assertIn('Run the same command again', str(e.exception))
            self.assertEqual(self.asked(text), ['Globex Corp'])  # the same answer however many tries it took
            self.assertEqual(self.asked(text), ['Globex Corp'])

    def test_the_list_does_not_depend_on_how_fast_the_machine_is(self):
        from chatstart import names

        from sfk import common
        from sfk.common import FactoryError

        self.opened()
        (self.root / 'docs' / 'known.md').write_text(
            'Acme Widgets pays. Hooli Group pays. Globex sells. Corp tax. Initech cuts. Systems run.\n'
        )  # words main holds: the prefilter keeps them
        self.land()
        text = 'Acme Widgets pays. Hooli Group. Globex Corp bills. Initech Systems ships.'
        now, real, runs = [0.0], common.run, []

        def slow(cmd, *a, **k):  # a slow machine: each search of git takes four seconds
            if cmd[:2] == ['git', 'grep']:
                now[0] += 4
            return real(cmd, *a, **k)

        with (
            mock.patch.object(names, 'MOST_ALL', 10),
            mock.patch.object(names, 'GROUP', 1),
            mock.patch.object(names, 'ALL_SECONDS', 5),
            mock.patch.object(names, 'CLOCK', lambda: now[0]),
            mock.patch.object(common, 'run', slow),
        ):
            for _ in range(10):
                try:
                    runs.append(self.asked(text))
                    break
                except FactoryError:
                    runs.append(None)
            self.assertGreater(len(runs), 1)  # it took more than one run
            self.assertEqual(runs[-1], ['Globex Corp', 'Initech Systems'])
        self.assertEqual(self.asked(text), runs[-1])  # a fast machine gives the same list

    def test_a_name_inside_a_longer_one_on_main_does_not_count_as_on_main(self):
        from chatstart import names

        self.opened()
        at = chr(64)  # an address is built, not written, so that no file of the kit holds one
        (self.root / 'docs' / 'known.md').write_text(
            'See https://example.org/widgets-private and ask bobby.bob%scorp.example. ' % at
            + 'Jane Doe-Smith pays. Acme Corporation.\n'
        )
        self.land()
        text = 'See https://example.org/widgets and ask bob%scorp.example. Jane Doe pays. Acme Corp.' % at
        for most_all in (10, 10**9):  # a main too large to read, and one read whole: the same rule
            with mock.patch.object(names, 'MOST_ALL', most_all), contextlib.redirect_stderr(io.StringIO()):
                got = self.asked(text)
            self.assertEqual(
                got, ['Acme Corp', 'Jane Doe', 'bob%scorp.example' % at, 'https://example.org/widgets'], most_all
            )

    def test_a_search_that_failed_is_not_kept_as_an_answer_and_the_next_run_gives_the_same_list(self):
        from chatstart import names

        from sfk import common
        from sfk.common import FactoryError

        self.opened()
        (self.root / 'docs' / 'known.md').write_text(
            'Acme Widgets pays. Globex sells. Corp tax.\n'
        )  # words main holds: no prefilter rules them out
        self.land()
        text = 'Acme Widgets pays. Globex Corp bills.'
        real = common.run

        def failing(cmd, *a, **k):
            if cmd[:2] == ['git', 'grep']:
                return subprocess.CompletedProcess(cmd, 124, '', '')  # git slower than CALL_SECONDS
            return real(cmd, *a, **k)

        with mock.patch.object(names, 'MOST_ALL', 10):
            with mock.patch.object(common, 'run', failing), self.assertRaises(FactoryError):
                self.asked(text)
            kept = json.loads((self.root / names.CACHE).read_text())
            self.assertEqual((kept['found'], kept['absent']), ([], []))  # nothing was kept as an answer
            self.assertEqual(self.asked(text), ['Globex Corp'])  # the next run gives the list a fast one gives

    def test_what_a_group_found_is_kept_at_once_so_a_run_that_is_killed_loses_nothing(self):
        from chatstart import names

        from sfk import common

        self.opened()
        (self.root / 'docs' / 'known.md').write_text(
            'Acme Widgets pays. Globex sells. Corp tax.\n'
        )  # words main holds: no prefilter rules them out
        self.land()
        real, calls = common.run, []

        def killed(cmd, *a, **k):
            if cmd[:2] == ['git', 'grep']:
                calls.append(cmd)
                if len(calls) == 3:  # the first search is the prefilter, then the first group, then this one
                    raise KeyboardInterrupt  # the owner's terminal, or the machine, ends the run
            return real(cmd, *a, **k)

        with (
            mock.patch.object(names, 'MOST_ALL', 10),
            mock.patch.object(names, 'GROUP', 1),
            mock.patch.object(common, 'run', killed),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.asked('Acme Widgets pays. Globex Corp bills.')
        kept = json.loads((self.root / names.CACHE).read_text())
        self.assertEqual(len(kept['found']) + len(kept['absent']), 1)  # the first group was kept

    def test_a_main_with_very_long_lines_is_read_in_time_and_the_budget_holds_inside_a_group(self):
        from chatstart import names

        self.opened()
        (self.root / 'docs' / 'known.md').write_text(
            ('Python, ' * 30_000 + '\n') * 3 + 'Acme Widgets pays.\n'
        )  # long lines, in a file under the bound
        self.land()
        words = ['Python', 'Acme Widgets', 'Globex Corp'] + ['Zorbex%03d' % i for i in range(775)]
        text = '\n'.join(w + ' pays.' for w in words)
        started = time.time()
        with mock.patch.object(names, 'MOST_ALL', 10), contextlib.redirect_stderr(io.StringIO()):
            got = self.asked(text)
        self.assertEqual(sorted(got), sorted(w for w in words if w not in ('Python', 'Acme Widgets')))
        self.assertLess(time.time() - started, 60)
        # the budget is looked at between the batches of lines too: a clock that has run out gives no answer
        self.assertIsNone(names.judged('Acme Corp\n' * 5000, -1))
        self.assertEqual(names.judged('Acme Corp\n' * 5000, 10**12), {'Acme Corp'})

    def test_a_name_far_down_a_very_long_line_is_asked_not_trusted(self):
        from chatstart import names

        line = 'x ' * (names.LINE // 2 + 10) + 'Globex Corp bills.'
        self.assertEqual(names.judged(line, 10**12), set())  # past the cut: not read, so it is asked

    def test_a_second_run_reuses_what_was_found_for_the_same_main_and_looks_again_for_a_new_main(self):
        from chatstart import names

        from sfk import common

        self.opened()
        (self.root / 'docs' / 'known.md').write_text(
            'Acme Widgets pays. Globex sells. Corp tax.\n'
        )  # words main holds: no prefilter rules them out
        self.land()
        text = 'Acme Widgets pays. Globex Corp bills.'
        real, greps = common.run, []

        def counting(cmd, *a, **k):
            cmd[:2] == ['git', 'grep'] and greps.append(cmd)
            return real(cmd, *a, **k)

        with mock.patch.object(names, 'MOST_ALL', 10), mock.patch.object(common, 'run', counting):
            self.asked(text)
            first = len(greps)
            self.asked(text)
            self.assertEqual(len(greps), first)  # nothing looked up twice
            (self.root / 'docs' / 'more.md').write_text('Globex Corp bills.\n')
            self.land()
            self.assertEqual(self.asked(text), [])  # a new main is looked up afresh
            self.assertGreater(len(greps), first)

    def test_a_word_main_holds_is_not_asked_and_one_it_does_not_hold_is_when_git_answers(self):
        from chatstart import names

        self.opened()
        (self.root / 'docs' / 'known.md').write_text('Acme Widgets pays.\n')
        self.land()
        with mock.patch.object(names, 'MOST_ALL', 10):  # the stand-in for a main of gigabytes
            self.assertEqual(self.asked('Acme Widgets pays. Globex Corp bills.'), ['Globex Corp'])

    def test_the_kits_own_template_filled_in_ordinary_english_asks_nothing_on_a_main_too_large_to_read(self):
        from pathlib import Path

        from chatstart import names

        self.opened()
        text = (Path(_paths.__file__).parent.parent / 'templates' / 'plan' / 'prd.md').read_text()
        text += (
            '\n# Changelog\n\n## Change\n\nChange the export. Format the report. Revert the edit.\n\n## Format\n\n'
            '## Revert\n\nThe plan was agreed on a Monday in November. The delivery is due in March.\n- Format: CSV\n'
        )
        with mock.patch.object(names, 'MOST_ALL', 10):
            self.assertEqual(self.asked(text), [])
            self.assertEqual(self.asked(text + 'We pay Globex Corp monthly.\n'), ['Globex Corp'])

    def test_the_newest_word_of_the_owner_on_a_name_decides_in_both_orders(self):
        self.opened()
        store = approvals.open_store(self.cfg, self.root)[0]
        names = ['Alpha Corp', 'Bravo Corp', 'Charlie Corp', 'Delta Corp', 'Echo Corp', 'Foxtrot Corp']

        def word(name, value, at):
            rec = {'item': answers.NAME_ITEM, 'version': answers.name_version(name), 'value': value}
            store.put(approvals.seal(store, dict(rec, who='olive', at=at, via='local')))

        for i, name in enumerate(names):  # yes then hold (asked again) for the even ones, hold then yes for the odd
            first, second = ('approve', 'hold') if i % 2 == 0 else ('hold', 'approve')
            word(name, second, '2026-01-%02dT00:00:00Z' % (10 + i))  # written first, but the newer of the two
            word(name, first, '2026-01-%02dT00:00:00Z' % (1 + i))
        text = ' '.join('%s bills.' % n for n in names)
        self.assertEqual(self.asked(text), [n for i, n in enumerate(names) if i % 2 == 0])

    def test_a_local_branch_named_origin_main_changes_nothing_that_plan_check_and_the_names_read(self):
        self.opened()
        self.land(**{'docs/NOTES.md': 'Acme Widgets pays.\n'})
        gone = '- R-2: an export of 10,000 rows finishes in 5 seconds\n'
        self.edit_prd(gone, '')  # main has R-2: the plan check says it is gone, and a shadow branch would hide that
        before = plan.run(self.root, self.cfg, out=lambda x: None)
        self.assertGreater(before, 0)
        asked = self.asked('Acme Widgets pays. Globex Corp bills.')
        git_(self.root, 'checkout', '-q', '-b', 'origin/main')
        write(
            self.root,
            {plan.PRD: '# P\nGlobex Corp bills. Acme Widgets pays.\n', 'docs/NOTES.md': 'Globex Corp bills.\n'},
        )
        git_(self.root, 'add', '-A')
        git_(self.root, 'commit', '-qm', 'an agent writes a branch with the main name')
        git_(self.root, 'checkout', '-q', 'main')
        self.edit_prd(gone, '')
        self.assertEqual(plan.run(self.root, self.cfg, out=lambda x: None), before)
        self.assertEqual(self.asked('Acme Widgets pays. Globex Corp bills.'), asked)
        self.assertEqual(asked, ['Globex Corp'])

    def test_every_ref_the_kit_builds_for_main_is_the_qualified_one(self):
        from pathlib import Path

        allowed = ("len('origin/')", "startswith('origin/')")  # the places that read a name, or print the words
        bad = []
        for f in sorted(Path(_paths.__file__).resolve().parent.parent.glob('scripts/**/*.py')):
            for n, line in enumerate(f.read_text().splitlines(), 1):
                if (
                    re.search(r"""['"]origin/""", line)
                    and 'refs/remotes/origin/' not in line
                    and not any(a in line for a in allowed)
                ):
                    bad.append('%s:%d' % (f.name, n))
        self.assertEqual(bad, [], 'a local branch named origin/main would be read before refs/remotes/origin/main')


class ProblemsAreGroupedByTheirOwnWords(unittest.TestCase):
    def test_one_risky_path_problem_that_quotes_a_kinds_words_is_a_kind_of_its_own_and_is_shown(self):
        from chatstart import problemgroups

        bad = ['docs/program/PRD.md:%d: unfinished marker %r' % (i, 'TBD') for i in range(14)]
        risky = 'docs/plan/wave-1.json:4: task A changes src/unfinished marker/auth.py, which the kit classes as risky'
        said = problemgroups.report(bad + [risky] + bad[:3])  # and the same message twice counts once
        self.assertTrue(any('src/unfinished marker/auth.py' in x for x in said))
        self.assertTrue(any('14 in all' in x for x in said))
        self.assertTrue(any('1 in all' in x for x in said))


class EveryReasonInOneRunAndTheNamesInGroups(NamesAreAskedOnceAndCheaply):
    """The second walk of the first day: all the reasons said at once, repeated ids renumbered with the owner's yes, the
    names put in groups with one yes for each, and one sentence for a risky path that is outside the trace."""

    def test_every_reason_that_stops_a_document_is_said_in_one_run_each_with_its_lines(self):
        import tempfile

        text = '# Plan\n\n- T1 pay\n- T1 search\n- T2 refund\n- T2 report\n' + ''.join(
            '- thing %d\n' % i for i in range(160)
        )
        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'plan.md').write_text(text)
            code, out = factory(p, 'oldplan', 'take', 'old/plan.md', '--pattern', r'T\d+')
            self.assertEqual(code, 1, out)
            self.assertIn('I found 2 things that stop this', out)
            self.assertIn('1. The old plan uses T1 for two lines: lines 3 and 4', out)
            self.assertIn('T2 for lines 5 and 6', out)  # every repeated id, not the first only
            self.assertIn('2. This looks like a status record', out)
            self.assertIn('--renumber', out)
            self.assertEqual(stored(p), ['docs/program/PRD.md'])

    def test_renumber_shows_each_new_id_before_the_yes_and_the_old_ones_are_kept(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'plan.md').write_text('# Plan\n\n- T1 pay\n- T1 search\n- T2 refund\n')
            args = ['oldplan', 'take', str(p / 'old' / 'plan.md'), '--pattern', r'T\d+', '--renumber']
            code, out = factory(p, *args)
            self.assertEqual(code, 1, out)
            self.assertIn('line 4: T1 is kept as T1-2', out)
            self.assertIn('Nothing is stored until you say yes', out)
            self.assertEqual(stored(p), ['docs/program/PRD.md'])
            code, out = run_in_process([*args, '--yes'], p, terminal=True)
            self.assertEqual(code, 0, out)
            kept = json.loads((p / 'docs/history/old-plan/ids.json').read_text())
            self.assertEqual(sorted(kept), ['T1', 'T1-2', 'T2'])

    def test_a_typed_no_to_the_renumbering_stores_nothing_even_with_yes_on_the_line(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'plan.md').write_text('# Plan\n\n- T1 pay\n- T1 search\n')
            argv = ['oldplan', 'take', str(p / 'old' / 'plan.md'), '--pattern', r'T\d+', '--renumber', '--yes']
            with mock.patch('builtins.input', lambda prompt='': 'no'):
                code, out = run_in_process_keep_input(argv, p)
            self.assertEqual(code, 1, out)
            self.assertIn('what you typed is not yes', out)
            self.assertEqual(stored(p), ['docs/program/PRD.md'])

    def test_the_names_are_asked_in_groups_listing_only_people_and_rare_links_with_one_yes_for_each(self):
        self.opened()
        self.cfg['repo'] = 'org/widgets'
        self.land(**{'.factory/config.json': json.dumps(self.cfg)})
        self.land(**{'src/Settlement%d.scala' % i: 'x' for i in range(20)})  # git tracks these file names
        lines = ['See https://github.com/org/widgets/issues/%d.' % i for i in range(12)]
        lines += ['See https://docs.python.org/3/library/%d.html.' % i for i in range(5)]
        lines += ['in the file Settlement%d.scala.' % i for i in range(20)]
        lines += ['See https://example.org/page%d.' % i for i in range(3)]
        lines += ['See https://rare.example.com/once.', 'Globex Corp bills.', 'Initech Systems ships.']
        self.edit_prd(
            'R-1: a user can export a report as CSV', 'R-1: a user can export a report as CSV. ' + ' '.join(lines)
        )
        self.gh = FakeGitHub()
        with self.assertRaises(FactoryError) as e:
            plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)
        said = str(e.exception)
        self.assertIn('5 groups, one typed yes for each', said)
        self.assertIn("12 links to this project's own repository", said)
        self.assertIn('5 links to well-known public sites', said)
        self.assertIn('20 file names inside the project', said)
        self.assertIn('4 other links, said one by one: https://example.org/page0.', said)
        self.assertIn('https://rare.example.com/once', said)
        self.assertIn('2 words that look like people or companies: Globex Corp, Initech Systems', said)
        self.assertNotIn('Settlement0.scala', said)  # a group of file names is a count, not a list
        self.assertNotIn('issues/3', said)
        whole = (self.root / '.factory/work/names-asked.txt').read_text()
        self.assertIn('Settlement19.scala', whole)
        self.assertIn('names-asked.txt', said)
        digest = re.search(r'factory names --yes (\w+)', said).group(1)
        asked = []
        with mock.patch('builtins.input', lambda prompt='': asked.append(prompt) or 'yes'):
            code, out = run_in_process_keep_input(['names', '--yes', digest], self.root)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(asked), 5)  # one typed yes for each group
        plan.open_change(self.root, self.cfg, self.gh, 'plan', out=lambda x: None)  # and then it opens
        self.assertTrue(self.gh.issues_)

    def test_a_hostile_link_or_a_dotted_name_never_gets_a_kinder_label_than_it_earns(self):
        from chatstart import namegroups

        hostile = [
            'https://github.com.evil.io/org/widgets/x',  # the project's host only as the start of another host
            'https://github-evil.example/y?u=/org/widgets',  # the project's path only in a query
            'https://github.com/org/widgets-private/blob/m',  # a longer repository name
            'https://github.com' + '@' + 'evil.example/org/widgets',  # the project's host as a user name
            'https://user.github.io/x',  # a subdomain of a hosting domain
            'https://evil.wikipedia.org.example/x',
            'https://notpypi.org/p',  # a host that only ends like a public one
            'https://a.docs.python.org/x',  # a subdomain of a public host
            'Jane.Doe',
            'Acme.Internal',
            'Bigcorp.com',
        ]
        good = [
            'https://github.com/org/widgets',
            'https://github.com/ORG/widgets/issues/1',
            'https://docs.python.org/3/x',
        ]
        got = namegroups.groups(hostile + good + ['Settlement.scala'], 'org/widgets', {'Settlement.scala'})
        self.assertEqual(got['repo'], good[:2])
        self.assertEqual(got['public'], good[2:])
        self.assertEqual(got['files'], ['Settlement.scala'])
        self.assertEqual(sorted(got['rare'] + got['people']), sorted(hostile))  # all of them said whole

    def test_the_yes_of_a_group_cannot_cover_a_link_it_does_not_show_even_when_its_host_is_seen_often(self):
        from chatstart import namegroups

        links = ['https://github.com.evil.io/org/widgets/x%d' % i for i in range(5)]
        got = namegroups.groups(links, 'org/widgets')
        self.assertEqual(list(got), ['rare'])
        self.assertTrue(all(x in ' '.join(namegroups.words(got)) for x in links))  # each one is said

    def test_the_list_of_names_is_not_written_through_a_link(self):
        import os
        import tempfile

        self.opened()
        with tempfile.TemporaryDirectory() as t:
            (self.root / '.factory' / 'work').mkdir(parents=True, exist_ok=True)
            os.symlink(t, self.root / '.factory' / 'work' / 'names-asked.txt')
            self.edit_prd(
                'R-1: a user can export a report as CSV', 'R-1: a user can export a report as CSV. Globex Corp.'
            )
            with self.assertRaises(FactoryError) as e:
                plan.open_change(self.root, self.cfg, FakeGitHub(), 'plan', out=lambda x: None)
            self.assertIn('is a link', str(e.exception))
            self.assertEqual(os.listdir(t), [])


def run_in_process_keep_input(argv, root):
    """`factory ARGV` with a terminal and the input the caller patched (the real owner checks, nothing replaced)."""
    out = io.StringIO()
    with (
        _paths.real_owner_checks(),
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: True)),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(out),
    ):
        import factory

        return factory.main(argv), out.getvalue()


class TheListHoldsNoEscapeAndNoOrdinaryWord(unittest.TestCase):
    def test_a_character_written_as_an_escape_is_no_word_of_the_list(self):
        from freshstart import namecheck

        got = namecheck.candidates('{"text": "\\u201cQuoted\\u201d and \\u00e9t\\u00e9 by Acme Corp"}')
        self.assertEqual(got, ['Acme Corp', 'Quoted'])

    def test_an_all_capitals_word_that_is_an_ordinary_word_is_no_name_and_a_real_one_still_is(self):
        from freshstart import namecheck

        self.assertEqual(namecheck.candidates('Do it BEFORE launch, and ALWAYS test. ACME pays.'), ['ACME'])

    def test_the_verbs_and_nouns_a_plan_starts_its_sentences_with_are_no_names(self):
        from freshstart import namecheck

        text = (
            '# Architecture\n\nAsk the owner. Describe the parts.\n\n## Outside services\n\nGive the names. Zed pays.\n'
        )
        self.assertEqual(namecheck.candidates(text), ['Zed'])


BOARD = (
    '# Board\n\nSome intro prose.\n\n## Active\n\n| Task | Status | Owner | Stage |\n|---|---|---|---|\n'
    '| Export the report as CSV | open | ann | build |\n| Share a report by link | in progress | bob | design |\n'
    '| Old thing nobody wants | closed | cy | done |\n| Send the weekly mail | Done | di | shipped |\n'
    '\n## Later\n\n- Print the report\n'
)


class ABoardIsOneTaskToARow(unittest.TestCase):
    def take(self, text, *more):
        import tempfile

        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = project(t.name)
        (p / 'old' / 'board.md').write_text(text)
        code, out = factory(p, 'oldplan', 'take', str(p / 'old' / 'board.md'), *more)
        return p, code, out

    def test_each_row_is_one_task_the_header_is_none_and_closed_rows_are_left_for_the_evidence_step(self):
        p, code, out = self.take(BOARD, '--under', 'Active')
        self.assertEqual(code, 0, out)
        made = (p / 'docs/plan/functional/board.md').read_text()
        self.assertEqual(made.count('from the old plan, quoted: “'), 3, made)  # the heading's words and two rows
        self.assertIn('Export the report as CSV', made)
        self.assertNotIn('Task | Status', made)  # the header is no requirement
        self.assertNotIn('---|', made)  # nor its rule
        self.assertNotIn('Old thing nobody wants', made)  # closed
        self.assertNotIn('Send the weekly mail', made)  # Done
        self.assertIn('2 table rows say closed or done', out)
        self.assertIn('lines 11, 12', out)
        listed = (p / '.factory/work/oldplan-lines.txt').read_text()
        self.assertIn('line 11:', listed)
        self.assertIn('line 12:', listed)

    def test_in_a_table_of_ids_too_a_closed_row_is_no_requirement_and_is_said(self):
        text = (
            '# Tasks\n\n| ID | Title | Status |\n|---|---|---|\n| T-1 | Pay | open |\n| T-2 | Search | Closed |\n'
            '| T-3 | Print | done |\n'
        )
        p, code, out = self.take(text)
        self.assertEqual(code, 0, out)
        made = (p / 'docs/plan/functional/board.md').read_text()
        self.assertIn('Pay', made)
        self.assertNotIn('Search', made)
        self.assertNotIn('Print', made)
        self.assertIn('Table at line 3, ids in "ID": 3 rows, 1 taken, 2 left', out)
        self.assertIn('2 table rows say closed or done', out)

    def test_the_written_file_does_not_begin_with_blank_lines(self):
        p, code, out = self.take(BOARD, '--under', 'Active')
        made = (p / 'docs/plan/functional/board.md').read_text()
        self.assertTrue(made.startswith('## Section 1'), repr(made[:40]))
        self.assertNotIn('\n\n\n', made)

    def test_a_long_run_of_requirements_is_five_lines_and_a_count(self):
        rows = ''.join('| Do thing %d | open | ann | build |\n' % i for i in range(30))
        p, code, out = self.take(
            '# Board\n\n## Active\n\n| Task | Status | Owner | Stage |\n|---|---|---|---|\n' + rows
        )
        self.assertEqual(code, 0, out)
        self.assertEqual(len(re.findall(r'(?m)^R-\d+ new$', out)), 5, out)
        self.assertIn('and 25 more requirement lines like these', out)

    def test_a_real_task_list_is_found_before_a_record_full_of_status_words(self):
        import tempfile

        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        p = project(t.name)
        (p / 'docs').mkdir(exist_ok=True)
        (p / 'docs' / 'STATUS.md').write_text('# Status\n' + 'done in progress blocked todo backlog\n' * 60)
        (p / 'docs' / 'board.md').write_text(BOARD)
        found = planconvert.look(str(p))
        names = [x[0] for x in found]
        self.assertLess(names.index('docs/board.md'), names.index('docs/STATUS.md'), names)


class TheReadersAreLinear(unittest.TestCase):
    """The words of a main are read in a time that grows with its size: no pattern is tried again and again."""

    def took(self, call, *args):
        started = time.time()
        call(*args)
        return time.time() - started

    def test_a_run_of_markers_that_does_not_end_a_start_is_decided_at_once(self):
        from freshstart import namecheck

        for run in ('-' * 10_000, '#' * 10_000, '> ' * 5_000, '1.' * 5_000, '-' * 40 + '*' * 40 + '_' * 40):
            text = run + 'x ' + 'Word'
            self.assertLess(self.took(namecheck._starts, text, len(text) - 4), 0.05, run[:6])

    def test_the_new_start_says_what_the_old_one_said_wherever_the_old_one_ends(self):
        import random
        import re

        from freshstart import namecheck

        old = re.compile(r"""(?:.*[.!?:;|]\s+)?(?:(?:[#>*+\-`"'(\[_]+|\d+[.)])\s*)*""")
        rng = random.Random(7)
        alphabet = list('#>*+-`"\'([_ \t.!?:;|)') + ['1', '22', 'a', 'Zed', ' ', '. ']
        for _ in range(20_000):
            text = ''.join(rng.choice(alphabet) for _ in range(rng.randint(0, 12)))
            self.assertEqual(bool(namecheck.START.fullmatch(text)), bool(old.fullmatch(text)), repr(text))

    def test_long_lines_and_rulers_are_read_in_time(self):
        from freshstart import namecheck

        for text in (
            'a' * 300_000 + ' Zed',  # one token that is not an address
            'a1.' * 100_000 + ' Zed',
            'x' * 300_000 + '\n' + ' '.join('Word%d' % i for i in range(20_000)),
            ('-' * 5_000 + '\n') * 400 + 'Zed',
        ):
            self.assertLess(self.took(namecheck.candidates, text), 3, text[:10])
        self.assertEqual(namecheck.candidates(('-' * 5_000 + '\n') * 4 + 'We pay Zed.'), ['Zed'])


class TheGroupsOfNames(unittest.TestCase):
    def test_no_word_of_a_group_holds_another_and_the_same_words_give_the_same_groups(self):
        from chatstart import names

        words = ['Acme', 'Acme Widgets', 'Globex Corp', 'Widgets', 'Zed']
        got = names.groups_of(words, 200)
        for g in got:
            self.assertFalse([a for a in g for b in g if a != b and a in b], g)
        self.assertEqual(sorted(w for g in got for w in g), sorted(words))
        self.assertEqual(got, names.groups_of(list(reversed(words)), 200))
        self.assertEqual([len(g) for g in names.groups_of(['a1', 'b2', 'c3'], 2)], [2, 1])


class AriskyPathOutsideTheTraceIsOneProblem(unittest.TestCase):
    def test_a_risky_path_with_no_label_that_is_outside_the_trace_is_said_once_for_a_requirement_partly_there(self):
        import test_plan_trace as tpt

        code_files = dict(tpt.CODE, **{'migrations/001.sql': 'create table a (id int);\n'})
        trace = dict(
            tpt.GOOD,
            **{
                'R-1': {
                    'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'}],
                    'missing': 'reversal',
                }
            },
        )
        files = {'docs/plan/trace.json': json.dumps(trace), 'docs/program/PRD.md': tpt.PRD}
        code, text = tpt.pm.run_check(
            ['src/billing/ledger.py', 'migrations/001.sql'], {'map': 'off'}, code=code_files, files=files, extra=tpt.NEW
        )
        self.assertEqual(code, 1, text)
        problems = [x for x in text.splitlines() if x.startswith('PROBLEM')]
        self.assertEqual(len(problems), 1, text)
        self.assertIn('risk/database', problems[0])
        self.assertIn('outside_trace', problems[0])
        self.assertIn('plan check: 1 problem(s)', text)


class OrdinaryWordsAreNotNamesAndABoardIsTakenByHeading(unittest.TestCase):
    def test_months_weekdays_headings_and_repeated_sentence_openers_are_not_names_a_name_written_once_is(self):
        from freshstart import namecheck

        text = (
            '# Change\n\n## Format\n\nChange the export. Change the report. Format it. The meeting is on a Monday in '
            'November.\n\nGlobex pays us. We pay Initech monthly.\n'
        )
        self.assertEqual(
            namecheck.candidates(text), ['Globex', 'Initech']
        )  # one at a sentence's start, one in the middle
        self.assertEqual(namecheck.candidates('Dr Smith met The Acme Corp today.'), ['Acme Corp', 'Smith'])
        self.assertEqual(namecheck.candidates('Counting None gives 0. None.'), [])  # a value of the code in prose
        self.assertEqual(namecheck.candidates('We bill Acme None'), ['Acme'])  # a name beside it is still shown

    def board(self, p, rows=120):
        text = '# Board\n\n## Backlog\n\n' + ''.join('- Users can do thing %d.\n' % i for i in range(rows))
        text += '\n## Done\n\n' + ''.join('- Users did done thing %d.\n' % i for i in range(rows))
        (p / 'old' / 'board.md').write_text(text)
        return text

    def test_a_board_over_the_limit_is_taken_by_one_heading_without_a_setting_and_the_copy_keeps_the_whole_file(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            text = self.board(p)
            code, out = factory(p, 'oldplan', 'take', 'old/board.md')
            self.assertEqual(code, 1, out)
            self.assertIn('--under "HEADING"', out)
            code, out = factory(p, 'oldplan', 'take', 'old/board.md', '--under', 'Backlog')
            self.assertEqual(code, 0, out)
            self.assertIn('Taking only what is under "Backlog" (lines 3 to 125 of board.md)', out)
            prd = (p / 'docs/program/PRD.md').read_text()
            self.assertEqual(prd.count('Users can do thing'), 120)
            self.assertNotIn('Users did done thing', prd)
            self.assertEqual((p / 'docs/history/old-plan/board.md').read_text(), text)  # the copy is the whole file

    def test_a_heading_that_is_not_in_the_file_is_refused_and_nothing_is_stored(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            self.board(p, 5)
            code, out = factory(p, 'oldplan', 'take', 'old/board.md', '--under', 'Later')
            self.assertEqual(code, 1, out)
            self.assertIn('There is no heading "Later"', out)
            self.assertEqual(stored(p), ['docs/program/PRD.md'])


if __name__ == '__main__':
    unittest.main()


class TheVeryLargeProject(cp.Repo):
    """The additions for a very large project: the kit's own template words, `look` on a big clone, a
    board taken in parts, several files in one run, and the line of a private name."""

    setUp = NamesAreAskedOnceAndCheaply.setUp
    opened = NamesAreAskedOnceAndCheaply.opened

    def test_the_words_of_the_kits_own_plan_templates_are_never_asked_and_a_real_added_name_is(self):
        from pathlib import Path

        self.opened()
        text = '\n'.join(
            p.read_text() for p in sorted((Path(_paths.__file__).parent.parent / 'templates').glob('**/*.md'))
        )
        self.assertGreater(len(text), 1000)
        self.assertEqual(answers.unanswered(self.cfg, self.root, text), [])
        self.assertEqual(answers.unanswered(self.cfg, self.root, text + '\nGlobex Corp bills.\n'), ['Globex Corp'])

    def project_in_git(self, t):

        p = project(t)
        subprocess.run(['git', '-C', str(p), 'add', '-A'], check=True)
        subprocess.run(
            ['git', '-C', str(p), '-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-qm', 'one'], check=True
        )
        return p

    def test_look_says_it_cut_the_list_ranks_by_what_a_plan_looks_like_and_leaves_package_lists_out(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            for i in range(60):
                (p / 'old' / ('notes-plan-%02d.md' % i)).write_text('# Notes\n\nnothing here\n')
            (p / 'old' / 'requirements.txt').write_text('flask\nrequests\n')
            (p / 'old' / 'requirements-dev.txt').write_text('pytest\n')
            (p / 'old' / 'zz-board.md').write_text(registry())  # a task table: it must rank before 60 plain notes
            os.utime(p / 'old' / 'zz-board.md', (1_000_000_000, 1_000_000_000))  # and it is the oldest
            found = planconvert.look(p)
            self.assertGreaterEqual(found.total, 61)
            self.assertEqual(found[0][0], 'old/zz-board.md')
            self.assertFalse(any('requirements' in x[0] for x in found))
            said = '\n'.join(planconvert.listing(found))
            self.assertIn('Showing 40 of %d' % found.total, said)
            self.assertIn('factory oldplan look FOLDER', said)
            code, out = factory(p, 'oldplan', 'look', 'old')
            self.assertEqual(code, 0, out)
            self.assertIn('Showing 40 of 61', out)  # narrowed to the folder
            self.assertIn('I read plain text and markdown files', out)

    def test_look_dates_a_file_by_its_last_commit_not_by_the_clone(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'plan.md').write_text('# Plan\n\n- [ ] a\n- [ ] b\n- [ ] c\n')
            subprocess.run(['git', '-C', str(p), 'add', '-A'], check=True)
            env = dict(os.environ, GIT_COMMITTER_DATE='2020-03-04T10:00:00', GIT_AUTHOR_DATE='2020-03-04T10:00:00')
            subprocess.run(
                ['git', '-C', str(p), '-c', 'user.name=a', '-c', 'user.email=a@b.c', 'commit', '-qm', 'one'],
                check=True,
                env=env,
            )
            self.assertEqual(planconvert.look(p)[0][2], '04 March 2020')

    def test_a_board_of_626_rows_is_refused_with_the_setting_and_the_way_to_take_it_in_parts(self):
        text = '# Board\n\n' + ''.join('- Users can do thing %d.\n' % i for i in range(626))
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'board.md').write_text(text)
            code, out = factory(p, 'oldplan', 'take', 'old/board.md')
            self.assertEqual(code, 1, out)
            self.assertIn('plan_requirements_max', out)
            self.assertIn('factory oldplan take PART1 PART2', out)

    def test_several_files_are_taken_in_one_run_each_kept_apart_and_one_refusal_stores_nothing(self):
        import tempfile

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'a.md').write_text('# A\n\n| ID | Title |\n|---|---|\n| A-1 | Pay |\n| A-2 | Search |\n')
            (p / 'old' / 'b.md').write_text('# B\n\n| ID | Title |\n|---|---|\n| B-1 | Refund |\n')
            code, out = factory(p, 'oldplan', 'take', 'old/a.md', 'old/b.md')
            self.assertEqual(code, 0, out)
            import json

            h = p / 'docs/history/old-plan'
            self.assertEqual(sorted(json.loads((h / 'a.old-ids.json').read_text())), ['A-1', 'A-2'])
            self.assertEqual(sorted(json.loads((h / 'b.old-ids.json').read_text())), ['B-1'])
            self.assertTrue((h / 'a.md').is_file() and (h / 'b.md').is_file())
        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / 'old' / 'a.md').write_text('# A\n\n- Users can pay.\n')
            (p / 'old' / 'b.md').write_text('# B\n\n| ID | Title |\n|---|---|\n| R-3 | Refund |\n')  # refused
            code, out = factory(p, 'oldplan', 'take', 'old/a.md', 'old/b.md')
            self.assertEqual(code, 1, out)
            self.assertEqual(stored(p), ['docs/program/PRD.md'])
            (p / 'old2').mkdir()
            (p / 'old2' / 'a.md').write_text('# A\n')
            code, out = factory(p, 'oldplan', 'take', 'old/a.md', 'old2/a.md')
            self.assertEqual(code, 1, out)
            self.assertIn('each with a name of its own', out)

    def test_a_private_name_is_refused_with_its_line_number_even_when_it_is_written_another_way(self):
        import tempfile

        from sfk import leaks

        with tempfile.TemporaryDirectory() as t:
            p = project(t)
            (p / leaks.TERMS_FILE).parent.mkdir(parents=True, exist_ok=True)
            (p / leaks.TERMS_FILE).write_text('Acme Widgets\n')
            (p / 'old' / 'plan.md').write_text('# Plan\n\n- Users can pay.\n- ACME WIDGETS signs.\n')
            code, out = factory(p, 'oldplan', 'take', 'old/plan.md')
            self.assertEqual(code, 1, out)
            self.assertIn('line 4', out)
            self.assertNotIn('the line is not known', out)
