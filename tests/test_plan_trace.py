"""`factory plan check` holds the trace from each requirement to the code, through the command a person runs."""

import json
import unittest

import test_plan as tp
import test_plan_map as pm

CODE = {
    'src/billing/ledger.py': 'def post_entry(x):\n    return x\n\n\ndef reverse_entry(x):\n    return -x\n',
    'src/web/page.py': 'def show_invoice():\n    return 1\n',
}
PRD = tp.PRD.replace('a user can export a report as CSV', 'a user can post an entry (spec: docs/functional/a.md §Post)')
PRD = PRD.replace('finishes in 5 seconds', 'finishes in 5 seconds (spec: docs/functional/a.md §Speed)')
NEW = {'paths': ['src/web/export.py'], 'creates': ['src/web/export.py']}  # the other task makes a file
GOOD = {
    'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'}]},
    'R-2': {'nothing_exists': 'rows, seconds'},
}


def check(trace=GOOD, prd=PRD, **kw):
    kw.setdefault('extra', NEW)
    files = {'docs/plan/trace.json': json.dumps(trace)} if trace is not None else {}
    files['docs/program/PRD.md'] = prd
    return pm.run_check(kw.pop('paths', ['src/billing/ledger.py']), {'map': 'off'}, code=CODE, files=files, **kw)


class TheTraceIsHeld(unittest.TestCase):
    def test_a_good_trace_passes_and_the_owner_reads_what_it_proves_and_what_it_does_not(self):
        code, text = check()
        self.assertEqual(code, 0, text)
        self.assertIn('1 of 2 requirements are traced to code that exists, each with a line copied from it', text)
        self.assertIn('not that it is the right one', text)
        self.assertIn('1 are new, and the plan says no code exists for them yet (R-2)', text)

    def test_a_requirement_from_a_spec_with_no_trace_is_refused(self):
        code, text = check(trace=None)
        self.assertEqual(code, 1, text)
        self.assertIn('requirement R-1 comes from a functional spec and has no trace', text)

    def test_a_file_that_is_not_on_main_is_refused(self):
        bad = dict(GOOD, **{'R-1': {'touches': [{'path': 'src/billing/ledgr.py', 'quote': 'def post_entry(x):'}]}})
        code, text = check(bad)
        self.assertEqual(code, 1, text)
        self.assertIn('src/billing/ledgr.py is not a file on main', text)

    def test_a_quote_that_is_not_a_line_of_the_file_is_refused(self):
        bad = dict(GOOD, **{'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x, y):'}]}})
        code, text = check(bad)
        self.assertEqual(code, 1, text)
        self.assertIn('the line quoted for src/billing/ledger.py is not in that file on main', text)

    def test_a_quote_too_short_to_prove_anything_is_refused(self):
        bad = dict(GOOD, **{'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'return'}]}})
        code, text = check(bad)
        self.assertEqual(code, 1, text)
        self.assertIn('is one line of 8 to 200 characters', text)

    def test_a_quote_that_holds_a_key_is_refused_so_the_plan_never_copies_one(self):
        key = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        code = dict(CODE, **{'src/billing/ledger.py': 'TOKEN = "%s"\n' % key})
        bad = {
            'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'TOKEN = "%s"' % key}]},
            'R-2': GOOD['R-2'],
        }
        files = {'docs/plan/trace.json': json.dumps(bad), 'docs/program/PRD.md': PRD}
        extra = NEW
        status, text = pm.run_check(['src/billing/ledger.py'], {'map': 'off'}, code=code, files=files, extra=extra)
        self.assertEqual(status, 1, text)
        self.assertIn('holds a name, a key or a path: quote another line', text)
        self.assertNotIn(key, text)

    def test_a_quote_longer_than_a_line_is_refused(self):
        bad = dict(
            GOOD,
            **{
                'R-1': {
                    'touches': [{'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):' + ' ' * 3 + 'x' * 250}]
                }
            },
        )
        code, text = check(bad)
        self.assertEqual(code, 1, text)
        self.assertIn('is one line of 8 to 200 characters', text)

    def test_a_line_found_in_many_files_proves_nothing_and_is_refused(self):
        code = dict(CODE, **{'src/billing/ledger.py': 'import logging\n' + CODE['src/billing/ledger.py']})
        code.update({'src/m%d.py' % i: 'import logging\n' for i in range(6)})
        bad = dict(GOOD, **{'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'import logging'}]}})
        files = {'docs/plan/trace.json': json.dumps(bad), 'docs/program/PRD.md': PRD}
        extra = NEW
        status, text = pm.run_check(['src/billing/ledger.py'], {'map': 'off'}, code=code, files=files, extra=extra)
        self.assertEqual(status, 1, text)
        self.assertIn('is in more than 5 files, so it proves nothing', text)

    def test_a_quote_whose_search_of_main_ran_out_of_time_is_not_a_pass(self):
        import subprocess
        from unittest import mock

        from sfk import trace

        real = trace.run

        def slow(cmd, *a, **k):
            return subprocess.CompletedProcess(cmd, 124, '', '') if cmd[:2] == ['git', 'grep'] else real(cmd, *a, **k)

        bad = dict(GOOD, **{'R-1': {'touches': [{'path': 'src/billing/ledger.py', 'quote': 'import logging'}]}})
        code = dict(CODE, **{'src/billing/ledger.py': 'import logging\n' + CODE['src/billing/ledger.py']})
        files = {'docs/plan/trace.json': json.dumps(bad), 'docs/program/PRD.md': PRD}
        with mock.patch.object(trace, 'run', slow):
            status, text = pm.run_check(['src/billing/ledger.py'], {'map': 'off'}, code=code, files=files, extra=NEW)
        self.assertEqual(status, 1, text)
        self.assertIn('is not checked: the search of main ran out of time', text)

    def test_an_entry_for_a_requirement_that_does_not_exist_is_refused(self):
        code, text = check(dict(GOOD, **{'R-9': {'nothing_exists': 'x'}}))
        self.assertEqual(code, 1, text)
        self.assertIn('requirement R-9 is not in the PRD', text)

    def test_a_task_outside_the_files_its_requirement_touches_needs_a_reason_or_to_create_the_file(self):
        code, text = check(paths=['src/web/page.py'])
        self.assertEqual(code, 1, text)
        self.assertIn('task A changes src/web/page.py, which no requirement it serves touches in the trace', text)
        code, text = check(paths=['src/web/export.py'], creates=['src/web/export.py'])
        self.assertEqual(code, 0, text)

    def test_a_wide_path_that_takes_in_files_outside_the_trace_is_refused_naming_the_first(self):
        for wide in ('src/', 'src/**', 'src/*/*.py'):
            code, text = check(paths=[wide])
            self.assertEqual(code, 1, (wide, text))
            self.assertIn('task A changes %s (the first file outside it is src/web/page.py)' % wide, text)

    def test_a_folder_holding_only_the_traced_file_is_let_through(self):
        self.assertEqual(check(paths=['src/billing/'])[0], 0)

    def test_a_file_already_on_main_is_not_made_new_by_listing_it_under_creates(self):
        code, text = check(paths=['src/web/page.py'], creates=['src/web/page.py'])
        self.assertEqual(code, 1, text)
        self.assertIn('task A changes src/web/page.py, which no requirement it serves touches in the trace', text)
        self.assertIn('a file already on main is not', text)

    def test_an_annotation_or_a_route_line_is_a_good_quote(self):
        route = '@GetMapping("/api/entries/{id}")'
        code = dict(
            CODE, **{'src/web/Routes.java': 'class Routes {\n    %s\n    int entry() { return 1; }\n}\n' % route}
        )
        good = {'R-1': {'touches': [{'path': 'src/web/Routes.java', 'quote': route}]}, 'R-2': GOOD['R-2']}
        files = {'docs/plan/trace.json': json.dumps(good), 'docs/program/PRD.md': PRD}
        status, text = pm.run_check(['src/web/Routes.java'], {'map': 'off'}, code=code, files=files, extra=NEW)
        self.assertEqual(status, 0, text)

    def test_a_wave_file_that_is_not_a_plan_is_refused_by_the_plan_check_and_not_by_a_crash_in_the_trace(self):
        files = {'docs/plan/trace.json': json.dumps(GOOD), 'docs/program/PRD.md': PRD}
        files['docs/plan/wave-1.json'] = '{"wave": 1, "tasks": "bad"}'
        code, text = pm.run_check(['src/billing/ledger.py'], {'map': 'off'}, code=CODE, files=files)
        self.assertEqual(code, 1, text)
        self.assertNotIn('Traceback', text)

    def test_a_trace_with_no_spec_requirement_and_no_file_changes_nothing(self):
        code, text = check(trace=None, prd=tp.PRD)
        self.assertEqual(code, 0, text)


class ANewRequirementIsCheckedAgainstTheCode(unittest.TestCase):
    CODE = dict(CODE, **{'src/billing/refunds.py': 'def refund_entry(x):\n    return -x\n'})

    def run_it(self, words):
        trace = {'R-1': GOOD['R-1'], 'R-2': {'nothing_exists': words}}
        files = {'docs/plan/trace.json': json.dumps(trace), 'docs/program/PRD.md': PRD}
        return pm.run_check(
            ['src/billing/ledger.py'], {'map': 'on'}, reader='real', code=self.CODE, files=files, extra=NEW
        )

    def test_a_claim_that_nothing_exists_is_set_beside_what_the_map_finds_for_those_words(self):
        code, text = self.run_it('refund')
        self.assertEqual(code, 0, text)  # a note, never a refusal: the words may be found by chance
        self.assertIn('R-2 says nothing exists for it, but the code has', text)
        self.assertIn('hit(s) for "refund"', text)
        self.assertIn('src/billing/refunds.py', text)
        self.assertIn('the search is not a proof either way', text)

    def test_words_the_map_does_not_find_add_no_note(self):
        code, text = self.run_it('chargeback')
        self.assertEqual(code, 0, text)
        self.assertNotIn('says nothing exists', text)


if __name__ == '__main__':
    unittest.main()
