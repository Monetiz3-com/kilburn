"""A workflow on a timer is found whatever form its YAML gives the key: a block, a flow map, a quoted key, a list of
triggers. The cut-over steps 1 and 2 are held by every one of them (a timed merge that the cut-over cannot see runs on
beside the factory). The rule is the word `schedule` outside a comment, not a list of spellings; through the real path:
git's tree, `timers.unproven` and the cut-over's own steps."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import cutover, timers
from onboarding import setup
from readers import workflows

from helpers import repo_with_origin, sh

JOBS = 'jobs:\n  merge:\n    runs-on: ubuntu-latest\n    steps:\n      - run: gh pr merge --squash 1\n'
FORMS = {
    'block': "on:\n  schedule:\n    - cron: '*/10 * * * *'\n",
    'inline-map': "on: {schedule: [{cron: '*/10 * * * *'}]}\n",
    'inline-map-quoted-key': 'on: {"schedule": [{cron: \'*/10 * * * *\'}]}\n',
    'single-quoted-key': "on:\n  'schedule':\n    - cron: '*/10 * * * *'\n",
    'double-quoted-key': 'on:\n  "schedule":\n    - cron: "*/10 * * * *"\n',
    'listed-trigger': 'on: [push, schedule]\n',
    'one-trigger': 'on: schedule\n',
    'list-items': 'on:\n  - push\n  - schedule\n',
    'beside-other-triggers': "on: {push: {branches: [main]}, schedule: [{cron: '0 0 * * *'}]}\n",
    'after-a-hash-in-a-quote': 'on: {push: {branches: ["a #b"]}, schedule: [{cron: \'0 0 * * *\'}]}\n',
    'crlf': "on:\r\n  schedule:\r\n    - cron: '0 0 * * *'\r\n",
}
NOT_TIMED = {
    'push-only': 'on:\n  push:\n    branches: [main]\n',
    'a-longer-word': 'on:\n  push:\nenv:\n  SCHEDULED_FOR: x\n  reschedule-me: y\n',
}


class TimersInEveryForm(unittest.TestCase):
    def folder(self, files):
        self.tmp, self.root = repo_with_origin()
        folder = self.root / '.github' / 'workflows'
        folder.mkdir(parents=True)
        for name, text in files.items():
            (folder / (name + '.yml')).write_bytes((text + JOBS).encode())
        sh('git', 'add', '-A', cwd=self.root)
        sh('git', 'commit', '-q', '-m', 'workflows', cwd=self.root)
        sh('git', 'push', '-q', 'origin', 'HEAD:main', cwd=self.root)
        sh('git', 'fetch', '-q', 'origin', cwd=self.root)

    def test_every_form_of_the_key_is_found(self):
        self.folder(FORMS)
        self.assertEqual(
            sorted(n for n, _ in timers.unproven(self.root, 'refs/remotes/origin/main')),
            sorted(f + '.yml' for f in FORMS),
        )

    def test_what_is_not_a_timer_is_not_held(self):
        self.folder(NOT_TIMED)
        self.assertEqual(timers.unproven(self.root, 'refs/remotes/origin/main'), [])

    def test_a_word_only_in_a_comment_is_held_too_the_safe_side_and_cleared_the_same_way(self):
        self.folder({'commented': "on:\n  push:\n  # schedule:\n  #   - cron: '0 0 * * *'\n"})
        held = timers.unproven(self.root, 'refs/remotes/origin/main')
        self.assertEqual([n for n, _ in held], ['commented.yml'])
        self.assertEqual(timers.unproven(self.root, 'refs/remotes/origin/main', checked=[held[0][1]]), [])

    def test_a_word_only_in_a_string_is_held_and_the_administrator_clears_it_by_its_entry(self):
        self.folder({'says-it': 'on: push\nenv:\n  NOTE: "the schedule is weekly"\n'})
        held = timers.unproven(self.root, 'refs/remotes/origin/main')
        self.assertEqual([n for n, _ in held], ['says-it.yml'])
        self.assertEqual(timers.unproven(self.root, 'refs/remotes/origin/main', checked=[held[0][1]]), [])

    def test_the_cut_over_steps_are_held_by_a_timer_in_flow_style_and_by_one_with_a_quoted_key(self):
        for name in ('inline-map', 'inline-map-quoted-key'):
            self.folder({name: FORMS[name]})
            gh = mock.Mock()
            gh.open_prs.return_value = []
            gh.workflow_runs.return_value = []
            for step in (cutover.frozen, cutover.finished):
                done, why = step(gh, {'main': 'main', 'old_queue_label': 'ready-to-land'}, self.root)
                self.assertFalse(done, name)
                self.assertIn(name + '.yml', why)

    def test_the_doctors_reader_sees_every_form_too_so_it_says_what_the_cut_over_waits_on(self):
        self.folder(FORMS)
        seen = {name for name, _, _ in workflows.scheduled_workflows(self.root)}
        self.assertEqual(seen, {f + '.yml' for f in FORMS})
        said = []
        setup.timer_problems(self.root, said.append, adopted=True)
        self.assertIn('its cut-over waits until each is removed or listed (timers_checked)', said[0])
        self.assertTrue(any('a schedule in a form not read here' in line for line in said))  # no cron line to read


if __name__ == '__main__':
    unittest.main()
