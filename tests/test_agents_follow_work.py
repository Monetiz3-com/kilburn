"""The number of agents follows the work, inside a least and a most the owner sets (the runner's tick, the in-memory
GitHub and stand-in agents; the memory the machine has free is given, never read from the computer running the test).

Each case holds its agents until the turned-away cards have said so, with events and not with time, so the count that
started is the count the rule allows."""

import copy
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import agentwords, pagerender, slotlines

from fake import CFG, FakeGitHub
from sfk import agents, budget, flow, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'
GB = 1024
BIG = {'memory_mb': 64 * GB, 'cpus': 64, 'disk_mb': 1000 * GB}  # free now: more than any case here needs


def no_gate(gh, cfg, root, f):
    return False


FASTER = ' Cards wait for an agent: "factory pace faster" lets one more run.'
NOT_MORE = ' Cards wait for an agent, and a faster pace would not start more now.'


class Agents(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.started, self.go, self.lock = [], threading.Event(), threading.Lock()

    def launch(self, cfg, role, text, cwd, log_dir):
        with self.lock:
            self.started.append((int(Path(log_dir).name), role))
        self.go.wait(10)  # holds its slot until the test has seen who was turned away
        return True, None

    def builder_card(self, n):
        self.gh.add_issue(n, CARD, labels=['factory', 'stage/build'])
        self.gh.land_spec(n)

    def review_card(self, n):
        self.gh.add_issue(n, CARD, labels=['factory', 'stage/review'])
        self.gh.land_spec(n)
        self.gh.open_pr(n, head='%040x' % n)
        self.gh.set_checks('%040x' % n)

    def waiting(self):
        p = self.root / '.factory' / 'slots' / 'waiting.json'
        return json.loads(p.read_text()) if p.exists() else {}

    def run_tick(self, b, until_waiting, card=None, started=None):
        """One tick in a thread; returns once `until_waiting` cards have been turned away (and `started` agents
        run), with the agents still held. `finish()` lets them go and returns the tick's lines."""
        out = []
        t = threading.Thread(
            target=lambda: out.extend(
                runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate, budget=b, card=card)
            )
        )
        t.start()
        deadline = time.time() + 10
        while time.time() < deadline:
            if len(self.waiting()) >= until_waiting and (started is None or len(self.started) >= started):
                break
            time.sleep(0.02)
        self.go_after = (t, out)

    def finish(self):
        self.go.set()
        self.go_after[0].join(10)
        return self.go_after[1]

    def test_the_most_is_parallel_and_the_work_is_the_cards_that_wait(self):
        self.cfg['parallel'] = 4
        for n in range(1, 7):
            self.gh.add_issue(n, CARD)
        b = budget.Budget(self.cfg, self.root, BIG)
        self.run_tick(b, 0, started=4)
        self.assertEqual(len(self.started), 4)  # six cards wait, four are allowed
        self.finish()
        self.assertIn('parallel 4', slotlines.report(self.cfg, self.root, BIG)[0])
        two = budget.Budget(self.cfg, self.root, BIG)
        two.new_tick({'waiting': 2})  # two cards wait: two agents, though four are allowed
        self.assertIn('2 slots: cards waiting 2 (the least is 1) (parallel is 4)', two.reason)

    def test_a_memory_that_cannot_be_read_gives_the_least_not_the_most(self):
        self.cfg.update(parallel=4, agents_least=2)
        for n in range(1, 6):
            self.gh.add_issue(n, CARD)
        b = budget.Budget(self.cfg, self.root, dict(BIG, memory_mb=0))
        self.run_tick(b, 3, started=2)
        self.assertEqual(len(self.started), 2)
        self.assertEqual(len(self.finish()), 5)

    def test_a_family_that_hit_its_limit_lately_runs_the_least_until_a_run_works(self):
        self.cfg['parallel'] = 4
        for n in range(1, 5):
            self.gh.add_issue(n, CARD)
        side = runner.run_side(self.cfg, {'run': 'spec_writer'})
        state = {'side_wait': {'side': side, 'why': 'usage limit', 'until': '2026-11-22T12:00:00Z'}, 'ledger': 1}
        self.gh.say(1, self.gh.login(), runner.state_body(state))
        for when, expect in (('2026-11-22T12:30:00Z', 1), ('2026-11-22T14:00:00Z', 4)):  # half an hour on; two hours on
            self.started.clear()
            self.go = threading.Event()
            with mock.patch.dict('os.environ', {'FACTORY_NOW': when}):
                b = budget.Budget(self.cfg, self.root, BIG)
                self.run_tick(b, 3 if expect == 1 else 0, started=expect)
                self.assertEqual(len(self.started), expect, when)
                self.finish()

    def test_no_new_build_while_reviews_wait_beyond_the_count(self):
        self.cfg.update(parallel=6, build_pause_reviews=3)
        for n in (1, 2, 3):
            self.review_card(n)
        self.builder_card(4)
        b = budget.Budget(self.cfg, self.root, BIG)
        self.run_tick(b, 1, started=3)
        self.assertEqual(sorted(r for _, r in self.started), ['build_checker'] * 3)  # the reviews run, the build waits
        self.assertIn('finishing first: 3 reviews wait', self.waiting()['4']['why'])
        lines = self.finish()
        self.assertTrue(any('#4' in x and 'finishing first' in x for x in lines), lines)
        self.started.clear()
        self.go = threading.Event()
        self.cfg['build_pause_reviews'] = 4  # one more review would have to wait before the build is held
        self.run_tick(budget.Budget(self.cfg, self.root, BIG), 0, started=4)
        self.assertIn((4, 'builder'), self.started)
        self.finish()

    def test_a_slot_is_kept_for_a_review_so_builders_never_starve_it(self):
        self.cfg.update(parallel=2, review_reserve=1)
        self.builder_card(1)
        self.builder_card(2)
        self.review_card(3)
        b = budget.Budget(self.cfg, self.root, BIG)
        self.run_tick(b, 0, card=1, started=1)  # the first builder takes a slot and holds it
        first = self.go_after
        out = runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate, budget=b, card=2)
        self.assertTrue(any('1 slot kept for reviews' in x for x in out), out)  # the second builder may not
        self.go_after = first
        self.run_tick(b, 0, card=3, started=2)  # the review takes the slot that was kept
        reviews = self.go_after
        self.assertEqual(sorted(self.started), [(1, 'builder'), (3, 'build_checker')])
        self.go.set()
        first[0].join(10)
        reviews[0].join(10)
        self.assertEqual(flow.stage_of(self.gh.issue(2)), 'build')  # turned away: not failed, not moved

    def test_the_sentence_says_how_many_run_of_how_many_and_the_one_reason(self):
        self.cfg['parallel'] = 4
        memory_for_two = dict(BIG, memory_mb=2 * 2048 + 1024)
        say = lambda h, facts: agentwords.sentence(self.cfg, h, facts)  # noqa: E731
        self.assertEqual(
            say(memory_for_two, {'waiting': 6}),
            '2 agents can run at once of the 4 allowed: the computer has memory free for only 2 right now.'
            + NOT_MORE,  # cards wait, and a faster pace would not start more: the memory holds it
        )
        self.assertEqual(
            say(BIG, {'waiting': 6}),
            '4 agents can run at once of the 4 allowed: that is the most you allow.' + FASTER,
        )
        self.assertEqual(say(BIG, {'waiting': 1}), '1 agent can run at once of the 4 allowed: only 1 card waits.')
        self.assertIn('free memory cannot be read', say(dict(BIG, memory_mb=0), {'waiting': 6}))
        self.assertIn('No new build starts until fewer than 3 reviews wait.', say(BIG, {'waiting': 6, 'reviews': 3}))

    def test_free_memory_is_not_given_back_for_the_agents_that_run(self):
        self.cfg['parallel'] = 5
        slots = self.root / '.factory' / 'slots'
        slots.mkdir(parents=True)
        for i in (0, 1):  # two agents run, and use less than their budget: the free memory already says so
            (slots / ('%d.json' % i)).write_text(
                json.dumps({'pid': 1, 'pgid': os.getpgrp(), 'card': i, 'role': 'builder', 'side': 'primary'})
            )
        free = dict(BIG, memory_mb=3 * 2048 + 1024)
        with mock.patch.object(budget, 'host', lambda cfg, root: dict(free)):
            self.assertEqual(budget.Budget(self.cfg, self.root).n, 3)  # not 5: nothing is counted twice

    def test_a_family_that_hit_its_limit_lately_is_named_in_the_sentence(self):
        said = agentwords.sentence(self.cfg, BIG, {'waiting': 6, 'probing': {'primary'}})
        self.assertIn('The primary side hit its usage limit lately, so it runs 1 at a time.', said)

    def test_the_page_shows_what_the_runner_said_not_what_the_machine_that_writes_it_measures(self):
        from test_w13_page import waiting_card

        from sfk import mergejob, page

        self.addCleanup(mock.patch.stopall)
        p, _ = waiting_card({'parallel': 4})
        for n in (2, 3, 4):
            p.gh.add_issue(n, CARD, title='Card %d' % n)
        cfg = p.cfg()
        # no runner has spoken: no sentence, rather than the writing machine's own count
        self.assertEqual(page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})[1]['agents'], '')
        # the runner's pass says its count (here: memory for two) and the page of another machine repeats it
        b = budget.Budget(cfg, p.root, dict(BIG, memory_mb=2 * 2048 + 1024))
        patched = mock.patch.object(runner, 'tick', lambda *a, **k: (b.new_tick({'waiting': 6}), [])[1])
        patched.start()
        self.addCleanup(patched.stop)  # the real tick comes back for every test after this one
        as_runner = copy.copy(p.gh)  # the runner's own account says it, as the page reads it
        as_runner.me = 'runner-person'
        runner.loop(as_runner, cfg, p.root, once=True, out=lambda s: None, budget=b, gate=no_gate)
        said = (
            '2 agents can run at once of the 4 allowed: the computer has memory free for only 2 right now.' + NOT_MORE
        )
        body, data = page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})
        self.assertIn('**Agents:** ' + said + ' Worked out ', body)
        self.assertIn('Agents: ' + said + ' Worked out ', pagerender.render_html(data, cfg))
        with mock.patch.object(budget, 'host', lambda cfg, root: dict(BIG, memory_mb=1)):  # the writing machine is tiny
            mergejob.machine_once(p.gh, cfg, p.root, out=lambda *_: None)
        self.assertIn('**Agents:** ' + said, p.gh.issue(7)['body'])  # the machine's page says the runner's count


if __name__ == '__main__':
    unittest.main()
