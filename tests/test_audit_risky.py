"""A risky task starts the risky builder's model, proved from a risky manifest on main through the
runner's tick: no risky flag is passed by hand; `agents.launch` reads the manifest from main itself."""

import copy
import subprocess
import unittest
from unittest import mock

from test_runner import CARD, World, no_gate

from fake import CFG, FakeGitHub
from repo_helpers import Project, manifest
from sfk import adapters, agents, runner


class A12RiskyManifestPicksTheRiskyBuilder(unittest.TestCase):
    def run_card(self, risk):
        p = Project({}, files={k: v for k, v in manifest('1', ['src/x.py'], 'true', risk=risk).items()})
        gh = FakeGitHub()
        cfg = copy.deepcopy(CFG)
        cfg['models']['primary']['model'] = 'planning-model'
        cfg['models']['secondary']['model'] = 'building-model'
        cfg['jobs']['builder'] = {'side': 'secondary', 'model': 'plain-builder'}
        cfg['jobs']['risky_builder'] = {'side': 'primary', 'model': 'risky-builder'}
        gh.add_issue(1, CARD, labels=('factory',))
        world = World(gh)
        chosen = []

        def stub_for_model(model):
            chosen.append(dict(model))
            return mock.Mock(
                cmd=['x'], pretool_hook=False, run=lambda *a, **k: subprocess.CompletedProcess([], 0, '', '')
            )

        def launch(cfg, role, text, cwd, log_dir):
            if role != 'builder':
                return world.launch(cfg, role, text, cwd, log_dir)
            with mock.patch.object(adapters, 'for_model', stub_for_model):
                ok, _ = agents.launch(cfg, role, text, cwd, log_dir)  # the real launch: it reads main's manifest itself
            return world.launch(cfg, role, text, cwd, log_dir) if ok else (False, None)

        with (
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(agents, 'role_env', lambda cfg, role, home: {}),  # no real sign-in in a test
            mock.patch.object(agents.sandbox, 'own_signin', lambda cfg, role, run_dir: {}),
        ):
            for _ in range(12):
                runner.tick(gh, cfg, p.root, launch=launch, gate=no_gate)
                for sp in gh.prs_for_branch('task/1.s'):
                    if sp['state'] == 'open' and 'waiting for a person to merge PR #%d' % sp['number'] in (
                        (gh.comments_[1] or [{}])[-1].get('body', '')
                    ):
                        gh.merge(sp, 'a-person')
        return chosen, world.ran

    def test_a_manifest_on_main_that_names_a_risk_starts_the_risky_builders_model(self):
        chosen, ran = self.run_card(['risk/security'])
        self.assertIn('builder', ran)
        self.assertEqual([m.get('model') for m in chosen], ['risky-builder'])

    def test_a_manifest_with_no_risk_starts_the_plain_builders_model(self):
        chosen, ran = self.run_card([])
        self.assertIn('builder', ran)
        self.assertEqual([m.get('model') for m in chosen], ['plain-builder'])


if __name__ == '__main__':
    unittest.main()
