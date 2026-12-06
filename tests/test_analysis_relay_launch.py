"""The analysis's model runs (the areas and `map ask`) through the runner's real RELAY launch, the one real
work uses (test_analysis_real_launch tries the plain `agents.launch`): these runs serve no card, so their log folder is
not a card's (`runs/run-…`) and their identity has no branch; the run starts, its answer comes back, and it may push,
open, review and read nothing in the repository."""

import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from analysis import model

from fake import CFG
from helpers import needs_sockets, repo_with_origin
from sfk import relay

AGENT = r"""
import json, os, subprocess, sys
client = os.environ['CLIENT']
sys.stdin.read()
seen = {}
for op in ('whoami', 'push'):
    r = subprocess.run([sys.executable, client, op], capture_output=True, text=True)
    seen[op] = (r.stdout + r.stderr).strip()
print(json.dumps(seen))
"""


class TheRealLaunch(unittest.TestCase):
    @needs_sockets
    def test_a_notes_run_starts_answers_and_acts_on_nothing_in_the_repository(self):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, True)
        script = tmp / 'agent.py'
        script.write_text(AGENT)
        cfg = copy.deepcopy(CFG)
        cfg['relay'] = True
        cfg['models']['secondary']['command'] = [sys.executable, str(script)]
        env = {'FACTORY_BUILDER_TOKEN': 'x', 'CLIENT': str(relay.CLIENT)}
        cfg['agent_env'] = list(cfg['agent_env']) + ['CLIENT']
        rl = relay.Relay(cfg, root, environ=env, remote=str(tmp / 'origin.git'))
        folder = root / '.factory' / 'state' / 'analysis' / 'runs'
        ask = model.asker(relay.launcher(cfg, root, relay=rl, cardless=True), cfg, 'spec_writer', folder)
        with mock.patch.dict(os.environ, env):
            seen = json.loads(ask('Note this unit.').strip().splitlines()[-1])
        self.assertEqual(json.loads(seen['whoami'])['identity']['agent'], 'spec_writer-nocard')
        self.assertIsNone(json.loads(seen['whoami'])['identity']['branch'])
        self.assertIn('acts on nothing in the repository', seen['push'])
        self.assertEqual(list(folder.iterdir()), [])  # a finished run's folder (it holds the project's text) is gone

    def test_the_analysis_launch_real_work_uses_is_the_cardless_one(self):
        with mock.patch.object(relay, 'launcher') as made, mock.patch('sfk.sandbox.wrapper'):
            model.launcher(dict(CFG), '/x')
        self.assertTrue(made.call_args.kwargs.get('cardless'))

    def test_without_cardless_the_same_folder_is_refused_as_before(self):
        with self.assertRaises(Exception) as got:
            relay.card_of('/x/.factory/state/analysis/runs/run-ab12/log')
        self.assertIn('cannot tell the card', str(got.exception))


class ANoCardIdentity(unittest.TestCase):
    def test_it_has_no_branch_and_every_repository_op_is_refused(self):
        ident = relay.Identity(None, 'spec_writer', 'bot-build')
        self.assertEqual((ident.branch, ident.card_branches, ident.agent), (None, (), 'spec_writer-nocard'))
        answers = lambda account, args, stdin=None: '{}'  # noqa: E731  (a GitHub that would answer anything)
        rl = relay.Relay(
            copy.deepcopy(CFG), Path(tempfile.mkdtemp()), environ={'FACTORY_BUILDER_TOKEN': 'x'}, gh_run=answers
        )
        for op in ('push', 'pr', 'review', 'api'):
            with self.assertRaisesRegex(relay.Refused, 'acts on nothing'):
                rl.handle(ident, Path('.'), {'op': op, 'path': 'repos/%s/pulls' % CFG['repo']})
        self.assertEqual(rl.handle(ident, Path('.'), {'op': 'whoami'})['identity']['card'], None)
        card = relay.Identity(4, 'spec_writer', 'bot-build')  # a card's run is as before
        self.assertEqual(card.agent, 'spec_writer-4')
        self.assertTrue(card.branch)


if __name__ == '__main__':
    unittest.main()
