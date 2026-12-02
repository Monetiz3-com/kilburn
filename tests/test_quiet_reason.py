"""The page's agents line says why nothing started, when nothing did: through the runner's own loop (one pass) and the
page's own entry; and says nothing of it when an agent started."""

import json
import unittest
from unittest import mock

import test_circling as base
from reporting import haltside, heartbeat

from sfk import circle, halts, page, runner
from sfk.common import SettingsRefused, fmt, halt_file, now


class Quiet(unittest.TestCase):
    failing_card, launch = base.Circling.failing_card, base.Circling.launch

    def setUp(self):
        base.Circling.setUp(self)
        # the machine as stated, not as measured: the line under test names what holds the agents back, and a busy
        # machine (the fast set itself filling the disk) would name the disk instead of the reason each test sets up
        self.cfg['agent_budget'] = dict(
            self.cfg.get('agent_budget') or {}, host_memory_mb=64 * 1024, host_cpus=16, host_disk_mb=500 * 1024
        )

    def pass_(self, **kw):
        runner.loop(self.gh, self.cfg, self.root, once=True, out=lambda *_: None, launch=self.launch, **kw)

    def line(self):
        return heartbeat.at(self.gh, self.cfg, self.root, 'runner', 'agents')  # what the page's agents line reads

    def test_a_halted_team_is_said_on_the_page(self):
        halt_file(self.root).parent.mkdir(parents=True, exist_ok=True)
        halt_file(self.root).write_text(json.dumps({'reason': 'a thing', 'role': 'builder'}))
        self.pass_()
        self.assertIn('the team is stopped until you start it again on this page', self.line())

    def test_another_runner_holding_the_project_is_said_on_the_page(self):
        halts.take_over(self.gh, self.cfg, self.root)
        mark = [c for c in self.gh.comments_[99] if c['body'].startswith(halts.RUNNER)][0]
        mark['body'] = '%s%s -->\nHeld.' % (
            halts.RUNNER,
            json.dumps({'id': 'another', 'host': 'elsewhere', 'at': fmt(now())}),
        )
        with mock.patch.dict('os.environ', {'FACTORY_NOW': '2026-11-22T00:06:00Z'}):  # GitHub's clock, minutes in
            self.pass_()
        self.assertIn('holds this project', self.line())

    def test_a_usage_limit_on_a_side_is_said_on_the_page(self):
        self.failing_card(1)
        later = fmt(now().replace(year=now().year + 1))
        self.pass_(side_holds={runner.side_of(self.cfg, 'builder'): {'why': 'a usage limit', 'until': later}})
        self.assertIn('waiting: a usage limit on the', self.line())

    def test_the_circling_hold_is_said_on_the_page(self):
        for n in (1, 2, 3):
            self.failing_card(n)
        self.pass_()
        self.failing_card(4)
        self.pass_(card=4)
        self.assertIn('same failure came up on 3 cards', self.line())

    def test_a_pass_where_one_card_is_held_and_another_starts_an_agent_says_nothing_of_the_hold(self):
        self.failing_card(4)  # its build is held
        self.gh.add_issue(5, base.CARD, labels=('factory',))  # a new card: its spec writer starts
        with mock.patch.object(circle, 'held', lambda gh, cfg, root: {'[fl:x]': ('FAIL', ['1', '2', '3'])}):
            self.pass_()
        self.assertIn('spec_writer', self.started)
        self.assertNotIn('same failure came up', self.line())  # something started: no reason is given

    def test_a_pass_that_starts_an_agent_says_nothing_of_a_stop(self):
        self.failing_card(1)
        self.pass_()
        self.assertNotIn('No agent starts', self.line())
        self.assertNotIn('waiting', self.line())
        self.assertIn('builder', self.started)

    def test_an_unreadable_halt_is_said_in_the_runners_own_lines_since_the_page_has_nowhere_to_keep_it(self):
        reasons = []
        with mock.patch.object(
            page, 'page_issue', side_effect=SettingsRefused('the settings on main are not valid JSON')
        ):
            runner.tick(self.gh, self.cfg, self.root, launch=self.launch, quiet=reasons)
        self.assertIn(haltside.unreadable(SettingsRefused('the settings on main are not valid JSON')), reasons)


if __name__ == '__main__':
    unittest.main()
