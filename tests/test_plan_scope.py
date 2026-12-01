"""`factory plan check` with the real reader: what a task may not name (a size far from the lines named, too many
areas, a path the team closed) and the areas a requirement's trace names that no task serves."""

import json
import unittest

import test_plan as tp
import test_plan_map as pm

PY = '[project]\nname = "x"\n'


def lines(tag, n):
    return ''.join('%s_%d = %d\n' % (tag, i, i) for i in range(n))


CODE = {
    'src/billing/pyproject.toml': PY,
    'src/billing/ledger.py': 'def post_entry(x):\n    return x\n' + lines('l', 400),
    'src/billing/big.py': lines('big', 6001),
    'src/web/pyproject.toml': PY,
    'src/web/page.py': 'def show_invoice():\n    return 1\n' + lines('w', 700),
    'src/jobs/pyproject.toml': PY,
    'src/jobs/run.py': 'def run():\n    return 1\n' + lines('j', 700),
    'src/old/pyproject.toml': PY,
    'src/old/alert.py': 'def alert():\n    return 1\n' + lines('a', 400),
    'src/old/alerts.py': 'def alerts():\n    return 2\n' + lines('b', 400),
}
EXTRA = {'paths': ['src/jobs/run.py']}


def check(paths, cfg=None, files=None, **kw):
    kw.setdefault('extra', EXTRA)
    return pm.run_check(paths, dict({'map': 'on'}, **(cfg or {})), reader='real', code=CODE, files=files, **kw)


class WhatATaskMayName(unittest.TestCase):
    def test_a_task_that_says_it_changes_little_and_names_a_great_deal_is_refused_naming_the_large_path(self):
        code, text = check(['src/billing/big.py'], size=300)
        self.assertEqual(code, 1, text)
        self.assertIn('task A names 6,001 lines of code but says it changes 300', text)
        self.assertIn('the largest path is src/billing/big.py', text)
        self.assertEqual(check(['src/billing/big.py'], size=400, cfg={'task_size_ratio': 20})[0], 0)

    def test_a_task_naming_a_few_times_what_it_says_is_let_through(self):
        self.assertEqual(check(['src/billing/ledger.py'], size=300)[0], 0)

    def test_a_task_that_names_more_areas_than_a_reviewer_holds_is_refused_with_the_areas_it_counted(self):
        paths = ['src/billing/ledger.py', 'src/web/page.py', 'src/jobs/run.py', 'src/old/alert.py']
        code, text = check(paths, size=400)
        self.assertEqual(code, 1, text)
        self.assertIn('task A names 4 areas (src__billing, src__jobs, src__old, src__web); one reviewer holds 3', text)
        self.assertIn('Cut it by area', text)
        self.assertEqual(check(paths, {'task_areas_max': 4}, size=400)[0], 0)


META = json.dumps({'name': 'team', 'summary': 'Our rules.', 'applies_to': []})
CLOSED = [{'path': 'src/old/alert.py', 'reason': 'frozen: src/old/alerts.py is the live one'}]


class APathThePackClosed(unittest.TestCase):
    def files(self):
        return {'.factory/packs/team/pack.json': META, '.factory/packs/team/closed.json': json.dumps(CLOSED)}

    def test_a_task_that_names_a_closed_path_is_refused_with_the_teams_reason(self):
        code, text = check(['src/old/alert.py'], files=self.files())
        self.assertEqual(code, 1, text)
        self.assertIn(
            'task A names src/old/alert.py, which the team closed: frozen: src/old/alerts.py is the live one', text
        )

    def test_pack_check_names_a_closed_file_that_is_not_a_list_of_paths_with_reasons(self):
        import test_glossary

        code, text = test_glossary.pack_check('', {'.factory/packs/team/closed.json': '[{"path": "src/old/"}]'})
        self.assertEqual(code, 1, text)
        self.assertIn('closed.json must be a list of {"path": ..., "reason": ...}', text)
        good = json.dumps(CLOSED)
        self.assertEqual(test_glossary.pack_check('', {'.factory/packs/team/closed.json': good})[0], 0)

    def test_the_twin_that_is_open_and_a_project_with_no_closed_paths_pass(self):
        self.assertEqual(check(['src/old/alerts.py'], files=self.files())[0], 0)
        self.assertEqual(check(['src/old/alert.py'])[0], 0)


PRD = tp.PRD.replace('a user can export a report as CSV', 'a user sees an invoice (spec: docs/functional/a.md §A)')
TOUCH = [
    {'path': 'src/billing/ledger.py', 'quote': 'def post_entry(x):'},
    {'path': 'src/web/page.py', 'quote': 'def show_invoice():'},
]


class AnAreaTheTraceNamesIsServed(unittest.TestCase):
    def run_it(self, entry, paths):
        trace = {'R-1': entry, 'R-2': {'nothing_exists': 'rows'}}
        files = {'docs/plan/trace.json': json.dumps(trace), 'docs/program/PRD.md': PRD}
        return check(paths, files=files, extra={'paths': ['src/jobs/new.py'], 'creates': ['src/jobs/new.py']})

    def test_a_screen_served_only_by_the_pipeline_is_refused_naming_the_area(self):
        code, text = self.run_it({'touches': TOUCH}, ['src/billing/ledger.py'])
        self.assertEqual(code, 1, text)
        self.assertIn('requirement R-1 touches the area src__web and no task that serves it names that area', text)

    def test_a_task_that_names_both_areas_passes(self):
        code, text = self.run_it({'touches': TOUCH}, ['src/billing/ledger.py', 'src/web/page.py'])
        self.assertEqual(code, 0, text)

    def test_a_reason_for_the_area_left_alone_passes_and_the_owner_is_told_it(self):
        entry = {'touches': TOUCH, 'unserved': {'src__web': "the screen is another team's"}}
        code, text = self.run_it(entry, ['src/billing/ledger.py'])
        self.assertEqual(code, 0, text)
        self.assertIn("R-1 leaves the area src__web to no task: the screen is another team's", text)


if __name__ == '__main__':
    unittest.main()


GEN = {
    'src/web/api/client.py': '# Code generated by the api tool. DO NOT EDIT.\n' + lines('g', 50),
    'src/web/package-lock.json': '{"lockfileVersion": 3}\n' + lines('k', 50),
    'src/web/pyproject.toml': PY,
    'src/web/data/rates.csv': 'a,b\n' + ''.join('%d,%d\n' % (i, i) for i in range(1500)),
}


class WhatTheCodeMakesIsNotChangedByHand(unittest.TestCase):
    def run_it(self, paths, **task_extra):
        code = dict(CODE, **GEN)
        return pm.run_check(
            paths, {'map': 'on'}, reader='real', code=code, extra=EXTRA, size=100, task_extra=task_extra
        )

    def test_a_task_that_names_a_generated_file_a_lock_file_or_a_data_file_is_refused_unless_it_regenerates(self):
        for path, what in (
            ('src/web/api/client.py', 'generated'),
            ('src/web/package-lock.json', 'lock'),
            ('src/web/data/rates.csv', 'data'),
        ):
            code, text = self.run_it([path])
            self.assertEqual(code, 1, (path, text))
            self.assertIn('task A names %s, a %s file' % (path, what), text)
            self.assertIn('"regenerates"', text)

    def test_a_folder_that_takes_such_a_file_in_is_refused_naming_the_first_and_how_many(self):
        code, text = self.run_it(['src/web/'])
        self.assertEqual(code, 1, text)
        self.assertIn('task A names src/web/api/client.py, a generated file (and 2 more such files)', text)

    def test_the_command_that_makes_them_lets_the_task_name_them(self):
        code, text = self.run_it(['src/web/api/client.py'], regenerates='make api')
        self.assertEqual(code, 0, text)
        self.assertEqual(self.run_it(['src/web/api/client.py'], regenerates='  ')[0], 1)

    def test_a_grammar_and_a_file_of_an_unknown_kind_are_asked_for_nothing_but_a_known_dump_still_is(self):
        more = {'src/web/pyproject.toml': PY}
        for name in ('Lang.g4', 'odd.zzq', 'rates.json'):
            more['src/web/' + name] = '{}\n' + lines('x', 2000)
        run = lambda p: pm.run_check(  # noqa: E731
            [p],
            {'map': 'on'},
            reader='real',
            code=dict(CODE, **more),
            extra=EXTRA,
            size=400,
            task_extra={'reach': {'areas': [], 'unchanged_because': 'a grammar nothing imports'}},
        )
        self.assertEqual(run('src/web/Lang.g4')[0], 0)  # source nobody generated
        self.assertEqual(run('src/web/odd.zzq')[0], 0)  # a kind the kit has no name for: it cannot tell, and passes
        code, text = run('src/web/rates.json')  # control: a kind the kit knows to be data
        self.assertEqual(code, 1, text)
        self.assertIn('a data file', text)

    def test_the_refusal_for_a_small_edit_in_a_large_file_names_the_setting_the_owner_changes(self):
        code, text = check(['src/billing/big.py'], size=300)
        self.assertIn('the planner asks the owner to approve a higher limit (task_size_ratio, now 10)', text)

    def test_a_small_settings_or_build_file_is_not_a_dump_and_may_be_changed_by_a_task(self):
        self.assertEqual(
            self.run_it(['src/web/pyproject.toml'], reach={'areas': [], 'unchanged_because': 'a setting'})[0], 0
        )
