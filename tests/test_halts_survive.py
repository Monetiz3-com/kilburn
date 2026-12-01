"""A halt is on GitHub: wiping the machine's local state, or starting on a fresh clone, never lifts it; and one runner
holds a project at a time. Each case goes through the runner's tick or the machine's pass, the way the loops run."""

import json
import os
import shutil
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import set_id

import test_attacks_owner
import test_unplanned
from reporting import heartbeat
from test_mergejob import FEATURE, Project

from sfk import common, halts, mergejob, runner
from sfk.common import FactoryError

SERVER_NOW = '2026-11-22T00:06:00Z'  # the in-memory GitHub's clock runs in minutes from 00:00


class Survive(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.cfg = self.p.cfg()
        self.root = self.p.root
        halts.BEATEN.clear()  # what this process remembers of itself is part of the case
        self.addCleanup(halts.BEATEN.clear)

    def halt_team(self):
        f = common.halt_file(self.root)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({'reason': 'push-ref: a push to main', 'role': 'builder'}))  # as the hook writes it

    def wipe(self):
        shutil.rmtree(self.root / '.factory')  # everything local; what main holds stays
        halts.BEATEN.clear()  # and the process that knew it was running is gone with it

    def tick(self):
        return runner.tick(self.p.gh, self.cfg, self.root)

    def marks(self, prefix):
        return [c for c in self.p.gh.comments(7) if c['body'].startswith(prefix)]

    def test_a_team_halt_survives_the_wipe_of_the_machine(self):
        self.halt_team()
        self.assertIn('halted (push-ref', self.tick()[0])
        self.assertEqual(len(self.marks('<!-- factory-halt ')), 1)  # GitHub knows now
        self.wipe()
        self.assertIn('halted (push-ref', self.tick()[0])  # still in force, with the file put back
        self.assertTrue(common.halt_file(self.root).exists())
        self.assertEqual(len(self.marks('<!-- factory-halt ')), 1)  # and nothing was said twice

    def test_a_halt_mark_under_a_hundred_and_fifty_later_comments_is_still_seen(self):
        self.halt_team()
        self.tick()
        for i in range(150):
            self.p.gh.say(7, self.cfg['accounts']['builder'], 'a later comment %d' % i)
        self.wipe()
        self.assertIn('halted', self.tick()[0])

    def test_the_owners_lift_stays_lifted_after_a_wipe(self):
        self.halt_team()
        self.tick()
        runner.resume(self.root, gh=self.p.gh, cfg=self.cfg, out=lambda *_: None)
        self.wipe()
        self.assertNotIn('halted', ' '.join(self.tick()))  # the lifted halt is not found again
        self.assertEqual(len(self.marks('<!-- factory-halt ')), 1)

    def test_the_pages_press_lifts_a_halt_for_good_even_after_a_wipe(self):
        h = test_attacks_owner.Halts('test_a_halted_team_is_a_page_item_with_a_choice_in_plain_words')
        h.setUp()
        run = lambda: mergejob.machine_once(h.gh, h.p.cfg(), h.p.root, out=lambda *_: None)  # noqa: E731
        h.halt_team()
        run()  # the machine tells GitHub about the halt
        h.press('team', h.item('team')[0]['version'])
        run()  # the press lifts it: the file and the mark
        shutil.rmtree(h.p.root / '.factory')
        run()
        self.assertFalse(common.halt_file(h.p.root).exists())  # the lifted halt is not found again
        self.assertEqual(len([c for c in h.gh.comments(90) if c['body'].startswith('<!-- factory-halt-lifted ')]), 1)

    def test_a_lift_that_cannot_reach_github_says_so_and_the_halt_comes_back(self):
        self.halt_team()
        self.tick()
        with mock.patch.object(self.p.gh, 'comments', side_effect=FactoryError('no answer')):
            self.assertFalse(halts.lift(self.p.gh, self.cfg, self.root, 'team'))  # the file goes, the mark stands
        self.assertFalse(common.halt_file(self.root).exists())
        self.assertIn('halted', self.tick()[0])  # the next tick puts the halt back from the mark

    def test_no_halt_anywhere_is_no_halt(self):
        self.assertNotIn('halted', ' '.join(self.tick()))
        self.assertEqual(self.marks('<!-- factory-halt '), [])

    def test_a_landing_halt_survives_the_wipe_too(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        common.merge_halt_file(self.root).parent.mkdir(parents=True, exist_ok=True)
        common.merge_halt_file(self.root).write_text('main was not what had been checked\n')
        for _ in range(2):
            lines = mergejob.machine_once(self.p.gh, self.cfg, self.root, out=lambda *_: None)
            self.assertIn('not run: the merge job is halted', lines[0])
            self.wipe()
        self.assertEqual(len(self.marks('<!-- factory-halt ')), 1)

    def test_a_page_issue_that_cannot_be_read_starts_nothing_and_says_why(self):
        started = []
        with mock.patch.object(self.p.gh, 'comments', side_effect=FactoryError('GitHub did not answer')):
            lines = runner.tick(self.p.gh, self.cfg, self.root, launch=lambda *a: started.append(a))
        self.assertEqual(started, [])
        self.assertIn('cannot read its halts', lines[0])
        self.assertIn('GitHub did not answer', lines[0])

    def test_a_second_runner_is_refused_while_the_first_is_fresh_and_a_takeover_frees_it(self):
        mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}).start()  # a minute after the mark, by GitHub's clock
        halts.BEATEN.discard(str(self.root))
        self.assertTrue(heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner'))  # the first runner's mark
        first = (self.root / '.factory' / 'runner-id').read_text()
        set_id(self.root, 'second-clone')  # another clone: another id
        halts.BEATEN.discard(str(self.root))
        lines = self.tick()
        self.assertIn('holds this project', lines[0])
        self.assertIn('factory takeover', lines[0])
        halts.take_over(self.p.gh, self.cfg, self.root)  # the owner, from their own terminal
        self.assertNotIn('Another runner', ' '.join(self.tick()))  # the second may start now
        self.assertTrue(heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner'))  # and holds it
        (self.root / '.factory' / 'runner-id').write_text(first)  # the first, still running, looks again
        halts.BEATEN.add(str(self.root))
        self.assertIn('holds this project', self.tick()[0])  # taken over: it starts nothing

    def test_a_pass_that_returns_leaves_no_claim_and_a_crash_leaves_one_that_names_the_lost_state(self):
        self.as_clone('clone-a')
        self.assertNotIn('holds this project', ' '.join(self.tick()))  # a pass that ends frees what it claimed
        set_id(self.root, 'after-a-wipe')  # local state lost between two clean passes
        self.assertNotIn('holds this project', ' '.join(self.tick()))  # changes nothing
        halts.hold(self.p.gh, self.cfg, self.root)  # a runner that was running and died: no clean end
        set_id(self.root, 'lost-again')
        with mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}):
            said = self.tick()[0]
            self.assertIn('or this one before its local state was lost, holds this project', said)
            self.assertIn('factory takeover', said)
            halts.take_over(self.p.gh, self.cfg, self.root)
            self.assertNotIn('holds this project', ' '.join(self.tick()))  # after takeover it goes on

    def test_settings_on_main_that_cannot_be_read_start_nothing_and_do_not_drop_the_halt(self):
        self.halt_team()
        self.tick()  # the halt is a mark on the page issue now
        self.assertEqual(len(self.marks('<!-- factory-halt ')), 1)
        self.p.main_commit('a broken settings change lands', {'.factory/config.json': '{not json'})
        self.wipe()  # a fresh clone, whose files say nothing
        lines = self.tick()
        self.assertIn('cannot read its halts', lines[0])  # not "no page issue": nothing starts, and it says why
        self.assertIn('not valid JSON', lines[0])
        self.assertIn('Undo the settings change', lines[0])  # and says the cause's own step, not the token's
        self.assertNotIn('Check the token', lines[0])

    def test_a_pass_inside_the_loops_hold_keeps_the_claim_so_a_second_runner_is_refused_while_it_sleeps(self):
        self.as_clone('clone-a')
        with mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}):
            with halts.holding(self.p.gh, self.cfg, self.root):  # the loop's hold
                self.assertNotIn('holds this project', ' '.join(self.tick()))  # a pass returns; the loop sleeps
                self.assertEqual(halts.runner_mark(self.p.gh, self.cfg, self.root)[1]['id'], 'clone-a')
                self.as_clone('clone-b')  # a second runner starts during the sleep
                self.assertIn('holds this project', halts.hold(self.p.gh, self.cfg, self.root))
                self.assertEqual(halts.runner_mark(self.p.gh, self.cfg, self.root)[1]['id'], 'clone-a')

    def other_clone_mark(self, claimed_at):
        """The first runner's mark, as its computer wrote it with `claimed_at` for its clock; this clone is another."""
        heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner')
        halts.BEATEN.clear()
        set_id(self.root, 'another-clone')
        (mark,) = [c for c in self.p.gh.comments_[7] if c['body'].startswith('<!-- factory-heartbeat-runner ')]
        mark['body'] = mark['body'].replace(mark['body'].split('"at": "')[1][:20], claimed_at)

    def test_a_mark_that_claims_to_be_fresh_but_is_old_by_githubs_time_holds_nothing(self):
        self.other_clone_mark('2099-01-01T00:00:00Z')  # its computer's clock runs far ahead
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T05:00:00Z'}):  # GitHub says hours old
            self.assertNotIn('Another runner', ' '.join(self.tick()))

    def test_a_mark_that_claims_to_be_old_but_is_fresh_by_githubs_time_holds_the_project(self):
        self.other_clone_mark('2000-01-01T00:00:00Z')  # its computer's clock runs far behind
        with mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}):  # GitHub says a minute old
            lines = self.tick()
        self.assertIn('Another runner', lines[0])
        self.assertRegex(lines[0], r'starts by itself from \d\d:\d\d on \d\d \w{3} on')  # when it frees itself
        self.assertIn('`factory takeover`', lines[0])  # and what frees it at once

    def as_clone(self, name):
        """The next call is made by another clone (another folder's runner id, and not the process that was running)."""
        (self.root / '.factory').mkdir(exist_ok=True)
        set_id(self.root, name)
        halts.BEATEN.clear()

    def test_a_first_tick_already_holds_the_project_before_any_pass_ends(self):
        self.as_clone('clone-a')
        self.assertEqual(halts.hold(self.p.gh, self.cfg, self.root), '')  # the first runner's first tick has begun
        self.as_clone('clone-b')
        with mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}):
            self.assertIn('holds this project', self.tick()[0])

    def test_a_tick_that_runs_for_an_agents_whole_time_limit_still_holds_the_project(self):
        self.as_clone('clone-a')
        halts.hold(
            self.p.gh, self.cfg, self.root
        )  # claimed at 00:0x by GitHub's clock; agents then run up to 30 minutes
        self.as_clone('clone-b')
        for later in ('2026-11-22T00:20:00Z', '2026-11-22T00:31:00Z', '2026-11-22T01:00:00Z'):
            with mock.patch.dict(os.environ, {'FACTORY_NOW': later}):
                self.assertIn('Another runner', self.tick()[0], later)
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-22T02:00:00Z'}):  # past the longest a tick runs
            self.assertNotIn('Another runner', ' '.join(self.tick()))

    def test_of_two_runners_starting_together_only_the_last_to_write_holds_the_project(self):
        self.as_clone('clone-a')
        mock.patch.dict(os.environ, {'FACTORY_NOW': SERVER_NOW}).start()  # GitHub's clock, a minute after the marks
        real, seen = halts.kept.write, []

        def other_writes_between(gh, cfg, root, marker, state, note, readers):
            real(gh, cfg, root, marker, state, note, readers)  # clone-a's claim
            if not seen:  # clone-b looked before clone-a wrote, so its claim comes right after
                seen.append(1)
                real(gh, cfg, root, marker, dict(state, id='clone-b'), note, readers)
                self.as_clone('clone-b')
                seen.append(halts.other_runner(gh, cfg, root))
                self.as_clone('clone-a')

        with mock.patch.object(halts.kept, 'write', other_writes_between):
            first = halts.hold(self.p.gh, self.cfg, self.root)
        self.assertIn('Another runner', first)  # clone-a read back clone-b's mark: it starts nothing
        self.assertEqual(seen[1], '')  # clone-b read back its own: it holds the project

    def test_a_runner_that_stopped_cleanly_does_not_block_the_next_start(self):
        halts.BEATEN.discard(str(self.root))
        with halts.holding(self.p.gh, self.cfg, self.root):
            heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner')
        set_id(self.root, 'after-a-wipe')
        self.assertNotIn('Another runner', ' '.join(self.tick()))

    def test_a_dead_runner_blocks_only_for_two_intervals(self):
        halts.BEATEN.discard(str(self.root))
        heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner')
        halts.BEATEN.clear()  # that was another process, now dead
        set_id(self.root, 'after-a-wipe')
        later = '2099-01-01T00:00:00Z'  # long after the dead runner's last mark
        with mock.patch.dict(os.environ, {'FACTORY_NOW': later}):
            self.assertNotIn('Another runner', ' '.join(self.tick()))


if __name__ == '__main__':
    unittest.main()


class BeforeTheLastStart(unittest.TestCase):
    """A halt GitHub learns of after a tick began, and before an agent starts, still stops that start."""

    setUp, tick, world, person_merges_specs = (
        getattr(test_unplanned.Unplanned, n) for n in ('setUp', 'tick', 'world', 'person_merges_specs')
    )
    TOKENS = {'FACTORY_%s_TOKEN' % r: 'x' for r in ('BUILDER', 'REVIEWER', 'REVIEWER2', 'MERGE')}

    def run(self, result=None):
        with mock.patch.dict(os.environ, self.TOKENS):
            return super().run(result)

    def test_a_mark_only_halt_raised_between_the_ticks_look_and_the_start_stops_the_start(self):
        from sfk import agents, page

        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')
        self.gh.add_issue(1, test_unplanned.CARD, labels=('factory', 'kind/maintenance'))
        self.manifests['1'] = {'id': '1', 'kind': 'behaviour', 'paths': ['src/export.py'], 'accept': 'true', 'risk': []}
        patch = mock.patch.object(page, 'page_issue', lambda root, cfg: 7)
        patch.start()
        self.addCleanup(patch.stop)
        real = agents.map_section

        def another_clone_halts(*a, **k):  # after the tick's own look, before the agent starts
            body = '<!-- factory-halt %s -->' % json.dumps({'name': 'team', 'id': 'x1', 'why': 'raised elsewhere'})
            self.gh.say(7, self.cfg['accounts']['runner'], body)
            return real(*a, **k)

        w = self.world()
        with mock.patch.object(agents, 'map_section', another_clone_halts):
            lines = self.tick(w)
        self.assertEqual(w.ran, [])  # nothing started
        self.assertTrue(any('halted' in x for x in lines), lines)

    def test_the_same_card_starts_when_nothing_is_halted(self):
        from sfk import page

        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')
        self.gh.add_issue(1, test_unplanned.CARD, labels=('factory', 'kind/maintenance'))
        self.manifests['1'] = {'id': '1', 'kind': 'behaviour', 'paths': ['src/export.py'], 'accept': 'true', 'risk': []}
        patch = mock.patch.object(page, 'page_issue', lambda root, cfg: 7)
        patch.start()
        self.addCleanup(patch.stop)
        w = self.world()
        self.tick(w, 2)
        self.assertTrue(w.ran)
