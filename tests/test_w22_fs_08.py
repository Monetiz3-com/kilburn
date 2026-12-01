"""A model tool with no wired pre-tool hook is not started on a project that can reach a cloud: the runner's tick with
the real launch and a stand-in tool starts nothing and says why; in a container, with a hooked tool, or with the
answer `no`, it starts."""

import copy
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401
from _paths import real_owner_checks

from freshstart import hookless

from fake import CFG, FakeGitHub
from sfk import agents, answers, approvals, common, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'
STAND_IN = 'import sys; open(sys.argv[1], "w").write("started")'


def no_gate(gh, cfg, root, f):
    return None


class Hookless(unittest.TestCase):
    def setUp(self):
        self.real = real_owner_checks()
        self.real.__enter__()
        self.addCleanup(self.real.__exit__, None, None, None)
        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
            mock.patch.object(common, 'owner_asks', lambda what, name: None),
            mock.patch('shutil.which', lambda t: self.tools.get(t)),  # which cloud tools are on the path
            mock.patch.object(hookless, 'TOOLS', ['kubectl']),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.tools = {}

    def tick(self, runtime, signs=False, mark=False, **settings):
        tmp = Path(tempfile.mkdtemp())
        self.marker = tmp / 'started'
        cfg = copy.deepcopy(CFG)
        for side in ('primary', 'secondary'):
            cfg['models'][side] = {
                'family': runtime,
                'runtime': runtime,
                'command': [sys.executable, '-c', STAND_IN, str(self.marker)],
                'prompt': 'stdin',
            }
        cfg.update(settings, approval_store=str(tmp / 'records'), owners=['olive'])
        if signs:
            (tmp / '.github' / 'workflows').mkdir(parents=True)
            (tmp / '.github' / 'workflows' / 'deploy.yml').write_text(
                'jobs:\n  go:\n    steps:\n      - run: ./deploy.sh\n'
            )
        if mark:
            approvals.make_key(tmp / 'records')
            answers.record_reach_no(cfg, tmp)
        gh = FakeGitHub()
        gh.add_issue(1, CARD, labels=('factory',))
        with (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
            mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'b', 'FACTORY_REVIEWER_TOKEN': 'r'}),
        ):
            lines = runner.tick(gh, cfg, tmp, launch=agents.launch, gate=no_gate)
        return ' '.join(c.get('body', '') for c in gh.comments_[1]) + ' '.join(map(str, lines))

    def test_a_tool_with_no_hook_is_not_started_when_the_project_may_reach_a_cloud(self):
        for settings in (
            {'destructive_reach': 'yes'},
            {'destructive_reach': 'unsure'},
            {'destructive_reach': 'no'},  # a `no` in a settings or answers file is read as not sure
            {'destructive_reach': '', 'signs': True},  # never asked, and the deploy scan finds a sign
        ):
            said = self.tick('codex', **settings)
            self.assertFalse(self.marker.exists(), settings)
            self.assertIn('does not run here', said)
            self.assertIn('answer no', said)

    def test_it_starts_with_a_hooked_tool_with_no_answer_and_no_sign_or_on_the_owners_typed_no(self):
        self.tick('claude-code', destructive_reach='yes')
        self.assertTrue(self.marker.exists())
        self.tick('codex')  # never asked, nothing found
        self.assertTrue(self.marker.exists())
        self.tools = {'kubectl': '/usr/bin/kubectl'}  # never asked, and a cloud tool is installed
        self.assertIn('does not run here', self.tick('codex'))
        self.tools = {}
        self.tick('codex', destructive_reach='no', signs=True, mark=True)
        self.assertTrue(self.marker.exists())

    def test_a_changed_workflow_voids_the_owners_no(self):
        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        flow = root / '.github' / 'workflows' / 'deploy.yml'
        flow.write_text('run: ./deploy.sh\n')
        cfg = dict(CFG, approval_store=str(root / 'records'), owners=['olive'], destructive_reach='no')
        approvals.make_key(root / 'records')
        answers.record_reach_no(cfg, root)
        self.assertFalse(agents.reaches(cfg, root))
        flow.write_text('run: ./deploy.sh --prod\n')
        self.assertTrue(agents.reaches(cfg, root))

    def test_a_container_keeps_the_start_allowed(self):
        rt = agents.adapters.for_model({'runtime': 'codex', 'command': ['codex']})
        cfg = dict(CFG, destructive_reach='yes')
        self.assertIn('does not run here', agents.hookless_start(cfg, rt, '.'))
        self.assertEqual(agents.hookless_start(dict(cfg, sandbox={'runtime': 'docker', 'image': 'x'}), rt, '.'), '')


if __name__ == '__main__':
    unittest.main()
