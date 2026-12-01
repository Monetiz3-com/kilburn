"""A usage limit that says when it resets holds the card until then (the runner's tick, stand-in agents). Without a
time that can be read, or with one that has passed or is absurdly far off, the wait is the retry minutes as before."""

import unittest
from datetime import datetime, timezone

import test_runner
from reporting import pagenotes

from sfk import runner


def epoch(stamp):
    return int(datetime.strptime(stamp, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp())


class LimitResetTime(unittest.TestCase):
    source = test_runner.WaitsAreNotAttempts
    setUp = source.setUp
    at, failing, tick, state = source.at, source.failing, source.tick, source.state

    def hit(self, said):
        self.tick(self.failing(said))
        return self.state()['wait_until']

    def test_a_reset_time_in_the_tools_answer_is_when_the_card_tries_again(self):
        until = self.hit('AI usage limit reached|%d' % epoch('2026-11-22T17:00:00Z'))
        self.assertEqual(until, '2026-11-22T17:00:00Z')
        self.at('2026-11-22T12:31:00Z')  # the retry minutes are over, the limit is not
        self.tick(self.w.launch)
        self.assertEqual(self.w.ran, ['spec_writer'])  # only the run that hit the limit
        self.at('2026-11-22T17:01:00Z')
        self.tick(self.w.launch)
        self.assertEqual(self.w.ran, ['spec_writer', 'spec_writer'])

    def test_a_written_time_with_its_zone_is_read_too(self):
        self.assertEqual(self.hit('usage limit reached, resets at 2026-11-22T19:30:00+02:00'), '2026-11-22T17:30:00Z')

    def test_without_a_time_that_can_be_read_the_wait_is_the_retry_minutes(self):
        self.assertEqual(self.hit('usage limit reached. Your limit will reset at 5pm'), '2026-11-22T12:30:00Z')

    def test_a_time_that_has_passed_is_not_a_wait(self):
        self.assertEqual(self.hit('usage limit reached|%d' % epoch('2026-11-22T11:00:00Z')), '2026-11-22T12:30:00Z')

    def test_a_time_beyond_the_deadline_is_cut_to_it_so_a_person_is_asked_in_the_end(self):
        until = self.hit('usage limit reached|%d' % epoch('2031-01-01T00:00:00Z'))
        self.assertEqual(until, '2026-11-23T00:00:00Z')  # wait_deadline_minutes (twelve hours) from now

    def test_the_page_says_the_time_in_words(self):
        self.hit('usage limit reached|%d' % epoch('2026-11-22T17:00:00Z'))
        said = ' '.join(pagenotes.side_wait_notes(self.gh, self.cfg))
        self.assertIn('the factory tries again at %s' % runner.local_clock('2026-11-22T17:00:00Z'), said)

    def test_a_lost_connection_does_not_read_a_reset_time(self):
        self.assertEqual(self.hit('connection lost, resets at 2026-11-22T17:00:00Z'), '2026-11-22T12:30:00Z')


if __name__ == '__main__':
    unittest.main()
