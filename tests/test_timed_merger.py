"""A project's own process on a timer is found, said in plain words, and held against the cut-over. Every timed workflow
on main that nothing shows harmless goes on the administrator's list (a timer that calls a script can merge as well as
one that merges itself; no name is read as harmless), and the cut-over is done for each only when it is gone from main,
grants no write, or is named in `timers_checked`. Through set-up and the cut-over's own steps, with real workflows."""

import json
import re
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import cutover
from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin, sh

SCHEDULE = "  schedule:\n    - cron: '%s'\n"
MERGER = (
    'name: merge-labelled\non:\n' + SCHEDULE % '*/10 * * * *' + 'jobs:\n  merge:\n    runs-on: ubuntu-latest\n'
    '    steps:\n      - run: gh pr list --label ready-to-land --json number | xargs -n1 gh pr merge --squash\n'
)
SCRIPT = (  # merges by calling a script: nothing in the file says so
    'name: weekly-tidy\non:\n' + SCHEDULE % '0 4 * * 1' + 'jobs:\n  tidy:\n    runs-on: ubuntu-latest\n'
    '    steps:\n      - run: ./scripts/tidy.sh\n'
)
NIGHTLY = (  # no permissions block: what it may do depends on the repository's defaults, so it is not shown harmless
    'name: nightly\non:\n' + SCHEDULE % '0 3 * * *' + 'jobs:\n  build:\n    runs-on: ubuntu-latest\n'
    '    steps:\n      - run: make report\n'
)
READ_ONLY = (
    'name: report\non:\n' + SCHEDULE % '0 5 * * *' + 'permissions:\n  contents: read\njobs:\n  build:\n'
    '    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n'
)
ALL = {'merge.yml': MERGER, 'tidy.yml': SCRIPT, 'nightly.yml': NIGHTLY, 'report.yml': READ_ONLY}
CFG = {'main': 'main', 'old_queue_label': 'ready-to-land', 'old_queue_workflow': 'merge.yml'}


class TimedWorkflowsOnMain(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        (self.root / '.github' / 'workflows').mkdir(parents=True)
        (self.root / 'package.json').write_text('{"scripts": {"test": "jest"}}')  # the project's own tests
        for name, text in ALL.items():
            (self.root / '.github' / 'workflows' / name).write_text(text)
        self.land('their own timed workflows')

    def land(self, why):
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', why, cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'HEAD:main', cwd=self.root)
        sh('git', 'fetch', '-q', 'origin', cwd=self.root)

    def set_up(self):
        lines = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, project='existing', publish='n'), env={})
        return json.loads((self.root / '.factory' / 'config.json').read_text()), '\n'.join(lines)

    def steps(self, **more):
        gh = mock.Mock()
        gh.open_prs.return_value = []
        gh.workflow_runs.return_value = []
        return [step(gh, dict(CFG, **more), self.root) for step in (cutover.frozen, cutover.finished)]

    def workflow(self, name, text=None):
        path = self.root / '.github' / 'workflows' / name
        if text is None:
            sh('git', 'rm', '-q', str(path), cwd=self.root)
        else:
            path.write_text(text)

    def test_set_up_lists_every_timer_it_cannot_show_harmless_and_not_the_one_that_is(self):
        cfg, said = self.set_up()
        self.assertEqual((cfg['old_queue_label'], cfg['old_queue_workflow']), ('ready-to-land', 'merge.yml'))
        found = [x for x in said.splitlines() if x.startswith('I found that your project has its own merge')]
        self.assertEqual(len(found), 1)  # the owner is told of the one that says it merges, and only that one
        self.assertIn('merge.yml', found[0])
        admin = said.split('For whoever administers')[-1]
        self.assertIn('Confirm that merge.yml, nightly.yml, tidy.yml do not merge or push to main, or stop them', admin)
        self.assertNotIn('report.yml', admin)  # a top-level permissions block with no write, and no token
        self.assertIn(  # why a workflow is on the list: the three conditions, in the sentence the administrator reads
            'a workflow is shown harmless only when its file has a permissions block of its own at the top, grants no '
            'write, names no secret or token, uses only read-only actions and runs only commands that check or report',
            admin,
        )

    def test_the_cut_over_does_not_call_its_steps_done_while_one_is_on_main(self):
        for done, why in self.steps():
            self.assertFalse(done)
            self.assertIn('merge.yml, nightly.yml, tidy.yml', why)
            self.assertIn('`timers_checked` as', why)

    def test_a_timer_that_calls_a_script_is_held_though_nothing_in_its_file_says_merge(self):
        for name in ('merge.yml', 'nightly.yml'):
            self.workflow(name)
        self.land('only the script-calling one is left')
        for done, why in self.steps():
            self.assertFalse(done)
            self.assertIn('tidy.yml', why)

    def test_a_workflow_that_only_reads_does_not_hold_the_cut_over(self):
        for name in ('merge.yml', 'nightly.yml', 'tidy.yml'):
            self.workflow(name)
        self.land('only the read-only one is left')
        self.assertTrue(all(done for done, _ in self.steps()))

    def test_the_advice_is_cleared_by_removing_the_schedule_on_main(self):
        _, said = self.set_up()
        self.assertIn('remove each, or its schedule, from main', said)
        for name in ('merge.yml', 'nightly.yml', 'tidy.yml'):
            self.workflow(name, ALL[name].replace(SCHEDULE % ALL[name].split("cron: '")[1].split("'")[0], '  push:\n'))
        self.land('their schedules are removed')
        self.assertTrue(all(done for done, _ in self.steps()))

    def test_the_advice_is_cleared_by_listing_each_as_the_advice_writes_it_and_only_while_the_file_is_as_checked(self):
        _, said = self.set_up()
        self.assertIn('has been checked and named in the settings (timers_checked) as', said)
        entries = re.search(r'\(timers_checked\) as (.*?), which holds only while', said).group(1).split(', ')
        self.assertEqual(sorted(e.split(':')[0] for e in entries), ['merge.yml', 'nightly.yml', 'tidy.yml'])
        self.assertTrue(all(len(e.split(':')[1]) == 40 for e in entries))  # the file's blob id beside its name
        self.assertTrue(all(done for done, _ in self.steps(timers_checked=entries)))  # as the advice writes them
        self.assertFalse(any(done for done, _ in self.steps(timers_checked=entries[:2])))  # one left out holds it
        self.assertFalse(any(done for done, _ in self.steps(timers_checked=['merge.yml', 'nightly.yml', 'tidy.yml'])))
        self.workflow('tidy.yml', SCRIPT + '      - run: ./scripts/more.sh\n')  # the file changes after it was checked
        self.land('the checked file changed')
        for done, why in self.steps(timers_checked=entries):
            self.assertFalse(done)
            self.assertIn('tidy.yml:', why)
            self.assertNotIn('merge.yml', why)  # only the one that changed is held again

    def test_a_name_in_the_setting_that_is_no_longer_a_file_on_main_counts_for_nothing(self):
        _, said = self.set_up()
        entries = re.search(r'\(timers_checked\) as (.*?), which holds only while', said).group(1).split(', ')
        self.workflow('tidy.yml')
        self.land('gone')
        self.assertTrue(all(done for done, _ in self.steps(timers_checked=entries)))  # nothing left to hold
        self.workflow('tidy.yml', SCRIPT)
        self.land('back, as it was')  # the same file again is the same blob: the old check still stands for it
        self.assertTrue(all(done for done, _ in self.steps(timers_checked=entries)))

    def test_the_advice_is_cleared_by_a_file_that_grants_no_write_and_is_shown_to_do_none(self):
        for name in (
            'merge.yml',
            'nightly.yml',
            'tidy.yml',
        ):  # a permissions block alone shows nothing: they still push
            self.workflow(name, ALL[name].replace('jobs:', 'permissions:\n  contents: read\njobs:', 1))
        self.land('a block of permissions, and the same steps')
        self.assertFalse(any(done for done, _ in self.steps()))
        for name in ('merge.yml', 'nightly.yml', 'tidy.yml'):
            self.workflow(name, READ_ONLY)
        self.land('read-only, and shown to only run')
        self.assertTrue(all(done for done, _ in self.steps()))
        self.workflow('tidy.yml', READ_ONLY.replace('contents: read', 'contents: write'))
        self.land('a write is granted again')  # the word write is enough to hold it
        self.assertFalse(any(done for done, _ in self.steps()))

    def test_the_word_write_holds_in_any_case(self):
        for name in ('merge.yml', 'nightly.yml', 'tidy.yml'):
            self.workflow(name)
        for word in ('WRITE', 'Write', 'write-all', 'WRITE-ALL'):
            self.workflow('report.yml', READ_ONLY.replace('contents: read', 'pages: ' + word))
            self.land('a grant in the form: ' + word)
            self.assertFalse(any(done for done, _ in self.steps()), word)

    def test_a_secret_in_any_form_is_not_harmless_though_no_write_is_named(self):
        forms = (
            'env:\n          GH_TOKEN: ${{ secrets.LAND }}',
            "env:\n          GH_TOKEN: ${{ secrets['LAND'] }}",
            'env:\n          ALL: ${{ toJSON(secrets) }}',
            'with:\n          ssh-key: ${{ secrets . DEPLOY_KEY }}',
            'env:\n          GH_TOKEN: ${{ github . token }}',
            'env:\n          GH_TOKEN: ${{ env.GITHUB_TOKEN }}',
        )
        for name in ('merge.yml', 'nightly.yml', 'tidy.yml'):
            self.workflow(name)
        for form in forms:
            self.workflow('report.yml', READ_ONLY.replace('npm test', 'npm test\n        ' + form))
            self.land('a secret reaches a step as: ' + form.split(':', 1)[1].strip()[:20])
            self.assertFalse(any(done for done, _ in self.steps()), form)
        uses = READ_ONLY.replace(
            '    runs-on: ubuntu-latest\n    steps:\n      - run: npm test\n',
            '    uses: ./.github/workflows/x.yml\n    secrets: inherit\n',
        )
        self.workflow('report.yml', uses)
        self.land('a reusable workflow gets every secret')
        self.assertFalse(any(done for done, _ in self.steps()))

    def test_a_timer_on_main_that_this_checkout_does_not_have_is_still_seen(self):
        for name in ALL:
            (self.root / '.github' / 'workflows' / name).unlink()  # gone from the checkout only: main still has them
        for done, why in self.steps():
            self.assertFalse(done)
            self.assertIn('merge.yml', why)


if __name__ == '__main__':
    unittest.main()
