"""0.9.2, track C, item P3a-readback as built: before the first build the builder says what it relies on and names the
places that use what the task changes; the kit checks each named place against main and the code map, shows the files
the map adds and holds the build only for a blocking assumption or for callers the code does not show."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import test_runner as tr
from readback import reading, words

from fake import CFG
from sfk import flow, runner

FILES = {'app.py': 'import lib\n\ndef run():\n    return lib.go()\n', 'lib.py': 'def go():\n    return 1\n'}
GOOD = 'ASSUMES: the file lib.py keeps go\nCALLER: app.py:4 go\nUNRELATED: docs.py it only mentions go in a comment'


def show(path):
    return FILES.get(path)


def has_name(rec, show_, sym, path=''):
    return ('found' if sym in (FILES.get(path) or '') else 'absent'), 'words'


class Said(tr.World):
    """Fake agents; the read-back role prints what the test says into a run log, as a real run's output is read."""

    def __init__(self, gh, said):
        super().__init__(gh)
        self.said = said  # a list: what each asking prints, the last one repeated
        self.logs = Path(tempfile.mkdtemp())
        self.asks, self.prompts, self.said_to = [], [], []

    def launch(self, cfg, role, text, cwd, log_dir):
        self.prompts.append(text)
        self.said_to.append((role, text))
        if role != 'readback':
            return super().launch(cfg, role, text, cwd, log_dir)
        self.ran.append(role)
        self.asks.append(text)
        out = self.said[min(len(self.said) - 1, len(self.asks) - 1)]
        folder = self.logs / ('run%d' % len(self.asks))
        folder.mkdir()
        (folder / 'log').write_text('header\n--- stdout\n%s\n--- stderr\n' % out)
        act = self.behave.get('readback')  # a run that died: it printed, and its tool reported failure
        return (act(text) if act else True), str(folder / 'log')


class ReadbackTest(unittest.TestCase):
    importers = ['app.py', 'other.py']
    ticks = tr.RunnerTest.ticks
    person_merges_specs = tr.RunnerTest.person_merges_specs

    def setUp(self):
        tr.RunnerTest.setUp(self)
        self.cfg['readback'] = 'on'
        self.gh.add_issue(1, tr.CARD)
        self.gh.land_spec(1)
        self.kind = None
        reach = lambda: {'importers': [{'path': p, 'area': 'a'} for p in self.importers]}  # noqa: E731
        for p in (
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['lib.py']}),
            mock.patch.object(runner.tasks, 'show', lambda root, ref, path: show(path)),
            mock.patch.object(runner.codemap, 'on', lambda cfg, root=None: True),
            mock.patch.object(
                runner.codemap, 'ask', lambda root, ref, name, *a: reach() if name == 'reach' else {'path': a[0]}
            ),
            mock.patch.object(reading.namelookup, 'resolve', has_name),
        ):
            p.start()
            self.addCleanup(p.stop)

    def world(self, *said):
        w = Said(self.gh, list(said))
        w.behave['builder'] = lambda text: w._push(w.n(), spec=False) and self.touch()
        return w

    def touch(self):
        self.gh.pushed[self.gh.prs[-1]['head']['sha']] = {'lib.py': 'x'}
        return True

    def facts(self):
        return flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me)

    def posted(self):
        return [c['body'] for c in self.gh.comments(1) if c['body'].startswith('Factory readback:')]


class TheReadbackRunsOnceBeforeTheBuild(ReadbackTest):
    def test_a_good_read_back_is_posted_by_the_runner_and_the_build_goes_on_with_it_in_the_prompt(self):
        w = self.world(GOOD)
        self.ticks(w, 6)
        self.assertEqual(w.ran[:2], ['readback', 'builder'])
        self.assertEqual(w.ran.count('readback'), 1)
        said = self.posted()
        self.assertEqual([x.splitlines()[0] for x in said], ['Factory readback: started', 'Factory readback: ok'])
        self.assertIn('relies on: the file lib.py keeps go', said[1])
        builder_prompt = next(t for t in w.prompts if 'Implement task' in t)
        self.assertIn('the file lib.py keeps go', builder_prompt)  # what it said it relies on reaches the build

    def test_the_files_the_map_adds_are_shown_and_hold_nothing(self):
        w = self.world(GOOD)
        self.ticks(w, 6)
        ok = [x for x in self.posted() if x.startswith('Factory readback: ok')][0]
        self.assertIn('other.py', ok)  # the map says it imports the task's files and the read-back did not name it
        self.assertNotIn('app.py,', ok)  # app.py was named as a caller
        self.assertEqual(w.ran.count('builder'), 1)  # and the build was not held for it

    def test_copying_the_task_back_proves_nothing_and_the_map_lists_every_importer_it_left_out(self):
        w = self.world('ASSUMES: Goal: do the work\nASSUMES: paths lib.py')
        self.ticks(w, 6)
        ok = [x for x in self.posted() if x.startswith('Factory readback: ok')][0]
        for p in self.importers:
            self.assertIn(p, ok)  # no caller was named, so the map's list is all unnamed

    def test_a_map_that_does_not_know_the_paths_says_nothing_and_passes(self):
        self.importers = []
        w = self.world('ASSUMES: nothing else')
        self.ticks(w, 6)
        self.assertEqual(w.ran[:2], ['readback', 'builder'])
        self.assertNotIn('also import', ' '.join(self.posted()))

    def test_the_reviewers_are_shown_it_too(self):
        w = self.world(GOOD)
        self.ticks(w, 10)
        self.assertTrue(any('the file lib.py keeps go' in t for r, t in w.said_to if r == 'build_checker'))


class WhatHoldsTheBuild(ReadbackTest):
    def test_a_blocking_assumption_is_the_cards_own_question_and_the_builder_waits_for_the_owner(self):
        w = self.world('ASSUMES: BLOCKING: which of the two exports is meant')
        self.ticks(w, 6)
        self.assertEqual(w.ran, ['readback'])  # the builder did not run
        self.assertIn('which of the two exports is meant', self.facts()['asked'])
        self.assertEqual(flow.decide(self.facts(), self.cfg)['stage'], 'human')

    def test_an_invented_caller_is_asked_again_with_the_failing_lines_and_then_the_owner_decides(self):
        w = self.world('CALLER: nowhere.py:3 go', 'CALLER: app.py:99 go')
        self.ticks(w, 8)
        self.assertEqual(w.ran.count('readback'), 2)
        self.assertIn('nowhere.py:3 go', w.asks[1])  # the second asking names what the first got wrong
        self.assertEqual(w.ran.count('builder'), 0)
        self.assertEqual(self.facts()['state'].get('parked_why'), 'readback')
        self.assertEqual(flow.allowed_choices(self.facts()['state']), ['drop', 'accept'])
        runner.release(self.gh, self.cfg, 1, choice='accept', manifest=runner.manifest_reader(None, None))
        self.ticks(w, 6)
        self.assertEqual(w.ran.count('builder'), 1)  # accepted: the build goes on
        self.assertEqual(w.ran.count('readback'), 2)  # and nothing is asked a third time

    def test_the_second_asking_passing_lets_the_build_go_on_without_the_owner(self):
        w = self.world('CALLER: nowhere.py:3 go', GOOD)
        self.ticks(w, 8)
        self.assertEqual(w.ran[:3], ['readback', 'readback', 'builder'])

    def test_a_run_that_died_is_one_asking_and_never_more_than_two_hold_the_build(self):
        w = self.world('ASSUMES: BLOCKING: a question the dead run printed before it died')
        w.behave['readback'] = lambda text: False
        self.ticks(w, 12)
        self.assertEqual(w.ran.count('readback'), 2)  # two askings, never more: the bound is on the record
        self.assertEqual(w.ran.count('builder'), 1)  # nothing was looked at, so nothing is refused
        self.assertEqual(self.facts()['asked'], '')  # what a run that died printed is not read

    def test_a_normal_build_with_the_read_back_on_goes_through_to_done_and_merged(self):
        w = self.world(GOOD)
        self.ticks(w, 8)
        self.assertEqual(w.ran[:3], ['readback', 'builder', 'build_checker'])
        self.assertIn('waiting for a person to merge', self.gh.comments_[1][-1]['body'])
        self.gh.merge(self.gh.prs[-1], 'a-person')
        self.ticks(w, 2)
        self.assertEqual(self.gh.stage(1), ['stage/done'])
        self.assertEqual(w.ran.count('readback'), 1)  # asked once for the whole card
        self.assertEqual(w.ran.count('builder'), 1)


class EachInventedCallerOnItsOwn(unittest.TestCase):
    def bad(self, said):
        found = reading.read(said)
        return reading.invented(found['callers'], found['odd'], show, lambda p: {})

    def test_a_file_that_is_not_on_main(self):
        self.assertEqual(self.bad('CALLER: ghost.py:1 go')[0][1], 'the file is not on main')

    def test_a_line_past_the_end_of_the_file(self):
        self.assertEqual(self.bad('CALLER: app.py:50 go')[0][1], 'the line is past the end of the file')

    def test_a_file_that_does_not_hold_the_name(self):
        with mock.patch.object(reading.namelookup, 'resolve', has_name):
            self.assertEqual(self.bad('CALLER: app.py:2 missing_name')[0][1], 'the file does not hold that name')

    def test_a_line_that_is_not_file_line_name(self):
        self.assertEqual(self.bad('CALLER: somewhere in app')[0][1], 'it is not written as file:line name')

    def test_a_real_caller_is_not_called_invented(self):
        with mock.patch.object(reading.namelookup, 'resolve', has_name):
            self.assertEqual(self.bad('CALLER: app.py:4 go'), [])

    def test_a_file_that_could_not_be_read_is_not_called_invented(self):
        with mock.patch.object(reading.namelookup, 'resolve', lambda *a: ('unread', 'words')):
            self.assertEqual(self.bad('CALLER: app.py:4 go'), [])


class WhoSaidIt(unittest.TestCase):
    def comments(self, *rows):
        return [{'user': {'login': who}, 'body': body} for who, body in rows]

    def test_only_the_runners_own_lines_count_and_the_builders_account_never_writes_its_own_pass(self):
        cs = self.comments(('bot-build', 'Factory readback: ok'), ('runner-person', 'Factory readback: started'))
        self.assertEqual(words.state(cs, 'runner-person'), {'started': 1, 'result': ''})
        self.assertEqual(words.for_prompt(cs, 'runner-person'), '')

    def test_one_account_in_two_roles_is_told_apart_by_the_ledger_lines_it_wrote(self):
        cs = self.comments(
            ('one', 'Factory readback: started'),
            ('one', 'Factory readback: redo\n- not found: x'),
            ('one', 'Factory readback: started'),
            ('one', 'Factory readback: ok\n- relies on: y'),
        )
        self.assertEqual(words.state(cs, 'one'), {'started': 2, 'result': 'ok'})
        self.assertIn('relies on: y', words.for_prompt(cs, 'one'))


class TheOwnersWords(unittest.TestCase):
    STATE = {'parked_why': 'readback'}

    def test_the_park_offers_accept_and_drop_in_its_own_words(self):
        from management import choicewords, pagewords

        self.assertEqual(flow.allowed_choices(self.STATE), ['drop', 'accept'])
        self.assertIn('read-back', pagewords.choice_word('accept', self.STATE))
        text = choicewords.choices_text(1, dict(self.STATE, parked='build', parked_from='build'), CFG, 0)
        self.assertIn('read-back', text)
        self.assertIn('Accept it as it stands', text)


class WhenItIsNotAsked(ReadbackTest):
    def test_the_owners_off_skips_it(self):
        self.cfg['readback'] = 'off'
        w = self.world(GOOD)
        self.ticks(w, 6)
        self.assertNotIn('readback', w.ran)
        self.assertEqual(w.ran.count('builder'), 1)

    def test_a_task_that_says_off_in_its_manifest_is_not_believed(self):
        with mock.patch.object(
            runner, 'manifest_reader', lambda root, cfg: lambda tid, br: {'paths': ['lib.py'], 'readback': 'off'}
        ):
            w = self.world(GOOD)
            self.ticks(w, 6)
        self.assertEqual(w.ran[0], 'readback')

    def test_a_small_and_an_urgent_card_and_a_re_cut_are_not_asked(self):
        base = dict(self.facts(), manifest_paths=['lib.py'])
        self.assertTrue(flow.wants_readback(dict(base, kind='defect'), self.cfg))
        for kind in ('small', 'urgent'):
            self.assertFalse(flow.wants_readback(dict(base, kind=kind), self.cfg), kind)
        self.assertFalse(flow.wants_readback(dict(base, state={'recut_landed': True}), self.cfg))
        self.assertFalse(flow.wants_readback(dict(base, manifest_paths=[]), self.cfg))


if __name__ == '__main__':
    unittest.main()
