"""W19 N3: what a card cost. The wave report shows, per card, the attempts, the review rounds, the hours, the agent
minutes and the tokens where the tool reports them, computed from the run records. The tokens are read from the model
tool's own JSON answer when the real launch runs it; the cards run through the real runner tick. Nothing here runs in
a real account."""

import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import report_wave
from test_e2e import CARD, Agents

from fake import CFG
from repo_helpers import Project, git_
from sfk import agents, mergejob, records, runner, use

WAVE = {
    'tasks': [
        {
            'id': i,
            'title': 'Export %s' % i,
            'goal': 'g',
            'acceptance': ['a'],
            'paths': ['src/'],
            'risk': [],
            'depends': [],
        }
        for i in ('a', 'b')
    ]
}


class TokensAreReadFromTheToolsAnswer(unittest.TestCase):
    def test_the_usage_a_tool_reports_is_summed_and_nothing_is_made_up(self):
        said = json.dumps({'type': 'result', 'usage': {'input_tokens': 100, 'output_tokens': 50}})
        self.assertEqual(agents.tokens_of('noise\n' + said + '\n'), 150)
        cached = {  # what Claude Code reports: most of a run's input is cache reads and writes
            'input_tokens': 6,
            'cache_creation_input_tokens': 18452,
            'cache_read_input_tokens': 241337,
            'output_tokens': 2104,
            'server_tool_use': {'web_search_requests': 0},
        }
        self.assertEqual(agents.tokens_of(json.dumps({'type': 'result', 'usage': cached})), 261899)
        for silent in ('', 'plain words', '{"type": "result"}', '{"usage": "lots"}', '[1, 2]'):
            self.assertIsNone(agents.tokens_of(silent), silent)

    def launch(self, code):
        tmp = Path(tempfile.mkdtemp())
        cfg = json.loads(json.dumps(CFG))
        cfg['models']['secondary'] = {
            'family': 'scripted',
            'runtime': 'command',
            'command': [sys.executable, '-c', code],
        }
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b'}):
            ok, log = agents.launch(cfg, 'builder', 'go', tmp, tmp / 'logs')
        self.assertTrue(ok)
        return json.loads((log.parent / 'meta.json').read_text())

    def test_the_real_launch_records_the_tokens_the_tool_reported_and_none_when_it_reported_none(self):
        said = "import json; print(json.dumps({'usage': {'input_tokens': 7, 'output_tokens': 5}}))"
        self.assertEqual(self.launch(said)['tokens'], 12)
        self.assertNotIn('tokens', self.launch("print('done')"))


class TwoCardsInTheReport(unittest.TestCase):
    def setUp(self):
        self.p = Project(rules={'risk_policy': {'none': 'reviewer'}})
        self.p.main_commit('the wave', {'docs/plan/wave-1.json': json.dumps(WAVE)})
        self.job, self.gh = self.p.gh, copy.copy(self.p.gh)
        self.gh.me = 'the-owner'
        for n, tid in ((1, 'a'), (2, 'b')):
            self.gh.add_issue(n, CARD + '\n\nWave task: wave-1/%s\n' % tid, title='Export %s' % tid)
        self.root = self.p.tmp / 'runner-computer'
        git_(self.p.tmp, 'clone', '-q', git_(self.p.root, 'remote', 'get-url', 'origin'), str(self.root))
        fake = Agents(self.job, self.p.root)

        def launch(cfg, role, text, cwd, log_dir):
            done = fake.launch(cfg, role, text, cwd, log_dir)[0]
            run_dir = agents.run_dir_for(log_dir, role)  # what the real launch leaves behind
            card = int(Path(log_dir).name)
            (run_dir / 'meta.json').write_text(json.dumps({'role': role, 'seconds': 90.0}))
            usage = {'type': 'result', 'usage': {'input_tokens': 1000, 'output_tokens': 200}}
            # the tool for card 1 reports its tokens in its answer; for card 2 it reports none
            said = json.dumps(usage) if card == 1 else 'done'
            (run_dir / 'agent.log').write_text('exit 0\n\n--- stdout\n%s\n--- stderr\n' % said)
            return done, run_dir / 'agent.log'

        self.launch = launch

    def tick(self, k=3):
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        for _ in range(k):
            with mock.patch.dict(os.environ, env):
                runner.tick(
                    self.gh,
                    dict(self.p.cfg(), approval_applied=str(self.p.tmp / 'ra')),
                    self.root,
                    launch=self.launch,
                )

    def cfg_of_the_runner(self):
        cfg = self.p.cfg()
        return dict(cfg, accounts=dict(cfg['accounts'], runner=self.gh.me))  # the account the runner's comments carry

    def report(self):
        lines = []
        cfg = self.cfg_of_the_runner()
        rec = records.Records(records.records_dir(cfg, self.root))
        report_wave.run(self.root, cfg, self.gh, 1, records=rec, out=lines.append)
        return lines

    def test_each_card_shows_its_attempts_rounds_minutes_and_tokens_or_that_none_were_reported(self):
        self.tick()
        lines = self.report()
        for card, said in ((1, '1,200 tokens'), (2, 'tokens unknown')):  # a run that reported none is unknown, not zero
            i = next(k for k, x in enumerate(lines) if '(card #%d)' % card in x)
            cost = lines[i + 1]
            self.assertRegex(cost, r'^  cost: \d+ attempts?, \d+ review rounds?, ')
            self.assertIn('%s' % said, cost)
        self.assertIn('agent minutes', lines[next(k for k, x in enumerate(lines) if '(card #1)' in x) + 1])

    def test_the_minutes_are_those_of_the_cards_own_runs_only(self):
        self.tick()
        rec = records.Records(records.records_dir(self.p.cfg(), self.root))
        cost = {
            r['card']: r['cost']
            for r in report_wave.build(self.root, self.cfg_of_the_runner(), self.gh, 1, rec)['tasks']
            if r.get('cost')
        }
        self.assertEqual(sorted(cost), [1, 2])
        for card in (1, 2):
            said = [use.LINE.match(c['body']) for c in self.gh.comments(card) if use.LINE.match(c['body'])]
            self.assertEqual(cost[card]['minutes'], round(sum(float(m.group(3)) for m in said), 1))
            self.assertEqual(cost[card]['runs'], len(said))
            self.assertGreaterEqual(cost[card]['runs'], 1)
        self.assertEqual((cost[1]['tokens'], cost[2]['tokens']), (cost[1]['runs'] * 1200, None))

    def test_a_card_with_no_use_record_on_it_shows_no_made_up_cost(self):
        lines = []
        report_wave.run(self.root, self.cfg_of_the_runner(), self.gh, 1, out=lines.append)
        self.assertFalse(any('agent minutes' in x or 'tokens' in x for x in lines))


if __name__ == '__main__':
    unittest.main()
