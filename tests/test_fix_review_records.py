"""Run records and what the core takes from packages, after the last review: a head one entry behind is repaired, the
words of `records verify`, withheld rows, a verified export, a run that ends whatever GitHub does, the two guards that
had no test, an unreadable cut-over record read as under way, and the box's rule that has no sentence."""

import copy
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_cutover
from adoption import cutover
from management import boxrecord, export, runs
from reporting import report_wave
from test_hook import Ctx, edit

from fake import CFG, FakeGitHub
from sfk import agents, hook, records, runner, use
from sfk.common import FactoryError

TOKEN = 'ghp_' + 'a1B2c3D4e5' * 4


class Stop(BaseException):
    """What a kill is to the runner: nothing after the point runs."""


def chain(n=3, key=''):
    rec = records.Records(Path(tempfile.mkdtemp()) / 'records', key=key)
    for i in range(n):
        rec.append('tool_call', {'i': i}, run='r1', agent='builder#1')
    return rec


def killed_before_the_head(rec):
    """One more entry whose line reached the file and whose head did not."""
    with mock.patch.object(records.os, 'replace', side_effect=Stop()):
        with unittest.TestCase().assertRaises(Stop):
            rec.append('tool_call', {'i': 'last'}, run='r1', agent='builder#1')


def quiet(fn, *a):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = fn(*a)
    return code, out.getvalue(), err.getvalue()


class AHeadOneEntryBehind(unittest.TestCase):
    def test_a_kill_between_the_line_and_the_head_is_repaired_by_the_next_append_and_verify_stays_clean(self):
        rec = chain()
        killed_before_the_head(rec)
        self.assertEqual(json.loads(rec.head.read_text())['seq'], 3)  # the head is one behind
        _, _, err = quiet(rec.append, 'tool_call', {'i': 'next'}, 'r1', 'builder#1')
        self.assertIn('one entry behind', err)  # said once
        self.assertEqual(rec.verify(), [])
        self.assertEqual([e['seq'] for e in rec.entries()], [1, 2, 3, 4, 5])  # no number is used twice

    def test_verify_repairs_the_same_head_and_says_so(self):
        rec = chain()
        killed_before_the_head(rec)
        _, _, err = quiet(rec.verify)
        self.assertIn('one entry behind', err)
        self.assertEqual(rec.verify(), [])
        self.assertEqual(json.loads(rec.head.read_text())['seq'], 4)

    def test_a_real_fork_is_still_refused_and_still_fails_verify(self):
        rec = chain()
        killed_before_the_head(rec)
        rows = rec.file.read_text().splitlines()
        e = json.loads(rows[-1])
        e['prev'] = '1' * 64  # the last line does not follow the head
        e['hash'] = rec.digest(e)
        rows[-1] = json.dumps(e, sort_keys=True)
        rec.file.write_text('\n'.join(rows) + '\n')
        with self.assertRaises(FactoryError) as why:
            rec.append('tool_call', {}, 'r1', 'b')
        self.assertIn('not the recorded head', str(why.exception))
        self.assertTrue(rec.verify())

    def test_a_head_that_is_ahead_of_the_file_is_refused_in_words(self):
        rec = chain()
        rows = rec.file.read_text().splitlines()
        rec.file.write_text('\n'.join(rows[:-1]) + '\n')  # the tail was cut, the head stayed
        with self.assertRaises(FactoryError):
            rec.append('tool_call', {}, 'r1', 'b')
        self.assertEqual(len(rec.file.read_text().splitlines()), 2)  # nothing was written on top


class TheWordsOfVerify(unittest.TestCase):
    def verify(self, rec, key=''):
        root = rec.dir.parent.parent
        env = {'FACTORY_ROOT': str(root), 'FACTORY_RECORDS_KEY': key}
        import factory

        with mock.patch.dict(os.environ, env):
            return quiet(factory.main, ['records', 'verify'])

    def project(self, key=''):
        root = Path(tempfile.mkdtemp())
        rec = records.Records(root / '.factory' / 'records', key=key)
        for i in range(3):
            rec.append('tool_call', {'i': i}, run='r1', agent='b')
        return rec

    def test_with_no_key_it_says_it_finds_damage_not_a_rewrite_and_how_many_entries(self):
        code, out, _ = self.verify(self.project())
        self.assertEqual(code, 0)
        self.assertIn('records: 3 entries, chain intact', out)
        self.assertIn('(no key is set: this finds damage, not a rewrite)', out)

    def test_with_a_key_it_does_not_say_that_and_still_says_what_it_does_not_see(self):
        rec = self.project(key='k')
        code, out, _ = self.verify(rec, key='k')
        self.assertEqual(code, 0)
        self.assertNotIn('no key is set', out)
        self.assertIn('cut back together with its head.json', out)
        self.assertIn('nothing else in the kit keeps the count', out)

    def test_a_repaired_head_is_said_on_standard_output_too(self):
        rec = self.project()
        killed_before_the_head(rec)
        code, out, err = self.verify(rec)
        self.assertEqual(code, 0)
        self.assertIn('head.json was one entry behind the file', out)
        self.assertIn('4 entries, chain intact', out)

    def test_a_chain_cut_back_together_with_its_head_verifies_clean_and_the_words_say_it_would(self):
        rec = self.project(key='k')
        rows = rec.file.read_text().splitlines()
        rec.file.write_text(rows[0] + '\n')
        rec.head.write_text(json.dumps({'seq': 1, 'hash': json.loads(rows[0])['hash']}))
        code, out, _ = self.verify(rec, key='k')
        self.assertEqual((code, 'records: 1 entries, chain intact' in out), (0, True))
        self.assertIn('is not seen by this check', out)


class WhatAgentsRanIsWithheld(unittest.TestCase):
    def test_a_secret_in_a_row_is_withheld_before_the_hash_and_the_chain_verifies(self):
        rec = chain(0)
        rec.append('tool_call', {'command': 'curl -H "Authorization: Bearer %s" x' % TOKEN}, run='r', agent='b')
        self.assertNotIn(TOKEN, rec.file.read_text())
        self.assertIn('withheld', rec.file.read_text())
        self.assertEqual(rec.verify(), [])

    def test_a_transcript_with_a_secret_in_it_is_withheld_too(self):
        run_dir = Path(tempfile.mkdtemp())
        (run_dir / 'agent.log').write_text('prompt\n--- stdout\nthe key is %s\n' % TOKEN)
        rec = chain(0)
        records.ingest_run(rec, 'r', 'b', run_dir)
        self.assertNotIn(TOKEN, rec.file.read_text())


class AnExportOfADamagedChain(unittest.TestCase):
    def export(self, rec):
        root = rec.dir.parent.parent
        a = mock.Mock(action='export', redacted=True)
        return quiet(export.run, a, root, {})

    def project(self):
        root = Path(tempfile.mkdtemp())
        rec = records.Records(root / '.factory' / 'records')
        for i in range(3):
            rec.append('tool_call', {'i': i}, run='r1', agent='b')
        return rec

    def test_an_intact_chain_says_intact_in_each_line(self):
        _, out, err = self.export(self.project())
        self.assertEqual({json.loads(x)['meta']['chain'] for x in out.splitlines()}, {'intact'})
        self.assertNotIn('chain: broken', err)

    def test_a_damaged_chain_says_broken_in_each_line_and_on_stderr(self):
        rec = self.project()
        rec.file.write_text(rec.file.read_text().replace('"i": 1', '"i": 9').replace('"i":1', '"i":9'))
        _, out, err = self.export(rec)
        metas = [json.loads(x)['meta'] for x in out.splitlines()]
        self.assertTrue(metas and all(m['chain'] == 'broken' for m in metas))
        self.assertIn('chain: broken', err)

    def test_the_wave_report_does_not_count_the_runs_of_a_damaged_chain(self):
        rec = self.project()
        self.assertEqual(report_wave.cost(rec), 'not measured: no run minutes were recorded')
        rec.file.write_text(rec.file.read_text().replace('"i": 1', '"i": 9'))
        self.assertIn('chain: broken', report_wave.cost(rec))


class ARunThatEndedIsRecordedWhateverGitHubDoes(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.gh.add_issue(1, '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n')

    def launch(self, *a):
        log = Path(tempfile.mkdtemp()) / 'out.json'
        log.write_text(json.dumps({'usage': {'input_tokens': 5, 'output_tokens': 7}}))
        return True, str(log)

    def tick(self):
        runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=lambda *a: False)

    def finished(self):
        (rec,) = runs.read(self.root, 1)
        return rec['finished'], rec['result']

    def fails(self, patch):
        with patch:
            self.tick()
        finished, result = self.finished()
        self.assertTrue(finished)  # the record ended, so its leftover mark is gone and the next try is numbered anew
        self.assertEqual(result, 'ok')

    def test_the_comment_that_says_the_run_ended_failing_still_ends_the_record(self):
        real = self.gh.comment

        def comment(n, body):
            if 'ended' in body:
                raise FactoryError('GitHub said no')
            return real(n, body)

        self.fails(mock.patch.object(self.gh, 'comment', comment))

    def test_the_question_failing_still_ends_the_record(self):
        self.fails(mock.patch.object(runner.notes, 'file_question', side_effect=FactoryError('GitHub said no')))

    def test_the_use_line_failing_still_ends_the_record(self):
        self.fails(mock.patch.object(use, 'record', side_effect=FactoryError('GitHub said no')))


class TwoGuardsThatHadNoTest(unittest.TestCase):
    def test_a_run_that_ended_is_not_ended_twice(self):
        run = runs.start(Path(tempfile.mkdtemp()), copy.deepcopy(CFG), 1, 'builder', 'primary', 'gpt', 1)
        self.assertTrue(runs.finish(run, 'ok', 3, 0.5))
        self.assertEqual(runs.finish(run, 'failed', 9, 9.0), '')
        self.assertEqual(json.loads(Path(run['path']).read_text())['result'], 'ok')  # the first end stands

    def test_an_agents_write_into_the_records_folder_is_refused_when_that_folder_is_in_a_temp_folder(self):
        folder = Path('/tmp') / ('records-guard-%d' % os.getpid()) / 'records'
        c = Ctx(FACTORY_RECORDS_DIR=str(folder))
        got = hook.check(edit(str(folder / 'records.jsonl'), 'Write'), c.ctx)
        self.assertEqual((got or {}).get('rule'), 'records')


class TheBoxsRulesAndTheHooksOwn(unittest.TestCase):
    def test_the_two_lists_of_refused_file_changes_are_the_same(self):
        self.assertEqual(sorted(hook.FILE_REFUSALS), sorted(boxrecord.WORDS))

    def test_a_rule_the_hook_refuses_files_for_that_the_box_has_no_sentence_for_is_the_fixed_sentence_not_a_crash(self):
        run_dir = Path(tempfile.mkdtemp())
        row = {'decision': {'decision': 'block', 'class': 'security', 'rule': 'kit', 'reason': 'x'}}
        (run_dir / 'hookrec').mkdir()
        (run_dir / 'hookrec' / 'events.jsonl').write_text(json.dumps(row) + '\n')
        with mock.patch.dict(boxrecord.WORDS):
            boxrecord.WORDS.pop('kit')  # a rule added to the hook's list and not to the box's
            self.assertEqual(hook.refusals(run_dir), ['A refusal the box reported.'])


class TheDrillIsTheOwners(unittest.TestCase):
    def test_it_is_refused_inside_an_agents_run_by_the_guard_and_by_the_command_line(self):
        import factory

        self.assertTrue(hook.owner_only('drill'))
        out = io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': 'builder'}), redirect_stdout(out), redirect_stderr(out):
            code = factory.main(['drill'])
        self.assertNotEqual(code, 0)
        self.assertIn("owner's command", out.getvalue())
        self.assertNotIn('run records', out.getvalue())  # the report itself was not printed


class AnUnreadableCutOverRecordIsUnderWay(test_cutover.Cutover):
    def test_it_reads_as_under_way_and_the_queue_opens_nothing_and_says_why(self):
        from sfk import queue

        self.gh.comment(7, cutover.MARK + 'not json at all -->')
        self.assertTrue(cutover.under_way(self.gh, self.cfg, self.root))
        said = []
        queue._run(self.root, self.cfg, self.gh, said.append)
        self.assertEqual(len(said), 1)
        self.assertIn('cut-over record on the page issue cannot be read', said[0])
        self.assertEqual(cutover.regressions(self.gh, self.cfg, self.root), [])  # no step is judged lapsed

    def test_no_record_at_all_is_not_under_way(self):
        self.assertEqual(cutover.under_way(self.gh, self.cfg, self.root), 0)
        self.assertEqual(cutover.in_progress(self.gh, self.cfg, self.root), '')


if __name__ == '__main__':
    unittest.main()
