"""`factory drill` takes each place from the code that writes it, and the settings that move a place: a file made by the
real writer is said to be here, a place the settings moved is looked for where they say, and a healthy project is not
told that nothing could be rebuilt."""

import copy
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from circling import drill
from codemap import store as mapstore
from reporting import haltside

from fake import CFG
from helpers import repo_with_origin
from sfk import agents, approvals, budget, leaks, records


def said(root, cfg):
    return {x.split(':', 1)[0]: x for x in drill.report(root, cfg)}


class EachRealFileIsHere(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.outside = Path(tempfile.mkdtemp())
        self.cfg = dict(copy.deepcopy(CFG), approval_store=str(self.outside / 'approvals'))

    def here(self, what):
        self.assertEqual(said(self.root, self.cfg)[what], what + ': here', what)

    def test_the_runner_id_the_slots_the_map_and_the_working_copies_by_their_own_writers(self):
        for what in ("this clone's runner id", "the runner's agent slots", 'the map of the code'):
            self.assertIn('not here', said(self.root, self.cfg)[what])
        haltside.clone_id(self.root)
        self.here("this clone's runner id")
        slot = budget.Budget(self.cfg, self.root).acquire(1, 'builder')
        self.assertIsNotNone(slot)
        self.here("the runner's agent slots")
        mapstore.folder(self.root)
        self.here('the map of the code')
        wt = agents.worktree(self.root, self.cfg, 'task/7')
        self.here("the agents' working copies")
        run = self.tmp / 'run'
        run.mkdir()
        env = agents.safety_env(self.cfg, 'builder', wt, agents.project_of(wt), run, {'paths': ['src/**']})
        Path(env['FACTORY_HALT_FILE']).write_text('halted\n')  # where the hook writes a team halt
        self.here('the team halt')

    def test_the_records_the_ledger_the_approvals_and_the_private_words_by_their_own_writers(self):
        records.Records(records.records_dir(self.cfg, self.root)).append('run', {}, run='r')
        self.here("the runner's run records")
        Path(self.root, leaks.TERMS_FILE).parent.mkdir(exist_ok=True)
        Path(self.root, leaks.TERMS_FILE).write_text('a private word\n')
        self.here("the owner's private words the scan looks for")

    def test_the_approval_store_and_the_ledger_are_found_where_the_settings_put_them(self):
        elsewhere = self.outside / 'applied'
        cfg = dict(self.cfg, approval_applied=str(elsewhere), records_dir=str(self.outside / 'recs'))
        with mock.patch.object(approvals, 'trusted', lambda root, c: c):
            store, ledger = approvals.open_store(cfg, self.root)
            self.assertIn("the owner's approval records", said(self.root, cfg))
            self.assertIn('has no copy of', said(self.root, cfg)["the owner's approval records"])
            store.dir.mkdir(parents=True)
            ledger.mark({'item': 'x/1', 'version': 'v', 'value': 'approve', 'who': 'o', 'at': '2030-01-01T00:00:00Z'})
            records.Records(records.records_dir(cfg, self.root)).append('run', {}, run='r')
            got = said(self.root, cfg)
        self.assertEqual(got["the owner's approval records"], "the owner's approval records: here")
        self.assertEqual(got["the ledger of the owner's records already acted on"].endswith(': here'), True)
        self.assertEqual(got["the runner's run records"], "the runner's run records: here")  # not told they are gone
        self.assertFalse((self.root / '.factory' / 'records').exists())  # and the default place was never made

    def test_a_healthy_project_is_not_told_the_halt_is_rebuilt_from_github(self):
        said_ = said(self.root, self.cfg)['the team halt']
        self.assertIn('nothing is halted, or it is rebuilt from a mark on the page issue on GitHub', said_)

    def test_the_command_says_it_only_lists_and_the_wipe_case_is_not_built(self):
        import factory

        out = io.StringIO()
        with redirect_stdout(out), mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            with self.assertRaises(SystemExit):
                factory.main(['--help'])
        self.assertIn('wipe case on a throwaway clone is not built', ' '.join(out.getvalue().split()))
        self.assertIn('ruled not built', (Path(drill.__file__).read_text()))
        self.assertTrue(json.dumps(drill.REBUILT_HALT))

    def test_the_page_says_the_approval_records_row_appears_only_when_main_names_a_store(self):
        page = (Path(drill.__file__).resolve().parents[2] / 'docs' / 'COMMANDS.md').read_text()
        text = ' '.join(page.split('### `drill`', 1)[1].split('###', 1)[0].split())
        self.assertIn("the row about the owner's approval records appears only when main names a store for them", text)


if __name__ == '__main__':
    unittest.main()
