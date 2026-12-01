"""A day's limit of use per model family. Each run leaves its use on its card; the last day's use is added
up from those records on GitHub; a family at its limit starts no new run and the page says so in plain words; it lifts
when the use is a day old. Through the runner's tick, with the in-memory GitHub."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import test_runner as tr
from reporting import pagenotes

from sfk import common, flow, use


class DayLimit(unittest.TestCase):
    """The same fake GitHub, config and clock as the waits' tests (the card starts at its spec: the secondary side,
    family claude, writes it)."""

    tick = tr.WaitsAreNotAttempts.tick
    state = tr.WaitsAreNotAttempts.state

    def setUp(self):
        tr.WaitsAreNotAttempts.setUp(self)
        self.me = self.gh.login()

    def ran_a_tick(self):
        return self.tick(self.w.launch)

    def test_a_run_leaves_its_use_on_its_card_from_the_tokens_the_tool_reported(self):
        def launch(cfg, role, text, cwd, log_dir):
            ok, _ = self.w.launch(cfg, role, text, cwd, log_dir)
            log = Path(tempfile.mkdtemp()) / 'agent.log'
            answer = json.dumps({'usage': {'input_tokens': 700, 'output_tokens': 77, 'cache_read_input_tokens': 0}})
            log.write_text('$ x\nexit 0\n--- prompt\np\n--- stdout\n%s\n--- stderr\n\n' % answer)
            return ok, log

        self.tick(launch)
        said = [c['body'] for c in self.gh.comments(1) if c['body'].startswith('Factory use: ')]
        self.assertEqual(len(said), 1, said)
        self.assertRegex(said[0], r'^Factory use: claude 777 tokens \d+\.\d min$')

    def test_a_family_at_its_limit_starts_no_new_run_and_the_page_says_so(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.gh.comment(1, 'Factory use: claude 900 tokens 3.0 min')
        line = self.ran_a_tick()[0]
        self.assertEqual(self.w.ran, [])
        self.assertIn('waiting: day limit on the secondary side', line)
        note = pagenotes.side_wait_notes(self.gh, self.cfg)[0]
        self.assertIn("has reached the day's limit of use you set (900 tokens used in the last day", note)
        self.assertIn('and the limit is 500', note)
        self.assertIn('what is running finishes', note)
        self.assertIn('not what a subscription charges', note)

    def test_the_other_family_is_not_held(self):
        self.cfg['day_limit_tokens'] = {'gpt': 500}
        self.gh.comment(1, 'Factory use: gpt 900 tokens 3.0 min')
        self.ran_a_tick()
        self.assertEqual(self.w.ran, ['spec_writer'])  # claude writes the spec; only gpt is at its limit

    def test_a_tool_that_reports_no_tokens_is_held_by_minutes(self):
        self.cfg['day_limit_minutes'] = {'claude': 90}
        self.gh.comment(1, 'Factory use: claude 0 tokens 95.0 min')
        self.ran_a_tick()
        self.assertEqual(self.w.ran, [])
        self.assertIn('95 minutes used in the last day', pagenotes.side_wait_notes(self.gh, self.cfg)[0])

    def test_the_hold_lifts_when_enough_of_the_use_is_a_day_old(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.gh.comment(1, 'Factory use: claude 900 tokens 3.0 min')
        self.ran_a_tick()
        self.assertEqual(self.w.ran, [])
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-23T12:00:00Z'}):  # a day and a half later
            self.ran_a_tick()
        self.assertEqual(self.w.ran, ['spec_writer'])

    def test_use_under_the_limit_holds_nothing_and_no_limit_means_none(self):
        self.gh.comment(1, 'Factory use: claude 900 tokens 3.0 min')
        self.assertEqual(use.holds(self.gh, self.cfg, self.me), {})  # no limit set
        self.cfg['day_limit_tokens'] = {'claude': 5000}
        self.assertEqual(use.holds(self.gh, self.cfg, self.me), {})

    def test_the_hold_lasts_until_enough_use_is_old_not_only_the_oldest_record(self):
        self.cfg['day_limit_tokens'] = {'claude': 300}
        for _ in range(3):
            self.gh.comment(1, 'Factory use: claude 200 tokens 1.0 min')
        records = [c for c in self.gh.comments(1) if c['body'].startswith('Factory use: ')]
        second = common.fmt(flow._time(records[1]['created_at']) + use.DAY)
        held = use.holds(self.gh, self.cfg, self.me)
        self.assertEqual({h['until'] for h in held.values()}, {second})  # the oldest alone leaves 400: still over 300

    def test_a_record_a_day_old_comes_back_from_the_listing_and_does_not_count(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}  # GitHub's `since` follows the last edit: an old record can come
        self.gh.comment(1, 'Factory use: claude 900 tokens 3.0 min')
        [c for c in self.gh.comments_[1] if c['body'].startswith('Factory use: ')][0]['created_at'] = (
            '2026-11-19T00:00:00Z'
        )
        self.assertEqual(use.holds(self.gh, self.cfg, self.me), {})

    def test_only_the_runners_own_records_count(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.gh.me = 'someone-else'
        self.gh.comment(1, 'Factory use: claude 900 tokens 3.0 min')  # a person's comment that looks like a record
        self.gh.me = self.me
        self.ran_a_tick()
        self.assertEqual(self.w.ran, ['spec_writer'])

    def test_a_wrong_limit_is_said_in_words(self):
        cfg = dict(self.cfg, day_limit_tokens={'claude': 'many'}, day_limit_minutes={'nobody': 10})
        said = ' '.join(common.kind_problems(cfg))
        self.assertIn('day_limit_tokens.claude must be a number above zero', said)
        self.assertIn("day_limit_minutes names the family 'nobody'", said)


if __name__ == '__main__':
    unittest.main()
