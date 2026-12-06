"""0.9.2, track D, group 3: six faults of the fourth walk of the first day (KI-50, KI-53, KI-56, KI-67, KI-68, KI-69),
each reproduced against the real code and written first: one test marked `expectedFailure` with its id (the gate stays
green, and the test turns into an "unexpected success" the day the fault is fixed: whoever fixes it removes the mark),
and a control beside it that passes now and must keep passing. The designs are in the part file of this group."""

import copy
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w14_adopt as ta
from adoption import cutover
from chatstart import planconvert
from management import choicewords, pagewords
from onboarding import publish, setup

from fake import CFG, FakeGitHub
from sfk import approvals, decisions
from sfk.common import DEFAULTS

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = '.factory/config.json'
HELD = 'ready; lands after the cut-over'


class TheSecondSetUpWithTheSameAnswers(unittest.TestCase):
    """KI-50: set-up opens its settings pull request whatever main holds: a second run with the same answers opens one
    that changes nothing."""

    def setUp(self):
        self.gh, self.said = FakeGitHub(), []
        self.gh.create_branch('main', 'x')
        self.gh.pushed['main'][SETTINGS] = '{"main": "main", "a": 1}\n'

    def open_with(self, *files):
        return publish.open_settings_pr(self.gh, 'main', list(files), self.said.append)

    def test_files_that_equal_main_open_no_pull_request(self):
        self.open_with((SETTINGS, '{"main": "main", "a": 1}\n'))
        self.assertEqual(self.gh.created_prs, [])  # it opens #1 today, and its diff is empty

    def test_control_settings_that_differ_from_main_open_one_pull_request(self):
        n = self.open_with((SETTINGS, '{"main": "main", "a": 2}\n'))
        self.assertEqual([p['number'] for p in self.gh.created_prs], [n])
        self.assertEqual(self.gh.pushed['factory/setup'][SETTINGS], '{"main": "main", "a": 2}\n')

    def test_control_one_file_equal_to_main_and_one_that_is_new_still_open_the_pull_request(self):
        self.open_with((SETTINGS, '{"main": "main", "a": 1}\n'), ('docs/starter.md', 'new\n'))
        self.assertEqual(len(self.gh.created_prs), 1)

    def test_control_the_same_changed_answers_twice_leave_one_pull_request(self):
        first = self.open_with((SETTINGS, '{"main": "main", "a": 2}\n'))
        second = self.open_with((SETTINGS, '{"main": "main", "a": 2}\n'))
        self.assertEqual(first, second)
        self.assertEqual(len(self.gh.created_prs), 1)


class TheFactorysOwnSpecPullRequestInTheCutOver(unittest.TestCase):
    """KI-53: the cut-over's "Held until it ends" list is every open pull request the machine marked ready or held,
    whoever wrote it; the factory's own spec pull request (`task/<id>.s`, opened by the builder account) is on it."""

    adopting = ta.AD11TheFactorysOwnFilesLandDuringAdoption.adopting
    opened = ta.AD11TheFactorysOwnFilesLandDuringAdoption.opened

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.p, _ = self.adopting(adoption='', old_queue_label='ready-to-merge')
        self.runner = copy.copy(self.p.gh)
        self.runner.me = 'runner-person'  # the page and the command read the marks as the runner

    def approved(self, pr, check):
        self.p.gh.review(pr, 'bot-review', 'APPROVED', 'Factory check: %s\nthe tests pass' % check)
        self.p.gh.review(pr, 'the-owner', 'APPROVED', '')
        self.p.run()
        marks = [s['description'] for s in self.p.gh.statuses(pr['head']['sha']) if s['context'] == 'factory/merge']
        self.assertEqual(marks, [HELD])  # the merge job really said it: the list below is read from this mark

    def test_the_factorys_own_spec_pull_request_is_not_held_until_the_cut_over_ends(self):
        from repo_helpers import manifest

        m = manifest('1', ['src/three.txt'], 'sh tests/acceptance/1/test_new.sh')
        m['docs/tasks/1/task.json']['kind'] = 'spec'
        spec = self.p.pr('1.s', dict(m, **{'tests/acceptance/1/test_new.sh': 'test -f src/three.txt\n'}))
        self.assertEqual(spec['user']['login'], self.p.cfg()['accounts']['builder'])  # written by the builder account
        self.approved(spec, 'spec_checker')
        self.assertEqual(cutover.held_changes(self.runner, self.p.cfg()), [])  # [1] today, the spec's own number

    def test_control_the_factorys_build_pull_request_is_held_until_the_cut_over_ends(self):
        build = self.p.pr('1', {'src/feature.txt': 'done\n'})
        self.approved(build, 'build_checker')
        self.assertEqual(cutover.held_changes(self.runner, self.p.cfg()), [build['number']])

    def test_control_a_spec_shaped_branch_of_a_person_is_still_listed(self):
        stranger = self.p.gh.open_pr(5, author='a-person', spec=True)
        self.p.gh.post_status(stranger['head']['sha'], 'factory/merge', 'pending', HELD)  # by the machine's account
        self.assertEqual(cutover.held_changes(self.runner, self.p.cfg()), [stranger['number']])

    def test_control_with_no_marked_pull_request_nothing_is_held(self):
        self.assertEqual(cutover.held_changes(self.runner, self.p.cfg()), [])


GUIDE = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
TOOL = ROOT / 'scripts' / 'releasing' / 'setversion.py'


class TheReleaseStepSetsTheVersion(unittest.TestCase):
    """KI-56: the guide's step 3 sets the version by a command that holds the number it writes as a literal (the first
    public release's), so a release that is not that one cannot be made with it as it stands."""

    def tree(self, old):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root = Path(t.name)
        files = {
            'pyproject.toml': 'name = "kilburn"\nversion = "%s"\n' % old,
            'scripts/sfk/__init__.py': "__version__ = '%s'\n" % old,
            'uv.lock': '[[package]]\nname = "kilburn"\nversion = "%s"\n' % old,
            'README.md': 'Status.\n\nVersion %s. A beta.\n' % old,
            'changes/a-note.md': 'Version %s. (a note is never edited)\n' % old,
        }
        for rel, text in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text)
        git = ['git', '-C', str(root)]
        subprocess.run(git + ['init', '-q'], check=True)
        subprocess.run(git + ['add', '-A'], check=True)
        return root

    def run_it(self, root, *args, ok=True):
        done = subprocess.run([sys.executable, str(TOOL), *args], cwd=root, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout

    def found(self, root):
        """The version each home of it states now."""
        return {
            rel: re.search(r'\d+\.\d+\.\d+', (root / rel).read_text()).group(0)
            for rel in ('pyproject.toml', 'scripts/sfk/__init__.py', 'uv.lock', 'README.md')
        }

    def test_the_command_sets_the_version_it_is_given(self):
        root = self.tree('0.9.1')
        self.run_it(root, '0.9.2')
        self.assertEqual(set(self.found(root).values()), {'0.9.2'}, self.found(root))

    def test_a_lower_version_and_a_malformed_one_are_refused_and_nothing_is_changed(self):
        root = self.tree('0.9.1')
        for bad in ('0.9.0', '1.0', 'next'):
            self.assertIn('is not', self.run_it(root, bad, ok=False))
        self.assertEqual(set(self.found(root).values()), {'0.9.1'})

    def test_the_guide_gives_the_tool_the_version_to_publish_and_holds_no_literal_to_write(self):
        self.assertIn('python3 scripts/releasing/setversion.py', GUIDE)
        self.assertNotIn("NEW = '", GUIDE)

    def test_control_the_command_sets_every_home_of_the_version_and_leaves_the_notes(self):
        root = self.tree('0.9.0')
        said = self.run_it(root, '0.9.1')  # the version the guide's literal names: the same with or without the fix
        self.assertEqual(set(self.found(root).values()), {'0.9.1'})
        self.assertIn('README.md set to 0.9.1', said)
        self.assertIn('Version 0.9.0.', (root / 'changes' / 'a-note.md').read_text())

    def test_control_the_kits_own_tree_has_one_version_in_its_three_homes_and_its_pages(self):
        from sfk import __version__

        pyproject = re.search(r'(?m)^version = "(.+)"$', (ROOT / 'pyproject.toml').read_text()).group(1)
        lock = re.search(r'name = "kilburn"\nversion = "(.+)"', (ROOT / 'uv.lock').read_text()).group(1)
        self.assertEqual({pyproject, lock}, {__version__})
        self.assertIn('Version %s.' % __version__, (ROOT / 'README.md').read_text())


BOARD = (
    '# Plan\n\n## Payments\n\n- [x] Export a CSV report\n- [ ] Import a CSV report\n\n'
    '## Board\n\n| id | task | status | owner |\n|----|------|--------|-------|\n'
    '| T-1 | Login page | Done | |\n| T-2 | Logout page | open | |\n| T-3 | | open | ann |\n'
)


def requirements(text):
    """The lines `oldplan take` would hand on as requirements: what `plan ids` reads, each as the quoted words."""
    return [said for _, said in planconvert.parts_of(planconvert.prepare(text))]


class TheOldPlansClosedTasksAndBlankFields(unittest.TestCase):
    """KI-67: `oldplan take` leaves a closed table row out (its status cell says done) but takes a ticked item as a
    requirement; and a blank table cell is dropped, so the next cell's words stand where the task's should."""

    def test_a_ticked_item_is_no_requirement(self):
        got = ' '.join(requirements(BOARD))
        self.assertNotIn('Export a CSV report', got)
        self.assertIn('Import a CSV report', got)

    def test_a_blank_table_field_says_it_is_blank_and_is_not_filled_from_the_next_cell(self):
        row = next(x for x in requirements(BOARD) if 'T-3' in x)
        self.assertIn('task (blank)', row)  # the heading names the field that is empty
        self.assertNotIn('“open | ann”', row)  # today the status stands where the task should

    def test_the_owner_is_told_how_many_ticked_items_were_left_out(self):
        said = []
        planconvert.refused('.', 'plan.md', BOARD, out=said.append)
        self.assertTrue(any('ticked item' in x and 'no requirement' in x for x in said), said)

    def test_control_an_open_item_and_an_open_row_are_taken_and_a_done_row_is_not(self):
        got = ' '.join(requirements(BOARD))
        self.assertIn('Import a CSV report', got)
        self.assertIn('Logout page', got)
        self.assertNotIn('Login page', got)  # its status cell says Done

    def test_control_a_row_with_every_cell_filled_keeps_its_own_words(self):
        text = '| id | task | status |\n|---|---|---|\n| T-9 | Print the report | open |\n'
        self.assertIn('Print the report | open', ' '.join(requirements(text)))


class TheRetryLineOfAParkedCard(unittest.TestCase):
    """KI-68: the line that offers a parked card's retry says "(choose it on the page)" on every project; on a project
    with a page in practice mode the page has no buttons, so the way to choose is the command the page prints."""

    STATE = {'parked': 'build', 'parked_from': 'build', 'parked_why': 'wait', 'wait_why': 'a service'}

    def retry_line(self, **cfg):
        text = choicewords.choices_text(1, self.STATE, dict(copy.deepcopy(DEFAULTS), page_issue=7, **cfg))
        return next(x for x in text.splitlines() if x.startswith('- Try again'))

    def test_with_a_page_and_no_buttons_the_retry_line_is_the_pages_own_command(self):
        line = self.retry_line(mode='practice')
        version = decisions.version_of(1, self.STATE)
        self.assertIn('approve-local --item card/1 --version %s --value retry' % version, line)
        self.assertNotIn('choose it on the page', line)

    def test_control_with_buttons_the_retry_line_says_to_choose_it_on_the_page(self):
        line = self.retry_line(mode='practice', approve_url='https://example.invalid/approve')
        self.assertTrue(line.endswith('(choose it on the page)'), line)

    def test_control_the_page_itself_prints_the_command_for_the_same_card_and_version(self):
        item = {'item': 'card/1', 'version': decisions.version_of(1, self.STATE), 'values': ['drop', 'retry']}
        said = pagewords.press_sentence(dict(DEFAULTS, mode='practice', page_issue=7), item)
        self.assertIn('approve-local --item card/1 --version %s --value VALUE' % item['version'], said)
        self.assertIn('There are no buttons here', said)


def owner_project(mode):
    """Settings in which the owner's own login is the account that lands work (as practice set-up writes them)."""
    cfg = copy.deepcopy(CFG)
    cfg.update(mode=mode, owners=['olive'])
    cfg['accounts'] = dict(
        cfg['accounts'], builder='acme-builder', reviewer='acme-reviewer', runner='olive', merger='olive'
    )
    return cfg


class ABlankModeInTheSettings(unittest.TestCase):
    """KI-69: a settings file whose `mode` is blank is read as practice: `doctor` finds no problem, and the owner's
    own login counts as the owner's when it lands work."""

    def doctor_says(self, mode):
        out = []
        count = setup.mode_lines(owner_project(mode), out.append)
        return count, out

    def test_doctor_refuses_a_blank_mode_and_says_to_set_it_to_practice_or_real(self):
        count, out = self.doctor_says('')
        problems = [x for x in out if x.startswith('PROBLEM')]
        self.assertEqual(count, 1, out)
        self.assertEqual(len(problems), 1, out)
        self.assertIn('mode', problems[0])
        self.assertIn('`practice` or `real`', problems[0])

    def test_a_blank_mode_does_not_count_the_owners_own_login_as_the_owners(self):
        self.assertIn('agent account', approvals.who_problem('olive', owner_project('')))

    def test_control_practice_is_no_problem_and_the_owners_own_login_counts(self):
        count, out = self.doctor_says('practice')
        self.assertEqual((count, [x for x in out if x.startswith('PROBLEM')]), (0, []))
        self.assertEqual(approvals.who_problem('olive', owner_project('practice')), '')

    def test_control_real_work_bars_the_owners_login_that_an_agent_account_is(self):
        self.assertIn('agent account', approvals.who_problem('olive', owner_project('real')))

    def test_control_a_blank_mode_gives_the_weakest_protection_word_as_before(self):
        self.assertEqual(approvals.strength(owner_project('')), 'practice')  # set-up always writes the mode


if __name__ == '__main__':
    os.environ.setdefault('FACTORY_SCAN_NO_LOCAL', '1')
    unittest.main()


class ASecondSetUpWithTheSameAnswersEndsWellWithNothingToMerge(unittest.TestCase):
    """KI-50 with the ending of N2: no pull request, exit 0, the settings kept, and the sentences say so."""

    def test_exit_zero_no_second_pull_request_and_the_sentence_says_nothing_to_merge(self):
        from onboarding import wizard
        from test_wizard import NINE, NineQuestions

        case = NineQuestions('run_')
        case.setUp()
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')

        def go():
            case.lines.clear()
            return wizard.run(
                case.root, out=case.lines.append, answers=NINE, env={}, prove=lambda *a: [], gh=(runner, builder)
            )

        self.assertEqual(go(), 0)
        first = len(builder.created_prs)
        self.assertEqual(first, 1)
        builder.pushed.setdefault('main', {}).update(builder.pushed['factory/setup'])  # the owner merged it
        builder.merge(builder.prs[0], 'a-person')
        self.assertEqual(go(), 0)
        said = '\n'.join(case.lines)
        self.assertEqual(len(builder.created_prs), first)
        self.assertIn('main already holds these settings', said)
        self.assertNotIn('merge the settings pull request', said)
        self.assertTrue((case.root / '.factory' / 'config.json').exists())
