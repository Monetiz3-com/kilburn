"""0.9.2 track Q: a run whose tool reported no tokens is recorded as unknown, never as zero; a day's limit still
holds it by its minutes, and a card's cost says "N tokens + unknown" when some runs reported none."""

import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_report_wave as waves
import test_w21_day_limit as day
from reporting import pagenotes, report_wave

from sfk import use


class AnUnreportedTokenCountIsUnknown(unittest.TestCase):
    setUp = day.DayLimit.setUp
    tick = day.DayLimit.tick
    state = day.DayLimit.state
    ran_a_tick = day.DayLimit.ran_a_tick

    def bodies(self):
        return [c['body'] for c in self.gh.comments(1) if c['body'].startswith('Factory use: ')]

    def test_a_tool_that_reports_no_tokens_leaves_unknown_on_the_card_not_zero(self):
        self.tick(self.w.launch)  # the fake tool writes no log: nothing to read
        use.record(self.gh, 1, 'claude', None, 3.0)
        self.assertEqual(self.bodies()[-1], 'Factory use: claude unknown tokens 3.0 min')

    def test_a_run_that_reported_zero_tokens_says_zero_and_one_that_reported_some_says_them(self):
        use.record(self.gh, 1, 'claude', 0, 1.0)
        use.record(self.gh, 1, 'claude', 777, 2.0)
        self.assertEqual(
            self.bodies(), ['Factory use: claude 0 tokens 1.0 min', 'Factory use: claude 777 tokens 2.0 min']
        )

    def test_a_run_through_the_runner_with_no_tokens_in_its_answer_is_unknown(self):
        def launch(cfg, role, text, cwd, log_dir):
            ok, _ = self.w.launch(cfg, role, text, cwd, log_dir)
            log = Path(tempfile.mkdtemp()) / 'agent.log'
            log.write_text('$ x\nexit 0\n--- prompt\np\n--- stdout\n%s\n--- stderr\n\n' % json.dumps({'usage': {}}))
            return ok, log

        self.tick(launch)
        self.assertRegex(self.bodies()[0], r'^Factory use: claude unknown tokens \d+\.\d min$')

    def test_an_unknown_count_is_held_by_its_minutes_and_counts_nothing_to_a_token_limit(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.gh.comment(1, 'Factory use: claude unknown tokens 3.0 min')
        self.ran_a_tick()
        self.assertEqual(self.w.ran, ['spec_writer'])  # not at the token limit: unknown is not 500
        self.w.ran.clear()
        self.cfg['day_limit_minutes'] = {'claude': 90}
        self.gh.comment(1, 'Factory use: claude unknown tokens 95.0 min')
        self.ran_a_tick()
        self.assertEqual(self.w.ran, [])
        self.assertIn('98 minutes used in the last day', pagenotes.side_wait_notes(self.gh, self.cfg)[0])


class ACardsCostSaysWhatIsUnknown(unittest.TestCase):
    me = 'runner-person'

    def comments(self, *lines):
        return [{'body': x, 'user': {'login': self.me}} for x in lines]

    def cost(self, *lines):
        return report_wave.card_cost(self.comments(*lines), self.me)

    def test_runs_that_reported_and_runs_that_did_not_are_both_said(self):
        c = self.cost('Factory use: claude 12000 tokens 4.0 min', 'Factory use: claude unknown tokens 2.0 min')
        self.assertEqual((c['runs'], c['tokens'], c['unknown'], c['minutes']), (2, 12000, 1, 6.0))
        self.assertEqual(report_wave.tokens_said(c), '12,000 tokens + unknown')

    def test_every_run_unknown_is_unknown_not_not_reported(self):
        c = self.cost('Factory use: claude unknown tokens 2.0 min')
        self.assertEqual(report_wave.tokens_said(c), 'tokens unknown')

    def test_the_old_zero_and_a_card_with_no_record_keep_their_words(self):
        self.assertEqual(
            report_wave.tokens_said(self.cost('Factory use: claude 0 tokens 2.0 min')), 'tokens not reported'
        )
        self.assertEqual(report_wave.tokens_said(self.cost()), 'tokens not reported')
        self.assertEqual(report_wave.tokens_said(self.cost('Factory use: claude 900 tokens 2.0 min')), '900 tokens')

    def test_the_wave_report_prints_the_mixed_line(self):
        w = waves.Wave
        t = type(
            'T', (unittest.TestCase,), {'setUp': w.setUp, 'wave': w.wave, 'card': w.card, 'runTest': lambda self: None}
        )()
        t.setUp()
        t.card(1, 'a', created='2020-01-01T00:00:00Z')
        for line in ('Factory use: claude 12000 tokens 4.0 min', 'Factory use: claude unknown tokens 2.0 min'):
            t.gh.say(1, t.gh.me, line)
        out = []
        report_wave.run(t.root, t.cfg, t.gh, 1, out=out.append)
        self.assertTrue([x for x in out if '12,000 tokens + unknown' in x], out)


class ATokensOnlyLimitCannotHoldATierThatReportsNoTokens(unittest.TestCase):
    setUp = day.DayLimit.setUp

    def blind(self):
        return use.blind(self.gh, self.cfg, self.me)

    def runs(self, n, tokens='unknown'):
        for _ in range(n):
            self.gh.comment(1, 'Factory use: claude %s tokens 2.0 min' % tokens)

    def test_three_unknown_runs_under_a_tokens_only_limit_are_said_and_the_page_says_it_too(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.runs(3)
        said = (
            "claude's tool reported no tokens in 3 runs: a limit in tokens (day_limit_tokens) cannot hold it; "
            'a limit in minutes (day_limit_minutes) can'
        )
        self.assertEqual(self.blind(), [said])
        self.assertTrue([x for x in pagenotes.side_wait_notes(self.gh, self.cfg) if said in x])

    def test_one_run_says_run_not_runs(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.runs(1)
        self.assertIn('in 1 run:', self.blind()[0])

    def test_with_a_limit_in_minutes_too_or_runs_that_reported_or_no_token_limit_nothing_is_said(self):
        self.runs(3)
        self.assertEqual(self.blind(), [])  # no token limit at all
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.cfg['day_limit_minutes'] = {'claude': 90}
        self.assertEqual(self.blind(), [])  # the minutes hold it
        self.cfg.pop('day_limit_minutes')
        self.assertEqual(len(self.blind()), 1)

    def test_runs_that_reported_tokens_say_nothing(self):
        self.cfg['day_limit_tokens'] = {'claude': 500}
        self.runs(3, '100')
        self.assertEqual(self.blind(), [])


if __name__ == '__main__':
    unittest.main()
