"""controls in plain words, each an owner's record, read by the runner's tick (against the in-memory GitHub).

A control only adds a hold, an order or a side to what the tick already does. It cannot start a run the tick would not
start, it ends with `resume`, a record by a stranger counts for nothing, and with every record gone the tick does what
it would have done if none had ever been made."""

import copy
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import set_id

from management import controls

from fake import CFG, FakeGitHub
from sfk import agents, approvals, controlled, runner
from sfk.common import FactoryError, side_of

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class Controls(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.cfg.update(approval_store=str(self.root / 'records'), owners=['olive'])
        self.store = approvals.Store(self.root / 'records')
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.started = []
        self.sides = []

    def launch(self, cfg, role, text, cwd, log_dir, task=None):
        self.started.append((int(Path(log_dir).name), role))
        self.sides.append(cfg['models'][side_of(cfg, role)]['family'])
        return False, None

    def tick(self):
        return runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate)

    def press(self, scope, value, at='2030-01-01T10:00:00Z', who='olive'):
        rec = {'item': 'control/' + scope, 'version': '1', 'value': value, 'who': who, 'at': at, 'via': 'practice'}
        return self.store.put(rec)

    def cards(self, n=2):
        for i in range(1, n + 1):
            self.gh.add_issue(i, CARD)

    def test_a_paused_card_is_the_only_card_that_does_not_start(self):
        self.cards()
        self.press('card:1', 'pause')
        lines = self.tick()
        self.assertEqual({c for c, _ in self.started}, {2})
        self.assertTrue(any('#1' in x and 'Paused: no agent starts on this card.' in x for x in lines), lines)

    def test_resume_ends_the_hold_and_the_newest_record_of_a_scope_is_the_one_in_force(self):
        self.cards(1)
        self.press('card:1', 'pause', '2030-01-01T10:00:00Z')
        self.press('card:1', 'resume', '2030-01-01T11:00:00Z')
        self.tick()
        self.assertEqual({c for c, _ in self.started}, {1})
        self.assertEqual(controls.in_force(self.cfg, self.root), {})

    def test_a_role_a_side_and_the_whole_team_each_hold_exactly_what_they_name(self):
        self.cards(1)
        self.press('role:builder', 'pause')
        self.tick()
        self.assertEqual(len(self.started), 1)  # another role: not held
        self.started.clear()
        self.press('role:spec_writer', 'pause', '2030-01-02T10:00:00Z')
        lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(any('Paused: no agent starts on the spec_writer role.' in x for x in lines), lines)
        self.press('role:spec_writer', 'resume', '2030-01-03T10:00:00Z')
        self.press('team', 'pause', '2030-01-04T10:00:00Z')
        lines = self.tick()
        self.assertEqual(self.started, [])
        self.assertTrue(any('Paused: no agent starts anywhere.' in x for x in lines), lines)

    def test_the_words_of_a_pause_and_of_first_are_held_and_promise_no_more(self):
        self.assertEqual(
            controls.said('card:3'),
            'Paused: no agent starts on this card. Work you already approved can still land. '
            'To stop everything, halt: `factory halt`.',
        )
        self.assertEqual(
            controls.said('team'),
            'Paused: no agent starts anywhere. Work you already approved can still land. '
            'To stop landings too, halt: `factory halt`.',
        )
        self.assertEqual(controls.confirmed('first:3', 'first'), 'Card 3 takes the next free place.' + controls.STAYS)
        for what in ('starts now', 'runs first'):  # the words never say more than the order of submission gives
            self.assertNotIn(what, controls.confirmed('first:3', 'first'))

    def test_with_more_workers_first_is_only_the_order_of_submission(self):
        from sfk import controlled

        issues = [{'number': 1}, {'number': 2}, {'number': 3}]
        self.assertEqual([i['number'] for i in controlled.order({'first:3': 'first'}, issues)], [3, 1, 2])
        self.assertEqual([i['number'] for i in controlled.order({}, issues)], [1, 2, 3])

    def test_the_cards_the_owner_put_first_start_first(self):
        self.cards(3)
        self.cfg['parallel'] = 1  # one agent at a time: the card that is first takes the free place
        self.press('first:3', 'first')
        self.tick()
        self.assertEqual([c for c, _ in self.started][0], 3)

    def test_a_record_by_someone_who_is_not_an_owner_holds_nothing(self):
        self.cards(1)
        self.press('card:1', 'pause', who='mallory')
        self.assertEqual(controls.in_force(self.cfg, self.root), {})
        self.tick()
        self.assertEqual({c for c, _ in self.started}, {1})

    def test_a_control_never_starts_what_the_tick_would_not_start(self):
        self.gh.add_issue(1, CARD, labels=('stage/done',))
        self.press('first:1', 'first')
        self.press('other:1', 'other')
        self.tick()
        self.assertEqual(self.started, [])  # a card that is done is not run because the owner put it first

    def test_a_card_handed_to_the_other_family_is_run_by_it_unless_two_families_are_required(self):
        self.cards(1)
        base = copy.deepcopy(self.cfg)
        self.tick()
        own = self.sides[-1]
        self.press('other:1', 'other')
        self.tick()
        self.assertNotEqual(self.sides[-1], own)  # the other family ran it
        self.cfg = dict(base, require_two_families=True)
        words = controlled.refused(self.cfg, True, 'other')
        self.sides.clear()
        lines = self.tick()
        self.assertEqual(self.sides, [])  # refused: the settings need two families, so no run starts on one
        self.assertIn('the other family cannot take this card', words)
        said = ' '.join(lines + [c['body'] for c in self.gh.comments(1)])
        self.assertIn('the other family cannot take this card', said)  # and the owner is told, in words

    def test_a_card_handed_to_a_side_whose_tool_is_not_signed_in_waits_and_starts_nothing(self):
        self.cards(1)
        self.press('other:1', 'other')
        own = side_of(self.cfg, 'spec_writer')
        other = self.cfg['other_family'][own]
        out = {other: {'why': 'not signed in', 'until': '2099-01-01T00:00:00Z'}}
        lines = runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate, side_holds=out)
        self.assertEqual(self.started, [])
        self.assertTrue(any('not signed in on the %s side' % other in x for x in lines), lines)
        lines = runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=no_gate, side_holds={})
        self.assertEqual(len(self.started), 1)  # signed in again: it goes

    def test_no_control_starts_what_a_halt_or_a_gate_or_an_approval_holds(self):
        from sfk.common import halt_file

        self.cards(1)
        for scope, value in (('first:1', 'first'), ('other:1', 'other')):
            self.press(scope, value)
        halt_file(self.root).parent.mkdir(parents=True, exist_ok=True)
        halt_file(self.root).write_text('{"reason": "a security block", "role": "builder"}')
        lines = self.tick()
        self.assertEqual(self.started, [])  # the halt holds, whatever the owner put first
        self.assertTrue(any('halted' in x for x in lines), lines)

    def test_a_pace_ends_by_itself_and_only_a_whole_number_or_auto_is_asked(self):
        self.assertEqual(controls.pace({'pace': 'max-4'}), 4)
        self.assertIsNone(controls.pace({'pace': 'auto'}))
        self.assertIsNone(controls.pace({}))
        self.assertEqual(controls.press(self.cfg, self.root, 'pace', ['3'], hours=2), 'The team runs at most 3 agents.')
        self.assertEqual(controls.pace(controls.in_force(self.cfg, self.root)), 3)
        with self.assertRaises(controls.FactoryError):
            controls.press(self.cfg, self.root, 'pace', ['0'])
        with self.assertRaises(controls.FactoryError):
            controls.press(self.cfg, self.root, 'pace', ['faster'])
        real_now = controls.now
        with mock.patch('management.controls.now', lambda: real_now() + __import__('datetime').timedelta(hours=3)):
            self.assertEqual(controls.in_force(self.cfg, self.root), {})  # two hours on: it has ended

    def test_a_record_that_is_not_honoured_is_said_with_its_reason(self):
        self.press('card:1', 'pause', who='mallory')
        (one,) = controls.refused(self.cfg, self.root)
        self.assertIn('mallory', one[1])
        self.assertEqual(controls.details(self.cfg, self.root), [])
        self.press('card:2', 'pause')
        (row,) = controls.details(self.cfg, self.root)
        self.assertEqual((row['scope'], row['value'], row['who']), ('card:2', 'pause', 'olive'))

    def test_with_every_record_deleted_the_next_tick_is_the_tick_of_a_project_that_never_had_one(self):
        self.cards(2)
        self.press('team', 'pause')
        self.press('first:2', 'first')
        self.tick()
        self.assertEqual(self.started, [])
        for p in self.store.files():
            p.unlink()
        self.tick()
        after = list(self.started)
        fresh = Controls('test_a_paused_card_is_the_only_card_that_does_not_start')
        fresh.setUp()
        fresh.cards(2)
        fresh.tick()
        self.assertEqual(sorted(after), sorted(fresh.started))
        fresh.doCleanups()

    def test_without_the_hold_a_paused_card_starts(self):
        case = Controls('test_a_paused_card_is_the_only_card_that_does_not_start')
        suite = unittest.TestSuite([case])
        with mock.patch.object(controlled, 'holds', lambda *a: ''):
            result = unittest.TextTestRunner(stream=__import__('io').StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())


class TheCommandLine(unittest.TestCase):
    """The owner's words at a terminal write the same records the tick reads."""

    def setUp(self):
        from repo_helpers import Project

        self.p = Project({'approval_store': 'records', 'owners': ['olive'], 'require_two_families': False})
        self.cfg = self.p.cfg()

    def say(self, *words, env=None):
        import contextlib
        import io
        import os

        import factory

        out = io.StringIO()
        with mock.patch.dict(os.environ, dict({'FACTORY_ROOT': str(self.p.root)}, **(env or {}))):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = factory.main(list(words))
        return code, out.getvalue()

    def test_pause_and_resume_in_words_are_the_records_the_tick_reads(self):
        self.p.gh.add_issue(3, '## Goal\nx\n', labels=(self.cfg['label'],))  # an order names a card that is there
        code, said = self.say('pause', 'card', '3')
        self.assertEqual(code, 0, said)
        self.assertIn('Paused: no agent starts on this card. Work you already approved can still land.', said)
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {'card:3': 'pause'})
        self.assertEqual(self.say('pause')[0], 0)  # nothing named: everything
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {'card:3': 'pause', 'team': 'pause'})
        self.assertEqual(self.say('resume', 'card', '3')[0], 0)
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {'team': 'pause'})

    def test_an_order_about_one_card_says_it_outlives_the_card_closing(self):
        self.assertTrue(controls.confirmed('card:3', 'pause').endswith(controls.STAYS))
        self.assertTrue(controls.confirmed('other:3', 'other').endswith(controls.STAYS))
        self.assertNotIn(controls.STAYS, controls.confirmed('team', 'pause'))
        self.assertNotIn(controls.STAYS, controls.confirmed('card:3', 'resume'))

    def test_a_project_that_signs_its_records_is_told_the_truth_about_what_the_page_can_do(self):
        from repo_helpers import write

        write(self.p.root, {'.factory/config.json': dict(self.p.rules, approval_public_key='key.pem')})
        code, said = self.say('pause')
        self.assertNotEqual(code, 0)
        self.assertIn('signs the owner', said)
        self.assertIn('cannot start one yet', said)  # the page ends an order; it has no button to start one
        self.assertNotIn('Press the button', said)

    def test_resume_in_a_folder_with_no_settings_refuses_as_every_other_command_does(self):
        from sfk.common import config_path

        config_path(self.p.root).unlink()
        code, said = self.say('resume')
        self.assertNotEqual(code, 0)
        self.assertIn('There are no settings in this folder yet', said)
        self.assertNotIn('not halted', said)

    def test_what_cannot_be_read_is_refused_in_words_and_writes_nothing(self):
        for words in (('pause', 'card', 'banana'), ('pause', 'planet', 'mars'), ('first',), ('other', 'x')):
            code, said = self.say(*words)
            self.assertNotEqual(code, 0, words)
            self.assertIn('Say', said)
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {})

    def test_the_other_family_is_refused_in_words_where_two_families_are_required(self):
        self.p.rules['require_two_families'] = True
        from repo_helpers import write

        write(self.p.root, {'.factory/config.json': dict(self.p.rules, require_two_families=True)})
        code, said = self.say('other', '3')
        self.assertNotEqual(code, 0)
        self.assertIn('the other family cannot take this card', said)
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {})

    def test_an_agent_cannot_press_it(self):
        code, said = self.say('pause', env={'FACTORY_AGENT_RUN': '1'})
        self.assertNotEqual(code, 0)
        self.assertIn("This is the owner's command", said)
        self.assertEqual(controls.in_force(self.cfg, self.p.root), {})


if __name__ == '__main__':
    unittest.main()


class ApprovedWorkStillLands(unittest.TestCase):
    """A pause holds agent runs only: work the owner already approved lands while the pause stands, and the words of a
    pause say so (a test holds both, so nobody later makes a pause stop a landing without saying it)."""

    def test_a_card_that_is_paused_and_approved_still_lands_through_the_merge_job(self):
        import os

        from test_mergejob import FEATURE

        from repo_helpers import Project, git_
        from sfk import mergejob

        outside = Path(tempfile.mkdtemp())  # the owner's records are not in the project's own files
        self.addCleanup(shutil.rmtree, outside, True)
        rules = {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(outside / 'records'), 'owners': ['olive']}
        with mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ):
            p = Project(rules, files=FEATURE)
            p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
            store = approvals.Store(outside / 'records')
            for scope in ('team', 'card:1', 'role:builder'):
                store.put(
                    {
                        'item': 'control/' + scope,
                        'version': '1',
                        'value': 'pause',
                        'who': 'olive',
                        'at': '2030-01-01T08:00:00Z',
                        'via': 'practice',
                    }
                )
            self.assertEqual(set(controls.in_force(p.cfg(), p.root)), {'team', 'card:1', 'role:builder'})  # all stand
            p.pr('T1', {'src/feature.txt': 'done\n'})
            for pr in p.gh.open_prs():
                for ctx in ('factory/scan', 'factory/test'):
                    p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
            self.assertIn('T1', p.landed())  # the pauses held no landing
            self.assertIn('Work you already approved can still land.', controls.said('team'))
            del git_


class TheTakeoverPress(unittest.TestCase):
    """The owner's press to take the project from a runner (a record, read by the tick), applied once."""

    SERVER_NOW = '2026-11-22T00:06:00Z'  # the in-memory GitHub's clock runs in minutes from 00:00

    def setUp(self):
        import os

        from test_mergejob import FEATURE

        from repo_helpers import Project

        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': self.SERVER_NOW},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project(
            {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.outside / 'records'), 'owners': ['olive']},
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.cfg, self.root = self.p.cfg(), self.p.root
        self.store = approvals.Store(self.outside / 'records')
        from sfk import halts

        self.halts = halts
        halts.BEATEN.clear()
        self.addCleanup(halts.BEATEN.clear)

    def tick(self):
        return runner.tick(self.p.gh, self.cfg, self.root)

    def as_clone(self, name):
        (self.root / '.factory').mkdir(exist_ok=True)
        set_id(self.root, name)

    def first_runner_holds(self):
        from reporting import heartbeat

        self.as_clone('first')
        self.halts.BEATEN.discard(str(self.root))
        self.assertTrue(heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner'))
        self.as_clone('second')  # this computer is another clone now
        self.assertIn('holds this project', self.tick()[0])

    def press(self, who='olive'):
        self.store.put(
            {
                'item': 'control/takeover',
                'version': '1',
                'value': 'takeover',
                'who': who,
                'at': '2026-11-22T00:05:00Z',
                'via': 'practice',
            }
        )

    def test_the_press_frees_the_project_once_and_the_runner_it_was_taken_from_stops(self):
        from reporting import heartbeat

        self.first_runner_holds()
        self.press()
        self.assertNotIn('holds this project', ' '.join(self.tick()))  # the press frees it, the second may start
        self.assertTrue(heartbeat.beat(self.p.gh, self.cfg, self.root, 'runner'))  # and it holds the project
        self.as_clone('first')  # the first runner, still running, reads the same record at its next tick
        self.halts.BEATEN.add(str(self.root))
        self.assertIn('holds this project', self.tick()[0])  # it stops: the press is not applied a second time
        self.as_clone('second')
        self.assertEqual(self.halts.runner_mark(self.p.gh, self.cfg, self.root)[1].get('id'), 'second')
        marks = [c for c in self.p.gh.comments(7) if c['body'].startswith(self.halts.TAKEN)]
        self.assertEqual(len(marks), 1)

    def test_a_press_by_someone_who_is_not_an_owner_frees_nothing(self):
        self.first_runner_holds()
        self.press(who='mallory')
        self.assertIn('holds this project', self.tick()[0])

    def test_without_the_press_being_read_the_runner_goes_on_holding(self):
        case = TheTakeoverPress('test_the_press_frees_the_project_once_and_the_runner_it_was_taken_from_stops')
        suite = unittest.TestSuite([case])
        with mock.patch.object(controls, 'takeover_at', lambda cfg, root: ''):
            result = unittest.TextTestRunner(stream=__import__('io').StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())


class TheOwnersHalt(unittest.TestCase):
    """The owner's own halt: nothing starts and nothing lands, until the owner resumes; a lift is not undone by the
    same press. Raised through the same marks `halts.sync` reads for the security halts."""

    def setUp(self):
        import os

        from test_mergejob import FEATURE

        from repo_helpers import Project

        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project(
            {'test_cmd': 'true', 'page_issue': 7, 'approval_store': str(self.outside / 'records'), 'owners': ['olive']},
            files=FEATURE,
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.cfg, self.root = self.p.cfg(), self.p.root
        self.store = approvals.Store(self.outside / 'records')

    def halt(self, who='olive', at='2030-01-01T08:00:00Z'):
        self.store.put(
            {'item': 'control/halt', 'version': '1', 'value': 'halt', 'who': who, 'at': at, 'via': 'practice'}
        )

    def machine(self):
        from sfk import mergejob

        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.cfg, self.root, out=lambda *_: None)

    def test_under_the_owners_halt_nothing_starts_and_nothing_lands_and_nothing_is_released(self):
        self.halt()
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.add_issue(1, CARD)
        started = []
        lines = runner.tick(self.p.gh, self.cfg, self.root, launch=lambda *a: started.append(a) or (False, None))
        self.assertEqual(started, [])
        self.assertIn('halted', lines[0])
        self.p.run()
        self.assertNotIn('T1', self.p.landed())  # and the merge job landed nothing
        marks = [c for c in self.p.gh.comments(7) if c['body'].startswith('<!-- factory-halt ')]
        self.assertEqual(len(marks), 2)  # the team's halt and the landing halt, both raised on GitHub

    def test_resume_and_the_merge_job_clear_lift_it_and_the_same_press_is_not_applied_again(self):
        from sfk import common

        self.halt()
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        runner.tick(self.p.gh, self.cfg, self.root)  # the press is applied: both halts stand
        self.assertTrue(common.halt_file(self.root).exists())
        runner.resume(self.root, gh=self.p.gh, cfg=self.cfg)
        from sfk import halts

        halts.lift(self.p.gh, self.cfg, self.root, 'lander')
        lines = runner.tick(self.p.gh, self.cfg, self.root)
        self.assertFalse(any('halted' in x for x in lines), lines)  # lifted, and not raised again by the same press
        lines, out = self.p.run()
        self.assertIn('T1', self.p.landed(), (lines, out))

    def test_a_halt_pressed_by_someone_who_is_not_an_owner_halts_nothing(self):
        self.halt(who='mallory')
        lines = runner.tick(self.p.gh, self.cfg, self.root, launch=lambda *a: (False, None))
        self.assertFalse(any('halted' in x for x in lines), lines)

    def test_the_command_says_what_it_did_and_what_lifts_it(self):
        said = controls.press(self.cfg, self.root, 'halt', [])
        self.assertEqual(
            said,
            'Halted: nothing starts and nothing lands. `factory resume` lets the team start again, and '
            '`factory merge-job --clear` lets landings go on.',
        )
        self.assertEqual(controls.in_force(self.cfg, self.root), {'halt': 'halt'})

    def test_without_the_halt_being_read_the_team_starts(self):
        case = TheOwnersHalt('test_under_the_owners_halt_nothing_starts_and_nothing_lands_and_nothing_is_released')
        suite = unittest.TestSuite([case])
        with mock.patch.object(controls, 'halt_at', lambda cfg, root: ''):
            result = unittest.TextTestRunner(stream=__import__('io').StringIO()).run(suite)
        self.assertFalse(result.wasSuccessful())


class NoModelRunStartsUnderAPauseOrAHalt(unittest.TestCase):
    """The words say "no agent starts": the analysis refresh at the end of a runner's pass is a model run too."""

    def setUp(self):
        from repo_helpers import Project

        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.p = Project({'approval_store': str(self.outside / 'records'), 'owners': ['olive']})
        self.cfg = dict(self.p.cfg(), analysis='on')
        self.store = approvals.Store(self.outside / 'records')

    def passes(self):
        from analysis import tick

        with (
            mock.patch.object(tick, 'maybe') as m,
            mock.patch('sfk.mergejob.rules_config', lambda *a, **k: self.cfg),
        ):
            try:
                runner.after_pass(mock.Mock(), self.cfg, self.p.root, out=lambda *a: None)
            except Exception:  # noqa: BLE001  the rest of the pass is not what is tested here
                pass
        return m.call_count

    def press(self, scope, value, at):
        self.store.put(
            {
                'item': 'control/' + scope,
                'version': '1',
                'value': value,
                'who': 'olive',
                'at': at,
                'via': 'practice',
            }
        )

    def test_the_refresh_runs_unless_the_team_is_paused_or_a_halt_stands(self):
        self.assertEqual(self.passes(), 1)
        self.press('team', 'pause', '2026-01-01T08:00:00Z')
        self.assertEqual(self.passes(), 0)  # paused: no agent starts anywhere
        self.press('team', 'resume', '2026-01-02T08:00:00Z')
        self.assertEqual(self.passes(), 1)
        halt = self.p.root / '.factory' / 'halt'
        halt.parent.mkdir(exist_ok=True)
        halt.write_text('{"reason": "a block"}')
        self.assertEqual(self.passes(), 0)  # halted
        halt.unlink()
        self.assertEqual(self.passes(), 1)


class TheOrdersStandAtTheTopOfThePage(unittest.TestCase):
    """An order about a card outlives the card closing: when the card is opened again the page says so, in words, with
    the words that end it."""

    def setUp(self):
        import json
        import os
        import subprocess

        from test_page import PAGE, Page

        self.json, self.PAGE = json, PAGE
        Page.setUp(self)
        self.outside = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.outside, True)
        self.cfg.update({'approval_store': str(self.outside / 'records'), 'owners': ['olive']})
        self.store = approvals.Store(self.outside / 'records')
        self.os, self.subprocess = os, subprocess
        self.root = self.root
        self.post = lambda: Page.post(self)

    def press(self, scope, value, at):
        self.store.put(
            {'item': 'control/' + scope, 'version': '1', 'value': value, 'who': 'olive', 'at': at, 'via': 'practice'}
        )

    def top(self):
        self.post()
        return self.gh.issues_[self.PAGE]['body']

    def test_a_card_that_is_paused_is_said_with_the_way_to_end_it_and_not_after_it_is_ended(self):
        self.assertNotIn('by your order', self.top())
        self.press('card:3', 'pause', '2026-11-20T08:00:00Z')
        self.assertIn('Card #3 is paused by your order of 20 November: \\`factory resume card 3\\`', self.top())
        self.assertNotIn('was not used', self.top())  # an order is not an unused press
        self.press('card:3', 'resume', '2026-11-21T08:00:00Z')
        self.assertNotIn('by your order', self.top())

    def test_the_team_a_card_put_first_and_a_card_handed_over_are_said_the_same_way(self):
        self.press('team', 'pause', '2026-11-20T08:00:00Z')
        self.press('first:4', 'first', '2026-11-20T08:00:00Z')
        self.press('other:5', 'other', '2026-11-20T08:00:00Z')
        body = self.top()
        self.assertIn('The whole team is paused by your order of 20 November: \\`factory resume everything\\`', body)
        self.assertIn('Card #4 goes first by your order of 20 November: \\`factory resume first 4\\`', body)
        self.assertIn(
            'Card #5 goes to the other family by your order of 20 November: \\`factory resume other 5\\`', body
        )
        self.press('first:4', 'resume', '2026-11-21T08:00:00Z')  # \\`factory resume first 4\\` ends it
        self.assertNotIn('Card #4 goes first', self.top())

    def test_resume_with_first_or_other_and_a_card_names_that_order(self):
        self.assertEqual(controls.scope_of('resume', ['first', '4']), 'first:4')
        self.assertEqual(controls.scope_of('resume', ['other', '5']), 'other:5')
        with self.assertRaises(FactoryError):
            controls.scope_of('pause', ['first', '4'])

    def test_an_order_that_stands_offers_one_press_to_end_it_and_the_reader_accepts_that_exact_press(self):
        from sfk import decisions

        self.press('card:3', 'pause', '2026-11-20T08:00:00Z')
        items, _ = decisions.offered(self.gh, self.cfg, self.root)
        offer = items['control/card:3']
        self.assertEqual(offer['values'], ['resume'])
        self.assertEqual(offer['version'], '2')  # one more than the records the store holds for it
        body = self.top()
        self.assertIn('An order of yours stands', body)
        self.assertIn('Card #3 is paused by your order of 20 November', body)

    def test_nothing_is_offered_where_no_order_stands(self):
        from sfk import decisions

        items, _ = decisions.offered(self.gh, self.cfg, self.root)
        self.assertEqual([k for k in items if k.startswith('control/')], [])

    def test_a_project_that_keeps_another_runner_offers_one_press_to_take_it_over(self):
        from sfk import decisions, halts

        words = 'Another runner holds this project: it ran 3 minutes ago.'
        with mock.patch.object(halts, 'other_runner', lambda *a: words):
            items, _ = decisions.offered(self.gh, self.cfg, self.root)
        self.assertEqual(items['control/takeover']['values'], ['takeover'])
