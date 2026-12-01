"""The page's words about models ride the runner's own line (`Agents:`): which level each job runs at, and how many of
the levels in use the tools confirmed. With no level named the page is what it was. Through the real runner pass and
the real page, as the line about the number of agents is."""

import copy
import json
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from modelchoice import probe, words
from reporting import pagerender
from test_agents_follow_work import BIG, no_gate
from test_w13_page import waiting_card

from sfk import budget, runner


def run_pass(p, cfg):
    b = budget.Budget(cfg, p.root, dict(BIG, memory_mb=2 * 2048 + 1024))
    patched = mock.patch.object(runner, 'tick', lambda *a, **k: (b.new_tick({'waiting': 6}), [])[1])
    patched.start()
    as_runner = copy.copy(p.gh)
    as_runner.me = 'runner-person'
    try:
        runner.loop(as_runner, cfg, p.root, once=True, out=lambda s: None, budget=b, gate=no_gate)
    finally:
        patched.stop()


class ModelsOnThePage(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)

    def page(self, p, cfg):
        from sfk import page

        return page.compute(p.root, cfg, p.gh, {'failing': [], 'ok': True})

    def test_no_level_named_leaves_the_runners_sentence_alone(self):
        self.assertEqual(words.said({'jobs': {'builder': {'side': 'secondary', 'model': ''}}}, '/x', 'S'), 'S')

    def test_the_levels_in_use_and_how_many_the_tools_confirmed_are_said_first(self):
        p, _ = waiting_card({'parallel': 4})
        cfg = p.cfg()
        cfg['jobs'] = {k: dict(v) for k, v in cfg['jobs'].items()}
        cfg['jobs']['builder']['tier'] = 'standard'
        cfg['jobs']['reviewer']['tier'] = 'strongest'
        tool = Path(str(cfg['models'][cfg['jobs']['builder']['side']]['command'][0])).name
        state = Path(p.root) / probe.FILE
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(
            json.dumps(
                {
                    'tools': {
                        tool: {
                            'standard': {
                                'answer': 'works',
                                'model': 'x',
                                'day': __import__('datetime').date.today().isoformat(),
                            }
                        }
                    }
                }
            )
        )
        run_pass(p, cfg)
        body, data = self.page(p, cfg)
        line = 'builder at standard; reviewer at strongest (1 of 2 levels in use confirmed by the tools).'
        self.assertIn('**Agents:** ' + line + ' 2 agents can run at once', body)
        self.assertIn('Agents: ' + line, pagerender.render_html(data, cfg))

    def test_a_level_the_tools_did_not_confirm_is_not_counted(self):
        cfg = {'jobs': {'builder': {'side': 'secondary', 'tier': 'quick'}}, 'models': {'secondary': {'command': ['t']}}}
        self.assertIn('(0 of 1 levels in use confirmed by the tools)', words.said(cfg, '/nowhere'))


if __name__ == '__main__':
    unittest.main()
