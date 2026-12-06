"""The plan check reads a little meaning, through `factory plan check`: an acceptance line nobody could see happen, a
risky path with no risk mark, and the trace's third state `partly`, which is never read as done."""

import json
import subprocess
import sys
import unittest
from unittest import mock

import test_plan as tp
import test_plan_map as pm
import test_plan_trace as tt
from freshstart import planmeaning
from planning import trace_words

from sfk import plan, trace

ONE = ['src/billing/ledger.py']
PARTLY = {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'}], 'missing': 'the reversal'}


def run(accept=None, risk=None, paths=None, trace_data=None):
    extra = {'acceptance': accept} if accept else {}
    if risk is not None:
        extra['risk'] = risk
    return pm.run_check(paths or ['app.py'], {'map': 'off'}, task_extra=extra)


class AcceptanceIsSeen(unittest.TestCase):
    def test_a_line_with_no_number_and_no_observable_word_is_refused_once_naming_it(self):
        code, text = run(['it is good', 'export shows 3 rows'])
        self.assertEqual(code, 1, text)
        self.assertEqual(text.count('acceptance line 1 has no number and no word like shows, returns or refuses'), 1)
        self.assertNotIn('acceptance line 2 has no number', text)  # line 2 is read, not refused
        self.assertIn('1 of its 2 acceptance lines name no test, command or check (line 2)', text)  # a note for it

    def test_a_good_plan_passes(self):
        code, text = run(['export writes a CSV', 'the page returns 200'])
        self.assertEqual(code, 0, text)

    def test_the_check_removed_passes_the_bad_plan(self):
        with mock.patch.object(plan, 'unseen', return_value=''):
            self.assertEqual(run(['it is good'])[0], 0)

    def test_the_help_says_what_the_check_is(self):
        r = subprocess.run(
            [sys.executable, str(tp.ROOT / 'scripts/factory.py'), 'plan', '--help'], capture_output=True, text=True
        )
        text = ' '.join(r.stdout.split())
        self.assertIn('a number or a word like shows, returns, refuses', text)
        self.assertIn('does not judge whether the acceptance is right', text)


class RiskIsMarked(unittest.TestCase):
    def test_a_risky_path_with_no_risk_mark_is_refused_once_and_a_mark_passes(self):
        code, text = run(paths=['src/auth/login.py'], risk=[])
        self.assertEqual(code, 1, text)
        self.assertEqual(
            text.count('changes src/auth/login.py, which the kit classes as risky: add "risk/security"'), 1
        )
        self.assertEqual(run(paths=['src/auth/login.py'], risk=['risk/security'])[0], 0)

    def test_the_check_removed_passes_the_bad_plan(self):
        with mock.patch.object(plan, 'unmarked', return_value=''):
            self.assertEqual(run(paths=['src/auth/login.py'], risk=[])[0], 0)


def check(entry):
    return tt.check(dict(tt.GOOD, **{'R-1': entry}))


class PartlyIsNeverDone(unittest.TestCase):
    def test_a_partly_entry_shows_both_halves_and_is_not_counted_as_traced(self):
        code, text = check(PARTLY)
        self.assertEqual(code, 0, text)
        self.assertIn('R-1 is partly there: src/billing/ledger.py exists and the reversal is missing', text)
        self.assertIn('0 of 2 requirements are traced to code that exists', text)

    def test_the_brief_reads_it_as_partly(self):
        rtexts = {'R-1': '- R-1: a', 'R-2': '- R-2: b'}
        lines = trace_words.summary(rtexts, set(), {'R-1': PARTLY})
        self.assertIn('0 of 2 requirements are traced to code that exists, each with a line copied from it', lines)
        self.assertTrue(any('is partly there' in x for x in lines))

    def test_the_plan_screen_reads_it_as_partly(self):
        lines = trace_words.summary({'R-1': '- R-1: a'}, set(), {'R-1': PARTLY})
        self.assertNotIn('1 of 1 requirements are traced to code that exists, each with a line copied from it', lines)

    def test_the_words_of_what_is_missing_are_needed(self):
        code, text = check(dict(PARTLY, missing=' '))
        self.assertEqual(code, 1, text)
        self.assertIn('"missing" says what is partly there', text)

    def test_a_partly_entry_with_nothing_that_exists_is_refused(self):
        code, text = check({'missing': 'all of it'})
        self.assertEqual(code, 1, text)

    def test_the_summary_with_the_state_removed_reads_it_as_traced(self):
        entry = dict(PARTLY)
        entry.pop('missing')
        lines = trace_words.summary({'R-1': '- R-1: a'}, set(), {'R-1': entry})
        self.assertIn('1 of 1 requirements are traced to code that exists, each with a line copied from it', lines)

    def test_sound_keeps_it_and_the_queue_hold_still_names_the_requirement(self):
        good = trace.sound({'R-1': PARTLY}, {'R-1': 'x'}, set())
        self.assertIn('R-1', good)


class TheBriefReadsIt(unittest.TestCase):
    def test_the_planner_brief_says_partly_and_does_not_count_it_as_traced(self):
        import test_plan_brief as tb

        entry = {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'}], 'missing': 'reversal'}
        code, text = tb.brief(files={'docs/plan/trace.json': json.dumps(dict(tb.TRACE, **{'R-1': entry}))})
        self.assertEqual(code, 0, text)
        self.assertIn('0 of 2 requirements are traced to code that exists', text)
        self.assertIn('R-1 is partly there: src/billing/ledger.py exists and reversal is missing', text)


class OpenSitesAreListed(unittest.TestCase):
    def test_unimplemented_skipped_and_todo_sites_are_listed_with_the_words(self):
        from helpers import repo_with_origin, sh
        from sfk.common import git

        tmp, root = repo_with_origin()
        (root / 'a.py').write_text(
            'import unittest\n\n\n\x40unittest.skip("later")\ndef t():\n    pass\n\n\ndef f():\n'
            '    raise NotImplementedError\n\n# TODO: tidy\n'
        )
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-q', '-m', 'x')
        found = planmeaning.gaps(lambda *a, **k: git(root, *a, **k), 'HEAD')
        self.assertEqual(found['unimplemented'], ['a.py:10'])
        self.assertEqual(found['skipped_tests'], ['a.py:4'])
        self.assertEqual(found['todo'], ['a.py:12'])
        self.assertIn('leaves the skipped tests of your project as they are', found['note'])
        self.assertNotIn(json.dumps('cannot'), json.dumps(found))


class UnseenReadsHonestLines(unittest.TestCase):
    HONEST = (
        'the report exists in the output folder',
        'the total is correct for a month with no sales',
        'a second run is idempotent',
        'the change is reversible with one command',
        'the module is importable from a fresh shell',
        'the key is never printed',
        'the page handles an empty list',
        'see `report.csv` in the build folder',
        'a "done" stamp is written next to the file',
        'output goes to build/report.html',
        'an admin who logs in sees the audit page',
    )
    OTHER = ('Der Bericht zeigt die Summe', '报告显示总数', 'تعرض الصفحة المجموع')

    def test_eleven_honest_lines_pass(self):
        for line in self.HONEST:
            self.assertEqual(plan.unseen(line), '', line)

    def test_lines_in_other_languages_pass_with_one_note(self):
        planmeaning.drain()
        for line in self.OTHER[1:]:
            self.assertEqual(plan.unseen(line), '', line)
        self.assertEqual(planmeaning.drain(), ['I do not read this language: a person reads this line'])
        self.assertEqual(planmeaning.drain(), [])

    def test_nothing_to_see_is_refused(self):
        for line in ('TBD', 'a', 'x', 'it is good', 'on 2026-11-28', 'version v1.2.3', 'works well'):
            self.assertIn('no number', plan.unseen(line), line)
        self.assertEqual(plan.unseen('works 100%'), '')

    def test_the_ed_rule_reads_five_letters_and_more(self):
        self.assertEqual(plan.unseen('it was fixed'), '')
        self.assertIn('no number', plan.unseen('a bled'))

    def test_format_characters_are_dropped_before_reading(self):
        self.assertIn('no number', plan.unseen('it\u200b is\u200d good\u2060'))
        self.assertEqual(plan.unseen('shows\u200b it'), '')


class ALongLineIsNeverSearched(unittest.TestCase):
    def read(self, line):
        import signal

        def late(*_):
            raise AssertionError('the line took more than 3 seconds')

        signal.signal(signal.SIGALRM, late)
        signal.alarm(3)
        try:
            return plan.unseen(line)
        finally:
            signal.alarm(0)

    def test_a_line_of_two_million_characters_is_refused_at_once(self):
        self.assertIn('too long to be read', self.read('a' * 2_000_000))

    def test_the_length_limit_removed_the_line_is_read(self):
        with mock.patch.object(planmeaning, 'MOST_LINE', 10**9):
            self.assertNotIn('too long', self.read('a' * 2_000_000))

    def test_words_are_read_by_tokens_so_nothing_backtracks_even_with_no_limit(self):
        with mock.patch.object(planmeaning, 'MOST_LINE', 10**9):
            self.assertIn('no number', self.read('ab' * 1_000_000))
            self.assertIn('no number', self.read('x' * 2_000_000 + '!'))


class RiskMarkNamesItsLabel(unittest.TestCase):
    RISK = {'**/auth/**': 'security', '**/migrations/**': 'database'}

    def test_the_label_of_the_glob_that_matched_is_the_one_required(self):
        task = {'paths': ['src/auth/login.py'], 'risk': ['risk/spend']}
        self.assertIn('add "risk/security"', plan.unmarked(task, self.RISK))
        self.assertEqual(plan.unmarked(dict(task, risk=['risk/security']), self.RISK), '')

    def test_case_and_backslashes_do_not_hide_a_path(self):
        for p in ('SRC/Auth/Login.py', 'src\\auth\\login.py'):
            self.assertIn('risk/security', plan.unmarked({'paths': [p]}, self.RISK), p)

    def test_every_codeowners_file_github_reads_is_risky(self):
        from sfk.common import DEFAULTS

        for p in ('CODEOWNERS', 'docs/CODEOWNERS', '.github/CODEOWNERS'):
            self.assertIn('risk/security', plan.unmarked({'paths': [p]}, DEFAULTS['risk_paths']), p)

    def test_a_file_the_task_creates_counts(self):
        self.assertIn(
            'risk/database', plan.unmarked({'paths': ['a.py'], 'creates': ['db/migrations/1.sql']}, self.RISK)
        )

    def test_a_bare_folder_counts(self):
        self.assertIn('risk/security', plan.unmarked({'paths': ['src/auth']}, self.RISK))
        self.assertIn('risk/security', plan.unmarked({'paths': ['src/auth/']}, self.RISK))

    def test_a_task_the_other_way_round_is_clean(self):
        self.assertEqual(plan.unmarked({'paths': ['src/web/page.py']}, self.RISK), '')


class MissingMustSaySomething(unittest.TestCase):
    def test_empty_words_are_refused(self):
        for bad in ('-', '.', 'x', '\u200b\u200b\u200b', '  ', 'none', 'nothing', 'N/A', 'None.', 5, None):
            self.assertFalse(trace.said(bad), repr(bad))
        self.assertTrue(trace.said('the reversal'))
        self.assertTrue(trace.said('csv'))

    def test_through_the_command(self):
        for bad in ('-', 'x', '\u200b\u200b\u200b'):
            code, text = check(dict(PARTLY, missing=bad))
            self.assertEqual(code, 1, text)
            self.assertIn('"missing" says what is partly there', text)


if __name__ == '__main__':
    unittest.main()
