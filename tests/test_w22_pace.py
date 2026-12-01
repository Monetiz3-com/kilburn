"""The owner's pace: the number of agents they ask for is read once a tick from their `pace` control, handed to the
budget as a fact and capped by what the computer holds. A fixed host stands for the machine (nothing here reads the real
one); the controls reader is a stand-in with the signature of the real one."""

import copy
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_budget
import test_queue
from pace import act, choice
from reporting import agentwords

from fake import CFG, FakeGitHub
from sfk import agents, approvals, budget, runner
from sfk.common import FactoryError, fmt, now

GB = 1024
HOST3 = {'memory_mb': 3 * 2048 + 1024, 'cpus': 16, 'disk_mb': 100 * GB}  # memory for exactly 3 agents


def controls(value=None, raises=False):
    """A stand-in for the controls reader (`management.controls`) with the signatures of the real one: `in_force(cfg,
    root)` is {scope: value} and `pace(held)` a whole number or None; the owner's `pace` control is `value`."""

    def in_force(cfg, root):
        if raises:
            raise FactoryError('the approval store could not be read')
        return {} if value is None else {'pace': value}

    def pace(held):
        got = str(held.get('pace', ''))
        return int(got[4:]) if got.startswith('max-') and got[4:].isdigit() and int(got[4:]) >= 1 else None

    return mock.patch.object(choice, 'controls', lambda: SimpleNamespace(in_force=in_force, pace=pace))


class TheAskIsRead(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        choice.LAST.clear()

    def asked(self, value=None, **kw):
        with controls(value, **kw):
            return choice.asked({}, self.root)

    def test_a_whole_number_of_one_or_more_is_the_ask_and_nothing_else_is(self):
        self.assertEqual(self.asked('max-5'), 5)
        self.assertEqual(self.asked('max-32'), 32)
        for nothing in (None, 'auto'):
            self.assertIsNone(self.asked(nothing))
            self.assertIsNone(choice.NOTE['ignored'])  # no ask, and nothing to say about it
        for nonsense in ('max-0', 'max--3', 'max-x', 'max-', 'banana', '3', 4, True, [4]):
            self.assertIsNone(self.asked(nonsense), nonsense)
            self.assertEqual(choice.NOTE['ignored'], nonsense)  # said, never a crash

    def test_when_the_controls_cannot_be_read_the_last_number_stands_and_that_is_said(self):
        self.assertIsNone(self.asked(raises=True))  # none was ever read: the setting stands
        self.assertTrue(choice.NOTE['kept'])
        self.assertEqual(self.asked('max-4'), 4)
        self.assertFalse(choice.NOTE['kept'])
        self.assertEqual(self.asked(raises=True), 4)
        self.assertTrue(choice.NOTE['kept'])
        self.assertIsNone(self.asked('auto'))  # a later read that works replaces it: `auto` is no ask
        self.assertIsNone(self.asked(raises=True))


class TheRealControlsAreRead(unittest.TestCase):
    """The owner's pace through the real controls module: what `press` writes is what `asked` reads, until it ends."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.cfg = dict(copy.deepcopy(CFG), approval_store=str(self.root / 'records'), owners=['olive'])
        choice.LAST.clear()

    def test_what_press_writes_asked_reads_and_a_timed_one_ends_by_itself(self):
        from management import controls

        self.assertIsNone(choice.asked(self.cfg, self.root))
        controls.press(self.cfg, self.root, 'pace', ['3'], hours=2)
        self.assertEqual(choice.asked(self.cfg, self.root), 3)
        later = fmt(now() + timedelta(hours=3))
        with mock.patch.dict('os.environ', {'FACTORY_NOW': later}):
            self.assertIsNone(choice.asked(self.cfg, self.root))  # two hours ended: the setting stands
        controls.press(self.cfg, self.root, 'pace', ['auto'])
        self.assertIsNone(choice.asked(self.cfg, self.root))


class TheBudgetKeepsTheAskUnderTheMachine(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(copy.deepcopy(CFG), parallel=2)
        self.root = Path(tempfile.mkdtemp())

    def slots(self, asked):
        b = budget.Budget(self.cfg, self.root, HOST3)
        b.new_tick({'waiting': 20, 'pace': asked})
        return b.n

    def test_a_forged_ask_of_999_starts_no_more_than_the_machine_holds(self):
        self.assertEqual(self.slots(999), 3)  # memory for 3: the ask picks the number, the machine caps it
        self.assertEqual(self.slots(5), 3)

    def test_an_ask_below_the_setting_runs_slower_and_none_leaves_the_setting(self):
        self.assertEqual(self.slots(1), 1)
        self.assertEqual(self.slots(None), 2)

    def test_a_pace_does_not_lift_a_side_held_by_a_usage_limit(self):
        b = budget.Budget(self.cfg, self.root, HOST3)
        b.new_tick({'waiting': 20, 'pace': 3, 'probing': {'claude'}})
        self.assertEqual(b.n, 3)
        self.assertIsNotNone(
            b.acquire(1, 'builder', 'claude')
        )  # the least, one at a time, for the side that hit its limit
        self.assertIsNone(b.acquire(2, 'builder', 'claude'))
        self.assertIn('usage limit', b.why(2))
        self.assertIsNotNone(b.acquire(3, 'builder', 'codex'))  # the other side runs at the pace


class ThePoolAndTheQueueFollow(unittest.TestCase):
    """The queue's room and the runner's pool read the same number as the budget, each tick, with no restart: from the
    owner's real control record in a real store."""

    setUp0, wave, run_queue, open_cards = (
        getattr(test_queue.Queue, n) for n in ('setUp', 'wave', 'run_queue', 'open_cards')
    )

    def setUp(self):
        self.setUp0()
        self.store_dir = Path(tempfile.mkdtemp())
        self.cfg.update(approval_store=str(self.store_dir), owners=['olive'])
        self.store, self.at = approvals.Store(self.store_dir), 0

    def put(self, value):
        """The owner's newest record of the `pace` control (`max-4`, `auto`)."""
        self.at += 1
        self.store.put(
            {
                'item': 'control/pace',
                'version': str(self.at),
                'value': value,
                'who': 'olive',
                'at': '2030-01-01T10:%02d:00Z' % self.at,
                'via': 'practice',
            }
        )

    def test_the_queue_opens_as_many_cards_as_the_pace_asks_not_as_the_setting_says(self):
        self.put('max-4')
        self.run_queue()
        self.assertEqual(len(self.open_cards()), 4)  # parallel is 2

    def test_a_lower_pace_stops_the_queue_opening_and_auto_gives_the_setting_back(self):
        self.put('max-1')
        self.run_queue()
        self.assertEqual(len(self.open_cards()), 1)
        self.put('auto')
        self.run_queue()
        self.assertEqual(len(self.open_cards()), 2)  # the setting again

    def test_the_budgets_slots_follow_the_pace_in_the_real_tick(self):
        gh, cfg, root = self.cards(), dict(self.cfg, parallel=2), Path(tempfile.mkdtemp())
        slots = []
        with mock.patch.object(agents, 'worktree', lambda *a: a[0]):
            for value in ('max-3', 'max-1', 'max-5'):  # the machine holds 3: the 5 asked runs 3
                self.put(value)
                b = budget.Budget(cfg, root, HOST3)
                runner.tick(gh, cfg, root, launch=lambda *a: (True, None), budget=b)
                slots.append(b.n)
        self.assertEqual(slots, [3, 1, 3])

    def cards(self):
        """A fake GitHub with five cards waiting for an agent, so the work does not hold the number down."""
        gh = FakeGitHub()
        for n in range(1, 6):
            gh.add_issue(n, test_budget.CARD)
        return gh

    def forge(self, who, value):
        """A record put into the store's folder with no check, as a hand or a program that is not the owner's would."""
        rec = {'item': 'control/pace', 'version': '9', 'value': value, 'who': who, 'at': '2031-01-01T10:00:00Z'}
        rec.update(via='practice')
        (self.store_dir / approvals.name_of(rec)).write_text(approvals.canonical(rec))

    def test_a_forged_record_asking_for_999_or_made_by_a_stranger_starts_nothing_more(self):
        gh, cfg, root = self.cards(), dict(self.cfg, parallel=2), Path(tempfile.mkdtemp())
        with self.assertRaises(FactoryError):
            self.put('max-999')  # the store refuses to write it
        self.forge('olive', 'max-999')  # and a file put there by hand is not honoured
        self.forge('mallory', 'max-3')  # nor is one of someone who is not an owner
        with mock.patch.object(agents, 'worktree', lambda *a: a[0]):
            b = budget.Budget(cfg, root, HOST3)
            runner.tick(gh, cfg, root, launch=lambda *a: (True, None), budget=b)
        self.assertEqual(b.n, 2)  # the setting stands, and the machine could have held 3

    def test_the_runners_pool_is_as_wide_as_the_pace(self):
        seen = []
        real = runner.ThreadPoolExecutor

        def spy(max_workers=None, **kw):
            seen.append(max_workers)
            return real(max_workers=max_workers, **kw)

        gh, cfg = FakeGitHub(), dict(self.cfg, parallel=2)
        root = Path(tempfile.mkdtemp())
        with (
            mock.patch.object(runner, 'ThreadPoolExecutor', spy),
            mock.patch.object(agents, 'worktree', lambda *a: a[0]),
        ):
            for value in (None, 'max-4', 'max-1', 'auto'):
                if value:
                    self.put(value)
                runner.tick(gh, cfg, root, launch=lambda *a: (True, None))
        self.assertEqual(seen, [2, 4, 1, 2])


class ThePageSaysIt(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(copy.deepcopy(CFG), parallel=2)
        choice.NOTE.update(kept=False, ignored=None)

    def said(self, **facts):
        return agentwords.sentence(self.cfg, HOST3, dict({'waiting': 0}, **facts))

    def test_the_ask_is_said_and_the_way_to_run_faster_only_while_cards_wait_for_an_agent(self):
        self.assertNotIn('You asked', self.said())
        self.assertIn('You asked for 2 at most', self.said(pace=2))
        self.assertNotIn('factory pace faster', self.said(pace=2, waiting=2))  # none waits beyond the 2 that run
        said = self.said(pace=2, waiting=5)
        self.assertIn('Cards wait for an agent: "factory pace faster" lets one more run.', said)
        said = self.said(pace=9, waiting=9)  # the machine holds 3: a faster pace would not start more
        self.assertIn('a faster pace would not start more now', said)
        self.assertNotIn('lets one more run', said)

    def test_a_pace_that_could_not_be_read_or_is_nonsense_is_said_in_words(self):
        choice.NOTE.update(kept=True)
        self.assertIn('GitHub could not be read, so the pace of the last read stands', self.said())
        choice.NOTE.update(kept=False, ignored='banana')
        self.assertIn('not a whole number of 1 or more, so the setting stands', self.said())


class TheCommand(unittest.TestCase):
    """`factory pace`: it asks for a number, never writes anything but the owner's record, and says what comes of it."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        host = {'host_memory_mb': HOST3['memory_mb'], 'host_cpus': 16, 'host_disk_mb': HOST3['disk_mb']}
        self.cfg = dict(copy.deepcopy(CFG), parallel=2, agent_budget=host)  # nothing here reads this computer
        self.config = self.root / '.factory' / 'config.json'
        self.config.parent.mkdir(parents=True)
        self.config.write_text('{"parallel": 2}\n')
        self.pressed, self.said = [], []
        choice.LAST.clear()

    def run_(self, what, held=None, gh=None, hours=8.0):
        def press(cfg, root, scope, values, who='', hours=0):
            self.pressed.append((scope, values, hours))

        reader = SimpleNamespace(
            in_force=lambda cfg, root: {} if held is None else {'pace': 'max-%d' % held},
            pace=lambda h: int(h['pace'][4:]) if h.get('pace', '').startswith('max-') else None,
            press=press,
        )
        with mock.patch.object(choice, 'controls', lambda: reader):
            return act.act(
                SimpleNamespace(words=[what], hours=hours, who=''), self.root, self.cfg, gh, self.said.append
            )

    def test_faster_adds_one_slower_takes_one_and_auto_is_the_setting_again(self):
        self.run_('faster')
        self.run_('faster', held=3)
        self.run_('slower', held=3)
        self.run_('slower', held=1)  # never below agents_least
        self.run_('auto', held=3)
        self.run_('7')
        self.assertEqual([v for _, v, _ in self.pressed], [['3'], ['4'], ['2'], ['1'], ['auto'], ['7']])
        self.assertEqual({(s, h) for s, _, h in self.pressed}, {('pace', 8.0)})

    def test_faster_says_it_adds_one_and_that_a_number_is_the_way_to_jump_and_a_number_says_neither(self):
        self.run_('faster')
        said = ' '.join(self.said)
        self.assertIn('That adds one agent', said)
        self.assertIn('"factory pace 6"', said)  # from 2 to 3 now: a number to jump to is named
        self.said.clear()
        self.run_('7')
        self.assertNotIn('adds one agent', ' '.join(self.said))

    def test_a_pace_with_no_hours_given_lasts_eight_hours_and_the_command_says_so(self):
        from commandline import parser

        a = parser.build_parser('x', '0').parse_args(['pace', '5'])
        self.assertEqual(a.hours, 8)
        self.run_('5', hours=a.hours)
        self.assertEqual({h for _, _, h in self.pressed}, {8})

    def test_a_word_that_is_no_pace_is_refused_in_words_and_nothing_is_written(self):
        for bad in ('banana', '0', '33', '-2', '2.5', ''):
            with self.assertRaises(FactoryError) as caught:
                self.run_(bad)
            self.assertIn('That is not a pace', str(caught.exception))
        self.assertEqual(self.pressed, [])

    def test_it_says_what_runs_and_why_not_more_and_the_help_only_once(self):
        self.run_('5')  # the computer holds 3
        said = ' '.join(self.said)
        self.assertIn('Pace set to 5 until', said)
        self.assertIn('3 agents can run at once of the 5 allowed: the computer has memory free for only 3', said)
        self.assertIn('Closing other programs', said)
        self.said.clear()
        self.run_('faster', held=5)
        self.assertNotIn('Closing other programs', ' '.join(self.said))  # said once

    def test_a_side_held_by_a_usage_limit_is_named_with_its_reset_and_what_would_help(self):
        until = fmt(now() + timedelta(hours=2))
        holds = {'primary': {'why': 'usage limit', 'until': until}}
        with mock.patch.object(runner, 'all_holds', lambda *a, **k: holds):
            self.run_('5', gh=FakeGitHub())
        said = ' '.join(self.said)
        self.assertIn('waits on its limit until %s' % runner.local_clock(until), said)
        self.assertIn('works again at %s' % runner.local_clock(until), said)

    def test_showing_the_pace_writes_nothing_and_no_command_touches_the_settings(self):
        before = self.config.read_bytes()
        self.run_('show', held=4)
        self.assertEqual(self.pressed, [])
        self.assertIn('You asked for 4 at most', ' '.join(self.said))
        self.run_('faster', held=4)
        self.assertEqual(self.config.read_bytes(), before)  # the setting is the project's: a pull request changes it
        self.assertEqual(
            sorted(p.name for p in (self.root / '.factory').rglob('*') if p.is_file()),
            ['config.json', 'pace-told.json'],
        )


class TheCommandIsOnTheCommandLine(unittest.TestCase):
    def test_factory_pace_reaches_the_command_with_its_words_and_hours_and_leaves_other_commands_alone(self):
        from commandline import parser
        from pace import command

        build = parser.build_parser('x', '0')
        a = build.parse_args(['pace', 'faster', '--for', '2'])
        self.assertEqual((a.cmd, a.words, a.hours), ('pace', ['faster'], 2))
        self.assertEqual(build.parse_args(['pace']).words, [])
        called = []
        with mock.patch.object(act, 'act', lambda *args: called.append(args) or 0):
            self.assertEqual(command.run(a, Path('r'), {'main': 'main'}, lambda c: c, lambda c: 'gh', None), 0)
            self.assertIsNone(command.run(build.parse_args(['resume']), Path('r'), {}, None, None, None))
        self.assertEqual(called, [(a, Path('r'), {'main': 'main'}, 'gh')])


class TheClockOfAComputerWithoutTzset(unittest.TestCase):
    def test_the_time_of_a_reset_is_still_said_where_the_computer_has_no_tzset(self):
        import time

        real = time.tzset
        del time.tzset  # as on Windows
        self.addCleanup(setattr, time, 'tzset', real)
        said = runner.local_clock(fmt(now() + timedelta(hours=2)))
        self.assertRegex(said, r'^\d\d:\d\d')


if __name__ == '__main__':
    unittest.main()
