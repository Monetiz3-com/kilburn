"""Three quality limits the 0.9.2 build lifts, written as tests before the build (docs/program/BUILD-0.9.2-Q.md): KI-12
(an acceptance line must name what decides it), KI-41 (each row of a table in a functional specification is its own
requirement) and KI-30 (a name a spec cites, and a line a trace quotes, are held to the code map's lookup where it has
an answer). A test marked `expectedFailure` fails today for the reason its name gives and carries the issue's id: the
build removes the mark in the change that fixes the fault (a mark whose test passes is reported as an unexpected
success). A test without the mark is a control: it passes today and must pass after the build. No product code here."""

import json
import re
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from test_w17_limits import project_with, run

from helpers import repo_with_origin
from repo_helpers import git_
from sfk import codemap, plan, tasks, trace
from sfk.common import DEFAULTS

KIT = Path(__file__).resolve().parent.parent


# ---- KI-12: every acceptance line names what decides it (refused on the spec side, a note on the plan side)
def wave_with(*lines):
    return tp.plan_dir(**{'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'], acceptance=list(lines))])})


def example_spec(acceptance, tests=('test_a.sh',)):
    """A spec in a project tree: the shipped example's manifest, a contract whose `## Acceptance` section holds
    `acceptance`, and the files `tests` under tests/acceptance/T9/."""
    root = Path(tempfile.mkdtemp())
    d = root / 'docs' / 'tasks' / 'T9'
    d.mkdir(parents=True)
    m = json.loads((KIT / 'templates' / 'task' / 'EXAMPLE' / 'task.json').read_text())
    m['id'] = 'T9'
    (d / 'task.json').write_text(json.dumps(m))
    (d / 'contract.md').write_text('# T9\n\nWhat it does.\n\n## Acceptance\n%s\n' % acceptance)
    for t in tests:
        (root / 'tests' / 'acceptance' / 'T9').mkdir(parents=True, exist_ok=True)
        (root / 'tests' / 'acceptance' / 'T9' / t).write_text('exit 0\n')
    return d


class KI12APlanLineIsANoteNotARefusal(unittest.TestCase):
    """A named test does not exist yet when a plan is written, so on the plan side a line that names nothing is a note
    on the page, behind the setting `plan_acceptance` ("note" by default, "refuse" when the owner chooses it)."""

    def test_a_plan_line_that_names_nothing_that_decides_it_is_a_note_with_its_line_and_the_plan_still_passes(self):
        notes = []
        self.assertEqual(plan.check(wave_with('shows the total'), notes=notes), [])
        self.assertTrue(any('its one acceptance line names no test, command or check' in n for n in notes), notes)

    def test_with_the_setting_on_refuse_the_same_line_is_refused_naming_the_line(self):
        cfg = dict(DEFAULTS, plan_acceptance='refuse')
        out = plan.check(wave_with('shows the total'), cfg=cfg)
        self.assertTrue(any('acceptance line 1' in p and 'decides it' in p for p in out), out)

    def test_a_plan_line_that_names_its_test_passes_with_no_note(self):
        notes = []
        self.assertEqual(
            plan.check(wave_with('`python3 -m unittest tests.test_total` shows 5 tests ok'), notes=notes), []
        )
        self.assertFalse([n for n in notes if 'decides' in n], notes)

    def test_the_readable_rule_still_refuses_a_line_with_nothing_to_see(self):
        out = plan.check(wave_with('the page looks fine'))
        self.assertTrue(any('acceptance line 1' in p and 'no number' in p for p in out), out)


class KI12ASpecLineNamesWhatDecidesIt(unittest.TestCase):
    def test_a_spec_line_that_names_nothing_is_refused_with_its_line(self):
        out = tasks.lint_dir(example_spec('- the page looks fine\n- tests/acceptance/T9/test_a.sh shows 1\n'))
        bad = [p for p in out if 'decides it' in p]
        self.assertEqual(len(bad), 1, out)
        self.assertIn('the page looks fine', bad[0])
        self.assertNotIn('test_a.sh', bad[0])

    def test_a_spec_line_that_names_a_test_the_spec_does_not_hold_is_refused(self):
        out = tasks.lint_dir(example_spec('- tests/acceptance/T9/test_gone.sh shows 1\n'))
        self.assertTrue(any('test_gone.sh' in p and 'is not in the spec' in p for p in out), out)

    def test_a_spec_whose_lines_name_a_test_it_holds_or_a_command_passes(self):
        text = '- tests/acceptance/T9/test_a.sh exits 0\n- `sh tests/acceptance/T9/test_a.sh` exits 0\n'
        self.assertEqual(tasks.lint_dir(example_spec(text)), [])


# ---- KI-41: each row of a table is its own requirement
BASE = '# Pricing\n\n## Tiers\n\nThe price depends on the tier.\n\n- A gold customer pays 5 percent less.\n'
HEAD = '\n| Tier | Discount |\n|------|----------|\n'
THREE = HEAD + '| Gold | 5% |\n| Silver | 2% |\n| Bronze | 1% |\n'


class KI41EachRowIsARequirement(unittest.TestCase):
    def setUp(self):
        self.root = project_with({})
        self.spec = Path(self.root) / 'given' / 'pricing.md'
        self.spec.parent.mkdir()

    def ids(self, text):
        self.spec.write_text(text)
        return run(self.root, 'plan', 'ids', str(self.spec))[1]

    def prd(self):
        return (Path(self.root) / plan.PRD).read_text()

    def id_of(self, word):
        found = [m.group(1) for x in self.prd().splitlines() if word in x for m in [re.match(r'- (R-\d+)', x)] if m]
        return found[0] if found else None

    def test_a_table_gives_one_requirement_for_each_row_and_none_for_the_header(self):
        said = self.ids(BASE + THREE)
        self.assertIn('plan ids: 5 requirement(s)', said)
        (line,) = [x for x in self.prd().splitlines() if 'Silver' in x]
        self.assertNotIn('Gold', line)
        self.assertNotIn('Bronze', line)

    def test_a_row_edited_changes_that_row_alone(self):
        self.ids(BASE + THREE)
        gold, bronze, bullet = self.id_of('Gold | 5%'), self.id_of('Bronze'), self.id_of('A gold customer')
        said = self.ids((BASE + THREE).replace('Silver | 2%', 'Silver | 3%'))
        self.assertEqual(len(re.findall(r'R-\d+ changed', said)), 1, said)
        self.assertEqual(
            (self.id_of('Gold | 5%'), self.id_of('Bronze'), self.id_of('A gold customer')), (gold, bronze, bullet)
        )
        self.assertNotEqual(self.id_of('Silver'), gold)  # the row has an id of its own
        self.assertIn('3%', [x for x in self.prd().splitlines() if 'Silver' in x][0])

    def test_a_row_put_first_leaves_the_ids_of_the_rows_it_did_not_touch(self):
        self.ids(BASE + THREE)
        silver, gold = self.id_of('Silver'), self.id_of('Gold | 5%')
        said = self.ids(BASE + HEAD + '| Platinum | 9% |\n| Gold | 5% |\n| Silver | 2% |\n| Bronze | 1% |\n')
        self.assertEqual((self.id_of('Silver'), self.id_of('Gold | 5%')), (silver, gold))
        self.assertEqual(said.count(' new'), 1, said)

    def test_a_table_made_by_the_code_before_the_change_is_left_as_it_is_when_nothing_changed(self):
        """The upgrade's control: a spec whose table already has its id, run again with no edit, changes no line."""
        self.ids(BASE + THREE)
        before = self.prd()
        said = self.ids(BASE + THREE)
        self.assertEqual(self.prd(), before)
        self.assertNotRegex(said, r'R-\d+ (new|changed|retired)')

    def test_the_sentence_beside_a_table_keeps_its_id_when_the_table_is_edited(self):
        self.ids(BASE + THREE)
        bullet = self.id_of('A gold customer')
        self.ids((BASE + THREE).replace('Silver | 2%', 'Silver | 3%'))
        self.assertEqual(self.id_of('A gold customer'), bullet)


class KI41AnUpgradedPlanStaysInUse(unittest.TestCase):
    """The state the upgrade makes: a whole-table requirement (R-1) that is live and served, and a row of its table
    (R-3, marked `row of R-1`). `plan check` reads it as served by the tasks of R-1, and `queue.plan_in_use_problems`
    (what stops a whole queue) says nothing. Built by hand: the upgrade itself is the build."""

    ROW = '- R-3: Tier: Silver | Discount: 2% (spec: docs/plan/functional/p.md > A > B #3; row of R-1)\n'
    END = '<!-- factory-requirements:end -->'

    def files(self, prd):
        wave = tp.wave([tp.task('A', ['R-1', 'R-2'])])
        return {
            'docs/plan/requirement.md': tp.REQUIREMENT,
            plan.PRD: prd,
            'docs/plan/wave-1.json': wave,
            'README.md': tp.README,
        }

    def live(self):
        return tp.PRD.replace(self.END, self.ROW + self.END)

    def retired(self):
        return self.live().replace('- R-1: a user', '- R-1 (retired): a user')

    def test_a_row_of_a_live_served_table_counts_as_served_by_the_tasks_of_the_table(self):
        d = tp.plan_dir(**{plan.PRD: self.live(), 'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'])])})
        out = ' | '.join(plan.check(d))
        self.assertNotIn('R-3 has no task', out)
        self.assertNotIn('R-3 comes from a functional spec and has no trace', out)

    def test_the_queue_pass_on_an_upgraded_main_says_nothing(self):
        from sfk import queue

        tmp, root = repo_with_origin()
        for name, text in self.files(self.live()).items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'plan')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertEqual(queue.plan_in_use_problems(root, dict(DEFAULTS)), [])

    def test_a_retired_table_still_cited_by_a_task_is_a_split_with_one_sentence_and_no_refusal(self):
        notes = []
        d = tp.plan_dir(**{plan.PRD: self.retired(), 'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'])])})
        out = plan.check(d, notes=notes)
        self.assertEqual([p for p in out if 'R-1' in p or 'R-3' in p], [], out)
        self.assertTrue(
            any('R-1 was split into R-3' in n and 'name them when you next replan' in n for n in notes), notes
        )


class KI41ALegacyTablesRowEditReopensItsCardsOnce(unittest.TestCase):
    """Q1: the signature of a card is read from the PRD LINE of each requirement it serves, so a row edit reopens the
    cards of the legacy table only if the legacy line itself changes in the same plan change. The design rewrites it
    with a counter in its `(spec: ...)` tail (`edits N`); a frozen line would miss the edit silently. Through
    `plan.requirement_signature` and `flow.requirements_changed` on a real repository."""

    LEGACY = '- R-1: a user can export a report as CSV (spec: docs/plan/functional/p.md > A > B #2)\n'
    ROW = '- R-3: Tier: Silver | Discount: %s (spec: docs/plan/functional/p.md > A > B #3; row of R-1)\n'

    def land(self, root, legacy, silver):
        prd = tp.PRD.replace('- R-1: a user can export a report as CSV\n', legacy).replace(
            '<!-- factory-requirements:end -->', silver + '<!-- factory-requirements:end -->'
        )
        files = {plan.PRD: prd, 'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'])])}
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'plan %s' % silver[-12:])
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        return plan.requirement_signature(root, 'origin/main', dict(DEFAULTS), 'wave-1/A')

    def test_a_legacy_line_that_changes_with_the_row_edit_is_reopened_once_and_then_not_again(self):
        from sfk import flow

        tmp, root = repo_with_origin()
        built = self.land(root, self.LEGACY, self.ROW % '2%')  # the card is built under this
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': built}, 'reqs': built}), [])
        edited = self.land(root, self.LEGACY.replace('#2)', '#2; edits 1)'), self.ROW % '3%')  # the row edit
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': built}, 'reqs': edited}), ['R-1'])
        # the card was reopened and keeps the new signature: the same plan, looked at again, changes nothing
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': edited}, 'reqs': edited}), [])

    def test_a_frozen_legacy_line_would_miss_the_row_edit_which_is_why_the_line_is_rewritten(self):
        from sfk import flow

        tmp, root = repo_with_origin()
        built = self.land(root, self.LEGACY, self.ROW % '2%')
        edited = self.land(root, self.LEGACY, self.ROW % '3%')  # only the row line changed
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': built}, 'reqs': edited}), [])


# ---- KI-30: the code map's lookup answers where it has an answer
CODE = {
    'src/ledger.py': 'class Ledger:\n    def post(self):\n        return 1\n',
    'src/child.py': 'from ledger import Ledger\n\n\nclass Child(Ledger):\n    own = 1\n',
    'src/billing.py': '# TODO: write refund_customer later\ndef post_entry(x):\n    return x\n\n\n'
    'note = "reverse_entry is planned"\n',
    'src/main.go': 'package main\n\ntype Server struct{}\n\nfunc (s *Server) Serve() {}\n\nfunc Run() {}\n\n'
    'func (s *Server) stop() {}\n',
}
NOT_BY_THE_MAP = 'not by the code map'  # what the output says when the words of the file answered


class KI30TheMapAnswersWhereItCan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = repo_with_origin()
        for name, text in CODE.items():
            (cls.root / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.root / name).write_text(text)
        git_(cls.root, 'add', '-A')
        git_(cls.root, 'commit', '-q', '-m', 'code')
        git_(cls.root, 'push', '-q', 'origin', 'main')
        git_(cls.root, 'fetch', '-q', 'origin')
        cls.cfg = dict(DEFAULTS, map='on')

    def cited(self, name):
        notes = []
        text = '## Design\n\n### Changes\n- %s\n' % name
        return codemap.design_problems(self.root, 'origin/main', self.cfg, text, notes), notes

    def test_a_name_that_is_only_in_a_comment_is_refused(self):
        found, _ = self.cited('src/billing.py::refund_customer')
        self.assertTrue(any('refund_customer' in p for p in found), found)

    def test_a_name_that_is_only_in_a_string_is_refused(self):
        found, _ = self.cited('src/billing.py::reverse_entry')
        self.assertTrue(any('reverse_entry' in p for p in found), found)

    def test_a_name_written_with_brackets_is_the_name(self):
        found, _ = self.cited('src/billing.py::post_entry()')
        self.assertEqual(found, [])

    def test_a_name_the_map_cannot_resolve_is_passed_and_the_output_says_the_words_of_the_file_answered(self):
        found, notes = self.cited('src/main.go::stop')
        self.assertEqual(found, [])
        self.assertTrue(any(NOT_BY_THE_MAP in n and 'stop' in n for n in notes), notes)

    def test_a_method_the_map_records_is_found_by_the_map_with_no_note(self):
        self.assertEqual(self.cited('src/main.go::Server.Serve'), ([], []))

    def test_a_name_the_map_holds_passes_with_no_note(self):
        self.assertEqual(self.cited('src/billing.py::post_entry'), ([], []))

    def test_a_method_of_a_class_in_a_python_file_is_found_never_absent(self):
        self.assertEqual(self.cited('src/ledger.py::Ledger.post')[0], [])

    def test_a_member_a_base_from_another_file_may_hold_passes_and_the_output_says_it_cannot_tell(self):
        found, notes = self.cited('src/child.py::Child.post')
        self.assertEqual(found, [])
        self.assertTrue(
            any('Child.post' in n and 'inherits from a class that is not in this file' in n for n in notes), notes
        )

    def test_a_name_that_is_in_another_file_is_refused(self):
        found, _ = self.cited('src/main.go::post_entry')
        self.assertTrue(any('has no "post_entry"' in p for p in found), found)

    # the trace of a requirement to its code
    def traced(self, symbol):
        touch = {'path': 'src/billing.py', 'quote': 'def post_entry(x):'}
        if symbol:
            touch['symbol'] = symbol
        (self.root / 'docs/plan').mkdir(parents=True, exist_ok=True)
        (self.root / 'docs/plan/trace.json').write_text(
            json.dumps({'R-1': {'touches': [touch], 'unserved': {'src': 'no task changes it'}}})
        )
        rtexts = {'R-1': 'a refund is posted (spec: docs/plan/functional/x.md > A > B #1)'}
        notes = []
        out = trace.problems(self.root, 'origin/main', 'docs/plan', rtexts, set(), {}, {}, notes, self.cfg)
        return out, notes

    def test_a_traced_symbol_that_is_only_a_comment_in_the_file_is_refused(self):
        out, _ = self.traced('refund_customer')
        self.assertTrue(any('refund_customer' in p for p in out), out)

    def test_a_traced_symbol_that_the_map_holds_passes(self):
        self.assertEqual(self.traced('post_entry')[0], [])

    def test_a_trace_entry_with_a_real_quote_and_no_symbol_still_passes(self):
        self.assertEqual(self.traced(None)[0], [])


if __name__ == '__main__':
    unittest.main()
