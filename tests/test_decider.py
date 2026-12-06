"""KI-12: what decides an acceptance line (plandecide.decider), through the plan check and the spec lint. A spec's
`## Acceptance` lines are refused when they name nothing that decides them; a plan's are noted (refused for new lines
when the owner sets `plan_acceptance` to refuse); a line that is already on main is never refused."""

import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from plandecide import decider

from helpers import repo_with_origin
from repo_helpers import git_
from sfk import flow, plan, queue, tasks
from sfk.common import DEFAULTS


class WhatNamesADecider(unittest.TestCase):
    def kind(self, line):
        return decider.names_decider(line)

    def test_a_test_a_command_and_a_check_each_decide(self):
        self.assertEqual(self.kind('tests/acceptance/T9/test_a.sh exits 0'), 'test')
        self.assertEqual(self.kind('test_total shows 5'), 'test')
        self.assertEqual(self.kind('tests/test_total.py::TotalTest shows 5'), 'test')
        self.assertEqual(self.kind('`python3 -m unittest tests.test_total` exits 0'), 'command')
        self.assertEqual(self.kind('`./run.sh` prints 5'), 'command')
        self.assertEqual(self.kind('check: lint passes'), 'check')

    def test_a_line_that_says_what_should_happen_and_names_no_decider_names_none(self):
        for line in ('shows the total', 'the page looks fine', 'the total is 5 and the page returns 200'):
            self.assertEqual(self.kind(line), '', line)

    def test_a_placeholder_names_nothing_even_in_backticks_or_with_a_test_word(self):
        for line in ('TBD', 'none', 'n/a', '-', '<the test>', '', '   '):
            self.assertEqual(self.kind(line), '', line)

    def test_a_quote_that_never_closes_is_not_a_command(self):
        self.assertEqual(self.kind("`echo 'unclosed` shows 5"), '')

    HONEST = (
        '`make test` exits 0|`pytest -q` exits 0|`python3 -m unittest tests.test_total` exits 0|`npm test` exits 0|'
        '`./gradlew test` exits 0|`cargo test` exits 0|`go test ./...` exits 0|`scripts/check.sh` exits 0|'
        '`bin/verify` exits 0|`/opt/venv/bin/python -m unittest` exits 0|`$ make check` exits 0|`CI=1 pytest` exits 0|'
        "`FOO=1 BAR=2 npm run lint` exits 0|`(cd app; make test)` exits 0|`bash -c 'exit 0'` exits 0|"
        '`sh tests/acceptance/T9/test_a.sh` exits 0|`./run.sh` prints 5|`../tools/verify.py --all` exits 0|'
        '`mvn -q verify` exits 0|`dotnet test` exits 0|`bundle exec rspec` exits 0|'
        '`docker compose run --rm app pytest` exits 0|`php artisan test` exits 0|`jest --ci` exits 0|'
        '`tox -e py312` exits 0|'
        'tests/acceptance/T9/test_a.sh exits 0|tests/acceptance/T9/ passes|__tests__/total.test.js passes|'
        'src/test/java/com/acme/TotalTest.java passes|spec/models/total_spec.rb passes|specs/total.spec.ts passes|'
        'web/total.test.tsx passes|lib/total_test.go passes|app/Total.spec.ts passes|TotalTests.cs passes|'
        'TestTotal passes|test_total.py passes|tests/test_total.py::TotalTest::test_sum passes|total_test.exs passes|'
        'pkg/total_test.go passes|check: lint passes|check: types|scripts/check.sh exits 0|bin/verify exits 0|'
        './run.sh prints 5|`pytest; echo $?` prints 0|running tests/ shows 12 passed|'
        'FooTest.java is green|'
        'test_total shows 5|ci/run-tests exits 0'
    ).split('|')
    NOTHING = (
        'The home page shows Hello.|the page looks fine|either/or the other shows 5|yes/no|Tests pass.|'
        'Testing the total shows 5|users and/or admins see 5|the test passes|See docs/readme.txt for the total|'
        'the .env file is read|https://example.com/a shows 5|it is faster|GET /api/orders returns 200|'
        'POST /login redirects to /home|visit /health and see ok|the url /static/app.js loads|the page is in /tmp|'
        'I ran ./ and it was ok|see ../ for details|notes in docs/spec/|spec/ updated|it matches the TestCase style|'
        'see scripts/README|see scripts/README.md'
    ).split('|')

    def test_fifty_honest_ways_to_name_a_decider_each_name_one(self):
        self.assertEqual(len(self.HONEST), 50)
        self.assertEqual([x for x in self.HONEST if not self.kind(x)], [])

    def test_lines_that_say_what_should_happen_and_name_nothing_still_name_nothing(self):
        self.assertEqual([x for x in self.NOTHING if self.kind(x)], [])

    def test_an_absolute_path_is_a_command_only_first_in_backticks_or_as_a_file_of_the_project(self):
        self.assertEqual(self.kind('`/opt/venv/bin/python -m unittest` exits 0'), 'command')
        self.assertEqual(self.kind('GET /api/orders returns 200'), '')
        root = Path(tempfile.mkdtemp())
        (root / 'scripts').mkdir()
        (root / 'scripts' / 'check.sh').write_text('exit 0\n')
        self.assertEqual(decider.names_decider('/scripts/check.sh exits 0', root), 'command')
        self.assertEqual(decider.names_decider('/scripts/gone.sh exits 0', root), '')

    def test_a_test_class_needs_a_method_after_it_but_a_go_test_name_and_a_named_test_do_not(self):
        self.assertEqual(self.kind('it matches the TestCase style'), '')
        self.assertEqual(self.kind('TestCase.test_total passes'), 'test')
        self.assertEqual(self.kind('TestCase::test_total passes'), 'test')
        self.assertEqual(self.kind('TestMain passes'), 'test')
        self.assertEqual(self.kind('LoginTest passes'), 'test')

    def test_spec_counts_for_the_ruby_shape_only_and_a_path_needs_a_name_after_its_slash(self):
        self.assertEqual(self.kind('spec/models/total_spec.rb passes'), 'test')
        self.assertEqual(self.kind('specs/total.spec.ts passes'), 'test')
        for line in ('spec/ updated', 'notes in docs/spec/', 'I ran ./ and it was ok', 'see ../ for details'):
            self.assertEqual(self.kind(line), '', line)

    def test_a_script_folder_needs_an_executable_looking_name_or_an_extension(self):
        self.assertEqual(self.kind('see scripts/README'), '')
        self.assertEqual(self.kind('see scripts/README.md'), '')
        self.assertEqual(self.kind('bin/verify exits 0'), 'command')
        self.assertEqual(self.kind('scripts/check.sh exits 0'), 'command')

    def test_a_backticked_command_with_a_semicolon_is_read_by_its_first_command(self):
        self.assertEqual(self.kind('`pytest; echo $?` prints 0'), 'command')
        self.assertEqual(self.kind('`make test && make lint` exits 0'), 'command')
        self.assertEqual(self.kind('`;;` prints 0'), '')

    def test_a_fill_in_that_holds_a_test_path_is_still_a_placeholder(self):
        self.assertEqual(self.kind('<tests/acceptance/T9/test_a.sh>'), '')  # the template's own brackets, left in
        self.assertEqual(self.kind('<check: name>'), '')
        self.assertEqual(self.kind('tests/acceptance/T9/test_a.sh exits 0'), 'test')

    def test_a_backticked_word_that_is_no_command_is_no_command(self):
        for line in ('`123` shows 5', '`!!` shows 5', '`--flag` shows 5', '`$$` shows 5', '`  ` shows 5'):
            self.assertEqual(self.kind(line), '', line)

    def test_the_sentence_says_which_line_and_that_editing_it_reopens_an_open_card(self):
        said = decider.sentence(2, 'shows the total')
        self.assertIn('acceptance line 2 names nothing that decides it', said)
        self.assertIn("'shows the total'", said)
        self.assertIn('reopens that card once', said)


def spec(acceptance, tests=('test_a.sh',), listed='', extra=()):
    """A spec in a project tree (docs/tasks/T9): a contract with `acceptance` under `## Acceptance`, the files `tests`
    under tests/acceptance/T9/, and optionally a design part listing `listed` under Tests."""
    root = Path(tempfile.mkdtemp())
    d = root / 'docs' / 'tasks' / 'T9'
    d.mkdir(parents=True)
    for name in (*tests, *extra):
        (root / 'tests' / 'acceptance' / 'T9').mkdir(parents=True, exist_ok=True)
        (root / 'tests' / 'acceptance' / 'T9' / name).write_text('exit 0\n')
    text = '# T9\n\nWhat it does.\n\n## Acceptance\n%s\n' % acceptance
    if listed:
        text += '\n## Design\n\n### Tests\n- %s\n' % listed
    return d, text


class TheSpecSide(unittest.TestCase):
    def problems(self, *a, **k):
        d, text = spec(*a, **k)
        return decider.spec_problems(text, d)

    def test_a_contract_with_no_acceptance_section_is_not_read_for_one(self):
        self.assertIsNone(decider.section('# T\n\nWhat it does.\n'))
        self.assertEqual(decider.spec_problems('# T\n\nshows the total\n', Path('/x/docs/tasks/T')), [])

    def test_the_section_is_its_bullets_up_to_the_next_heading_outside_code_fences(self):
        text = '# T\n## Acceptance\n- one\n1. two\n```\n- not a line\n## Not a heading\n```\n- three\n## Other\n- no\n'
        self.assertEqual([x for _, x in decider.section(text)], ['one', 'two', 'three'])
        self.assertIsNone(decider.section('# T\n### Acceptance\n- one\n'))  # only a heading of the second level

    def test_each_line_naming_nothing_is_refused_with_its_own_line_number(self):
        out = self.problems('- the page looks fine\n- tests/acceptance/T9/test_a.sh exits 0\n- shows the total\n')
        self.assertEqual(len(out), 2, out)
        self.assertTrue(out[0].startswith('line 6: acceptance line 1 names nothing'), out)
        self.assertTrue(out[1].startswith('line 8: acceptance line 3 names nothing'), out)

    def test_a_test_the_spec_does_not_hold_is_refused_and_one_it_holds_or_lists_is_not(self):
        self.assertEqual(self.problems('- tests/acceptance/T9/test_a.sh exits 0\n'), [])
        gone = self.problems('- tests/acceptance/T9/test_gone.sh exits 0\n')
        self.assertTrue(gone and 'test_gone.sh' in gone[0] and 'is not in the spec' in gone[0], gone)
        self.assertEqual(
            self.problems('- tests/acceptance/T9/test_gone.sh exits 0\n', listed='tests/acceptance/T9/test_gone.sh'), []
        )
        self.assertEqual(
            self.problems('- tests/acceptance/T9/sub/test_b.sh exits 0\n', listed='tests/acceptance/T9/'), []
        )

    def test_a_test_file_no_line_names_is_never_refused(self):
        self.assertEqual(self.problems('- `sh tests/acceptance/T9/test_a.sh` exits 0\n', extra=('test_other.sh',)), [])

    def test_a_contract_outside_a_project_layout_is_read_for_its_lines_but_not_for_where_a_test_is(self):
        self.assertEqual(
            decider.spec_problems('# T\n## Acceptance\n- tests/x/test_y.sh exits 0\n', Path('/tmp/elsewhere')), []
        )
        self.assertTrue(decider.spec_problems('# T\n## Acceptance\n- shows the total\n', Path('/tmp/elsewhere')))

    def test_lint_dir_reports_them_with_the_contract_and_the_line(self):
        d, text = spec('- the page looks fine\n')
        (d / 'contract.md').write_text(text)
        manifest = json.loads((Path(__file__).resolve().parent.parent / 'templates/task/EXAMPLE/task.json').read_text())
        manifest['id'] = 'T9'
        (d / 'task.json').write_text(json.dumps(manifest))
        out = tasks.lint_dir(d)
        self.assertTrue([x for x in out if 'contract.md:line 6: acceptance line 1 names nothing' in x], out)


def wave_dir_with(*lines):
    return tp.plan_dir(**{'docs/plan/wave-1.json': tp.wave([tp.task('A', ['R-1', 'R-2'], acceptance=list(lines))])})


class ThePlanSide(unittest.TestCase):
    def test_by_default_a_task_whose_line_names_nothing_gets_one_note_and_nothing_is_refused(self):
        notes = []
        self.assertEqual(plan.check(wave_dir_with('it shows 3 rows'), notes=notes), [])
        (note,) = [n for n in notes if 'decides each' in n]
        self.assertIn('wave-1.json', note)
        self.assertIn('task A: its one acceptance line names no test, command or check', note)
        self.assertIn('reopens that card once', note)

    def test_one_note_for_a_task_however_many_of_its_lines_name_nothing_and_it_says_which(self):
        three = ('it shows 3 rows', '`pytest -q` shows 5 passed', 'it returns 4 rows')
        notes = []
        plan.check(wave_dir_with(*three), notes=notes)
        (note,) = [n for n in notes if 'decides each' in n]
        self.assertIn('task A: 2 of its 3 acceptance lines name no test, command or check (lines 1 and 3)', note)
        notes = []
        plan.check(wave_dir_with('it shows 3 rows', 'it returns 4 rows', 'it lists 5 rows'), notes=notes)
        (note,) = [n for n in notes if 'decides each' in n]
        self.assertIn('task A: none of its 3 acceptance lines names a test, command or check', note)
        notes = []
        plan.check(wave_dir_with('`pytest -q` shows 5', 'it returns 4 rows'), notes=notes)
        (note,) = [n for n in notes if 'decides each' in n]
        self.assertIn('task A: 1 of its 2 acceptance lines name no test, command or check (line 2)', note)

    def test_a_task_whose_lines_all_name_a_decider_gets_no_note(self):
        notes = []
        plan.check(wave_dir_with('`pytest -q` shows 5', 'tests/test_rows.py shows 4'), notes=notes)
        self.assertEqual([n for n in notes if 'decides each' in n], [])

    def test_with_refuse_a_new_line_is_refused_but_a_line_that_names_a_decider_is_not(self):
        cfg = dict(DEFAULTS, plan_acceptance='refuse')
        out = plan.check(wave_dir_with('it shows 3 rows', '`pytest tests/test_rows.py` exits 0'), cfg=cfg)
        bad = [p for p in out if 'decides it' in p]
        self.assertEqual(len(bad), 1, out)
        self.assertIn('acceptance line 1', bad[0])

    def test_with_refuse_the_refusal_is_for_each_new_line_and_not_a_note_besides(self):
        cfg = dict(DEFAULTS, plan_acceptance='refuse')
        notes = []
        out = plan.check(wave_dir_with('it shows 3 rows', 'it returns 4 rows'), cfg=cfg, notes=notes)
        self.assertEqual(len([p for p in out if 'decides it' in p]), 2, out)
        self.assertEqual([n for n in notes if 'decides each' in n], [])

    def test_when_git_cannot_say_what_is_on_main_nothing_is_refused_and_the_lines_are_noted(self):
        found, said = decider.plan_lines(
            {'w.json': {'tasks': [{'id': 'A', 'acceptance': ['it shows 3 rows']}]}},
            {'w.json': ''},
            lambda text, tid: 1,
            None,
            True,
            lambda line: '',
        )
        self.assertEqual(found, [])
        self.assertEqual(len(said), 1)

    def test_a_wave_whose_tasks_are_not_objects_is_left_to_the_plan_check_and_does_not_crash_the_notes(self):
        found, said = decider.plan_lines(
            {'w.json': {'tasks': ['not a task', 5, {'id': 'A', 'acceptance': 'not a list'}]}},
            {'w.json': ''},
            lambda text, tid: 1,
            set(),
            True,
            lambda line: '',
        )
        self.assertEqual((found, said), ([], []))

    def test_lines_on_main_is_none_when_git_cannot_list_it(self):
        tmp, root = repo_with_origin()
        self.assertIsNone(decider.lines_on_main(root, 'origin/no-such-branch', 'docs/plan'))

    def test_a_line_already_on_main_is_never_refused_and_a_new_one_that_names_nothing_is(self):
        tmp, root = repo_with_origin()
        d = Path(wave_dir_with('it shows 3 rows'))
        for p in d.rglob('*'):
            if p.is_file():
                (root / p.relative_to(d)).parent.mkdir(parents=True, exist_ok=True)
                (root / p.relative_to(d)).write_text(p.read_text())
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'plan')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertEqual(decider.lines_on_main(root, 'origin/main', 'docs/plan'), {'it shows 3 rows'})
        cfg = dict(DEFAULTS, plan_acceptance='refuse')
        out = plan.check(root, 'origin/main', cfg=cfg)
        self.assertEqual([p for p in out if 'decides it' in p], [], out)  # it is on main: not new
        wave = root / 'docs/plan/wave-1.json'
        wave.write_text(
            wave.read_text().replace('it shows 3 rows', 'it shows 3 rows", "it returns 4 rows')
        )  # a second, new line
        bad = [p for p in plan.check(root, 'origin/main', cfg=cfg) if 'decides it' in p]
        self.assertEqual(len(bad), 1, bad)
        self.assertIn('acceptance line 2', bad[0])

    def test_a_line_the_readable_rule_refuses_is_not_noted_a_second_time(self):
        notes = []
        out = plan.check(wave_dir_with('the page looks fine'), notes=notes)
        self.assertTrue([p for p in out if 'acceptance line 1' in p and 'no number' in p], out)
        self.assertEqual([n for n in notes if 'decides it' in n], [])

    def test_the_queue_pass_on_a_landed_plan_whose_lines_name_no_decider_is_not_stopped(self):
        tmp, root = repo_with_origin()
        d = Path(wave_dir_with('it shows 3 rows'))
        for p in d.rglob('*'):
            if p.is_file():
                target = root / p.relative_to(d)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(p.read_text())
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'plan')
        git_(root, 'push', '-q', 'origin', 'main')
        git_(root, 'fetch', '-q', 'origin')
        for setting in ('note', 'refuse'):
            self.assertEqual(queue.plan_in_use_problems(root, dict(DEFAULTS, plan_acceptance=setting)), [], setting)

    def test_moving_the_setting_from_refuse_to_note_lowers_a_guard_and_the_other_way_does_not(self):
        from projectasks import guardkeys

        self.assertEqual(guardkeys.weakens('plan_acceptance', 'refuse', 'note'), 'lowers')
        self.assertEqual(guardkeys.weakens('plan_acceptance', 'note', 'refuse'), '')
        self.assertTrue(guardkeys.is_guard('plan_acceptance'))
        self.assertEqual(guardkeys.ORDER['plan_acceptance'], ('note', 'refuse'))  # weakest first

    def test_changing_an_acceptance_line_of_a_task_with_an_open_card_reopens_it_once_and_a_second_look_does_not(self):
        tmp, root = repo_with_origin()

        def land(line, message):
            (root / 'docs/plan').mkdir(parents=True, exist_ok=True)
            (root / 'docs/plan/wave-1.json').write_text(tp.wave([tp.task('A', ['R-1', 'R-2'], acceptance=[line])]))
            (root / 'docs/program').mkdir(parents=True, exist_ok=True)
            (root / 'docs/program/PRD.md').write_text(tp.PRD)
            git_(root, 'add', '-A')
            git_(root, 'commit', '-q', '-m', message)
            git_(root, 'push', '-q', 'origin', 'main')
            git_(root, 'fetch', '-q', 'origin')
            return plan.requirement_signature(root, 'origin/main', dict(DEFAULTS), 'wave-1/A')

        built = land('it shows 3 rows', 'before')
        now = land('`pytest -q` shows 3 rows', 'the line now names its test')
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': built}, 'reqs': now}), ['task:acceptance'])
        self.assertEqual(flow.requirements_changed({'state': {'req_sig': now}, 'reqs': now}), [])

    def test_the_setting_takes_note_or_refuse_only(self):
        from sfk import common

        self.assertEqual(DEFAULTS['plan_acceptance'], 'note')
        bad = dict(DEFAULTS, plan_acceptance='sometimes')
        self.assertTrue([p for p in common.config_problems(bad) if 'plan_acceptance' in p], 'a wrong value is refused')


if __name__ == '__main__':
    unittest.main()
