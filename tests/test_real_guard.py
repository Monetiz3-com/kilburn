"""Real work starts an agent only inside the sandbox, whichever entry starts it. The one guard is
`sandbox.require`, called where a process of a model tool is born (`adapters.Adapter.start`, `relay.launcher`)."""

import ast
import copy
import io
import os
import subprocess
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
import test_records
import test_sandbox
import test_unplanned
from monitoring import monitor, review

from fake import CFG
from helpers import needs_sockets, repo_with_origin
from sfk import adapters, agents, records, relay, runner
from sfk.common import FactoryError

SFK = Path(__file__).resolve().parent.parent / 'scripts' / 'sfk'


def no_process():
    """Any start of a model tool's process fails the test; the patched Popen is the one place a process is born."""
    boom = mock.Mock(side_effect=AssertionError('an agent process started'))
    return mock.patch.object(adapters, 'subprocess', types.SimpleNamespace(**dict(vars(subprocess), Popen=boom)))


class EveryEntry(unittest.TestCase):
    setUp, tick, person_merges_specs = (
        getattr(test_unplanned.Unplanned, n) for n in ('setUp', 'tick', 'person_merges_specs')
    )
    world = test_unplanned.Unplanned.world
    TOKENS = {'FACTORY_%s_TOKEN' % r: 'x' for r in ('BUILDER', 'REVIEWER', 'REVIEWER2', 'MERGE')}

    def run(self, result=None):
        with mock.patch.dict(os.environ, self.TOKENS):  # the agent's setup reads its token before the process starts
            return super().run(result)

    def card(self, **cfg):
        self.cfg.update(cfg)
        self.gh.add_issue(1, test_unplanned.CARD, labels=('factory', 'kind/maintenance'))
        self.manifests['1'] = {'id': '1', 'kind': 'behaviour', 'paths': ['src/export.py'], 'accept': 'true', 'risk': []}

    def test_the_runner_tick_starts_no_agent_in_real_work_without_the_sandbox(self):
        self.card(mode='real')
        with no_process():
            lines = runner.tick(self.gh, self.cfg, self.root)
        self.assertTrue(any('sandbox' in x for x in lines), lines)

    def test_a_container_tool_that_does_not_answer_stops_the_tick_and_blames_no_card(self):
        from helpers import fake_bin

        self.card(mode='real', sandbox={'runtime': 'docker', 'image': 'box:1'})
        for body, down in (('echo "Cannot connect to the Docker daemon" >&2; exit 1', True), ('echo 27.3.1', False)):
            bin_dir = fake_bin(Path(tempfile.mkdtemp()), 'docker', body)
            with mock.patch.dict(os.environ, {'PATH': bin_dir + os.pathsep + os.environ['PATH']}), no_process():
                try:
                    lines = runner.tick(self.gh, self.cfg, self.root)
                except AssertionError:  # an agent started: it can only have been because the tool answered
                    lines = []
            said = [x for x in lines if 'container tool' in x]
            self.assertEqual(bool(said), down, lines)
            if down:
                self.assertIn('No card is blamed and no attempt is used', said[0])
                self.assertFalse([c for c in self.gh.comments(1) if 'attempt' in c['body']], self.gh.comments(1))

    def test_the_runner_step_starts_no_agent_in_real_work_and_starts_one_in_practice(self):
        self.card(mode='real', sandbox={'runtime': 'docker', 'image': 'box:1'})
        me = self.cfg['accounts']['runner']
        with no_process():  # even with a sandbox set, step's default launch is on the host: refused
            said = runner.step(self.gh, self.cfg, self.root, self.gh.issue(1), me)
        self.assertIn('no agent starts', said)
        self.setUp()
        self.card(mode='practice')
        with mock.patch.object(
            adapters,
            'subprocess',
            types.SimpleNamespace(**dict(vars(subprocess), Popen=mock.Mock(side_effect=FileNotFoundError))),
        ) as sp:
            p = sp.Popen

            runner.step(self.gh, self.cfg, self.root, self.gh.issue(1), me)
        self.assertTrue(p.called)

    def test_agents_launch_refuses_in_real_work_whatever_the_sandbox_setting(self):
        for sb in ({}, {'runtime': 'docker', 'image': 'box:1'}):
            cfg = dict(copy.deepcopy(CFG), mode='real', sandbox=sb)
            with no_process(), self.assertRaises(FactoryError) as e:
                agents.launch(cfg, 'builder', 'Build.', self.root, self.root / 'runs' / '4')
            self.assertIn('no agent starts', str(e.exception))

    def test_the_adapter_itself_refuses_so_no_new_caller_can_go_round(self):
        rt = adapters.for_model(CFG['models']['primary'])
        with no_process(), self.assertRaises(FactoryError):
            rt.run('hi', self.root, {}, dict(CFG, mode='real'))

    def test_doctor_sends_no_test_request_to_a_model_tool_in_real_work(self):
        from onboarding import setup

        out = []
        with no_process():
            ok = setup.signed_in(dict(CFG, mode='real'), 'primary', CFG['models']['primary'], out.append)
        self.assertTrue(ok)
        self.assertIn('only in the sandbox', out[0])

    def test_review_run_starts_no_agent_in_real_work(self):
        tmp, root = repo_with_origin()
        rec = records.Records(root / '.factory' / 'records')
        test_records.seed_decomposition(rec, 'run-1')
        cfg = dict(copy.deepcopy(CFG), mode='real')
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
            mock.patch.object(factory, 'load_config', return_value=cfg, create=True),
            redirect_stdout(io.StringIO()),
            no_process(),
        ):
            factory.main(['review-run', 'run-1'])


class ModelBackedHelpers(unittest.TestCase):
    """A monitor or classifier that is a model tool starts under the same guard in real work; a script does not."""

    def cfg(self, key, cmd):
        return dict(copy.deepcopy(CFG), mode='real', **{key: cmd})

    def test_a_model_backed_monitor_is_refused_in_real_work_and_a_script_is_not(self):
        model = CFG['models']['primary']['command']
        with mock.patch.object(monitor.subprocess, 'run', side_effect=AssertionError('a model started')):
            flags = monitor.scan('hello', 'x', self.cfg('monitor_cmd', list(model)))
        self.assertIn('no agent starts', flags[0]['excerpt'])
        ran = mock.Mock(return_value=mock.Mock(returncode=0, stdout='ok'))
        with mock.patch.object(monitor.subprocess, 'run', ran):
            self.assertEqual(monitor.scan('hello', 'x', self.cfg('monitor_cmd', ['./judge.sh'])), [])
        self.assertTrue(ran.called)

    def test_review_run_refuses_a_model_backed_classifier_in_real_work(self):
        tmp, root = repo_with_origin()
        rec = records.Records(root / '.factory' / 'records')
        test_records.seed_decomposition(rec, 'run-1')
        cfg = self.cfg('classifier_cmd', list(CFG['models']['primary']['command']))
        with self.assertRaises(FactoryError), no_process():
            review.replay(rec, 'run-1', cfg)
        for wrapped in (['sh', '-c', 'codex -p'], ['env', 'codex', '-p']):  # a wrapper does not hide a model tool
            with self.assertRaises(FactoryError), no_process():
                review.replay(rec, 'run-1', dict(cfg, classifier_cmd=wrapped))
        review.replay(rec, 'run-1', dict(cfg, classifier_cmd=['./judge.sh']))  # a plain script is not an agent


class TheRelayLauncher(unittest.TestCase):
    setUp, args, launch = (getattr(test_sandbox.FakeRuntimeTest, n) for n in ('setUp', 'args', 'launch'))

    @needs_sockets
    def test_real_work_starts_an_agent_only_through_the_sandbox_wrapper(self):
        cfg = dict(test_sandbox.sandboxed(), mode='real')
        ok, log = self.launch(cfg)  # the wrapper is on: the container runs
        self.assertTrue(ok, log.read_text())
        self.assertTrue(self.args('run'))
        rl = relay.Relay(cfg, self.root, remote=str(self.tmp / 'origin.git'))
        with self.assertRaises(FactoryError) as e:  # the same launcher with no wrapper: the agent would run bare
            relay.launcher(cfg, self.root, relay=rl)(cfg, 'builder', 'Build.', self.root, self.root / 'runs' / '5')
        self.assertIn('no agent starts', str(e.exception))
        self.assertFalse((self.root / 'runs' / '5').exists())

    def test_real_work_with_the_sandbox_unsound_is_refused_even_with_the_wrapper(self):
        cfg = dict(test_sandbox.sandboxed(), mode='real')
        cfg['models'] = {k: dict(v, wrapped=False) for k, v in CFG['models'].items()}
        with self.assertRaises(FactoryError) as e:
            self.launch(cfg)
        self.assertIn('cannot run inside the kit', str(e.exception))


class NoSecondWayToStartAnAgent(unittest.TestCase):
    """A new place that starts a model tool's process fails here until it goes through the one guard."""

    def functions(self):
        # the code that could start a model tool; the code map's git helper starts `git` only and never a model tool
        for path in sorted(
            p for d in _paths.CODE_FOLDERS if d != 'codemap' for p in SFK.parent.joinpath(d).glob('*.py')
        ):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield path.name, node

    def test_a_process_is_born_only_in_the_adapter_and_both_guarded_places_call_the_guard(self):
        spawns = set()
        for name, fn in self.functions():
            src = ast.unparse(fn)
            if ('Popen(' in src or 'spawn(' in src) and name != 'common.py':  # adapters.spawn is the one Popen
                spawns.add((name, fn.name))
            if "['command']" in src and ('run(' in src or 'Popen(' in src or 'run_tracked(' in src):
                spawns.add((name, fn.name))
            if 'for_model(' in src and 'run_tracked(' in src:  # the relay's launch names its tool through the runtime
                spawns.add((name, fn.name))
        self.assertEqual(
            {(n, f) for n, f in spawns if (n, f) not in {('relay_client.py', 'main')}},
            {
                ('adapters.py', 'spawn'),
                ('adapters.py', 'run_tracked'),
                ('adapters.py', 'start'),
                ('relay.py', 'launcher'),
                ('relay.py', 'launch'),
                ('probe.py', 'probe'),  # one tiny question to a model tool through Adapter.run, which holds the guard
                ('leaks.py', 'scan_history'),  # git reading its own log as a stream, for the time limit: no model tool
                ('servers.py', 'start_one'),  # a server of the project's pack: not a model tool, tracked like an agent
            },
        )
        for name, fn in self.functions():
            if (name, fn.name) in {('adapters.py', 'start'), ('relay.py', 'launch')}:
                self.assertIn('sandbox.require(', ast.unparse(fn), (name, fn.name))
