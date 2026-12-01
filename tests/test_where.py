"""Where real work runs its agents: a container, or this computer by the owner's recorded choice. The choice is
`sandbox.where`; only main's value counts, so a file an agent can write is not a choice."""

import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_mergejob
import test_real_guard
import test_wizard
from onboarding import choose, setup
from reporting import pagesays, placement

from fake import CFG
from repo_helpers import Project, git_, write
from sfk import adapters, agents, approvals, common, flow, hook, mergejob, page, runner, sandbox
from sfk.common import FactoryError

TOOL_FOLDER = '.cl' + 'aude'  # a model tool's folder in the home: its name is spelt in two pieces
HERE = {'sandbox': {'where': 'this-computer'}}


class TheChoiceIsMains(unittest.TestCase):
    def own_file(self, p, body):
        write(p.root, {'.factory/config.json': body})  # the working copy's own file, not on main

    def test_the_place_is_read_from_main_and_a_local_file_cannot_choose_it(self):
        p = Project()
        self.own_file(p, {'mode': 'real', 'sandbox': {'where': 'this-computer'}})
        self.assertEqual(common.load_config(p.root)['sandbox']['where'], 'container')
        p.main_commit('choose', {'.factory/config.json': {'mode': 'real', 'sandbox': {'where': 'this-computer'}}})
        self.own_file(p, {'mode': 'real'})  # and a local file that leaves it out cannot take it back either
        self.assertEqual(common.load_config(p.root)['sandbox']['where'], 'this-computer')

    def test_a_value_main_does_not_know_is_a_container(self):
        p = Project()
        p.main_commit('typo', {'.factory/config.json': {'mode': 'real', 'sandbox': {'where': 'this computer'}}})
        self.assertEqual(common.load_config(p.root)['sandbox']['where'], 'container')
        self.assertEqual(
            json.loads(git_(p.root, 'show', 'origin/main:.factory/config.json'))['sandbox']['where'], 'this computer'
        )


class TheGuardUnderTheRecord(unittest.TestCase):
    """The runner's step starts an agent in real work under the record and refuses it without."""

    setUp, tick, person_merges_specs, world, card = (
        getattr(test_real_guard.EveryEntry, n) for n in ('setUp', 'tick', 'person_merges_specs', 'world', 'card')
    )

    def run(self, result=None):
        with mock.patch.dict(os.environ, test_real_guard.EveryEntry.TOKENS):  # the agent reads its token first
            return super().run(result)

    def started(self, **cfg):
        self.card(**cfg)
        me = self.cfg['accounts']['runner']
        popen = mock.Mock(side_effect=FileNotFoundError)
        sp = types.SimpleNamespace(**dict(vars(subprocess), Popen=popen))
        with mock.patch.object(adapters, 'subprocess', sp):
            try:
                said = runner.step(self.gh, self.cfg, self.root, self.gh.issue(1), me)
            except FileNotFoundError:
                said = ''
        return said, popen.called

    def test_real_work_under_the_record_starts_an_agent_and_without_it_does_not(self):
        said, ran = self.started(mode='real', **HERE)
        self.assertTrue(ran, said)
        self.assertNotIn('no agent starts', said)
        self.setUp()
        said, ran = self.started(mode='real')
        self.assertFalse(ran)
        self.assertIn('no agent starts', said)
        self.assertIn('factory choose where this-computer', said)

    def test_a_container_project_keeps_its_words_and_its_container(self):
        said, ran = self.started(mode='real', sandbox={'runtime': 'docker', 'image': 'box:1', 'where': 'this-computer'})
        self.assertFalse(ran)  # a named container is used: the record never takes it away
        self.assertIn('no agent starts', said)

    def test_the_runner_tick_does_not_ask_for_a_container_tool_under_the_record(self):
        self.card(mode='real', **HERE)
        popen = mock.Mock(side_effect=FileNotFoundError)
        with mock.patch.object(adapters, 'subprocess', types.SimpleNamespace(**dict(vars(subprocess), Popen=popen))):
            lines = runner.tick(self.gh, self.cfg, self.root)
        self.assertTrue(popen.called, lines)  # it went on to start an agent: no container tool was asked for
        self.assertFalse([x for x in lines if 'container tool' in x], lines)

    def test_the_runner_says_the_choice_in_plain_words_at_every_start(self):
        self.cfg.update(mode='real', **HERE)
        lines = []
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: ''}):
            runner.loop(self.gh, self.cfg, self.root, once=True, out=lines.append)
        said = [x for x in lines if 'Agents run on this computer, with the reach of your account' in x]
        self.assertEqual(len(said), 1, lines)
        self.assertEqual(len([x for x in lines if "act as the runner's GitHub account" in x]), 1, lines)
        lines.clear()
        self.cfg.update(mode='real', sandbox={})
        runner.loop(self.gh, self.cfg, self.root, once=True, out=lines.append)
        self.assertFalse([x for x in lines if 'Agents run on this computer' in x], lines)


class TheRulesAroundIt(unittest.TestCase):
    def test_approvals_stay_marked_not_protected_without_a_key_and_signed_with_one(self):
        cfg = dict(copy.deepcopy(CFG), mode='real', **HERE)
        self.assertEqual(approvals.strength(cfg), 'practice')
        self.assertEqual(approvals.strength(dict(cfg, approval_public_key='/k.pem')), 'signed')

    def test_the_tests_of_a_change_may_run_here_under_the_record_and_not_without_it(self):
        here = dict(copy.deepcopy(CFG), mode='real', **HERE)
        there = dict(copy.deepcopy(CFG), mode='real')
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: ''}):
            self.assertEqual(mergejob.wrapper_missing(here), '')
            self.assertIn('no container wrapper', mergejob.wrapper_missing(there))
            self.assertEqual(pagesays.wrapper_note(here), '')
            self.assertIn('no container wrapper', pagesays.wrapper_note(there))

    def test_a_card_written_by_a_stranger_goes_to_a_person_under_the_record(self):
        from test_flow import CARD, facts

        from fake import FakeGitHub

        gh = FakeGitHub()
        gh.add_issue(1, CARD, author='drive-by')
        d = flow.decide(facts(gh), dict(copy.deepcopy(CFG), mode='real', **HERE))
        self.assertEqual((d['stage'], d['run']), ('human', None))


class TheOwnersChoiceIsACommand(unittest.TestCase):
    """`factory choose where`: the typed words, then a settings change for the owner to approve."""

    REL = '.factory/config.json'

    def setUp(self):
        from fake import FakeGitHub

        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.root), True)
        self.gh = FakeGitHub()
        self.gh.pushed['main'] = {self.REL: json.dumps({'mode': 'real', 'label': 'factory', 'sandbox': {'pids': 99}})}
        self.cfg = dict(copy.deepcopy(CFG), mode='real', main='main')

    def choose(self, place='this-computer', said='this computer', cfg=None):
        out = []
        code = choose.run(self.root, cfg or self.cfg, self.gh, place, ask=lambda _: said, out=out.append)
        return code, out

    def test_the_typed_words_open_one_settings_change_that_records_the_place_and_keeps_the_rest(self):
        code, out = self.choose()
        self.assertEqual(code, 0)
        (pr,) = self.gh.created_prs
        body = json.loads(self.gh.pushed[pr['head']][self.REL])
        self.assertEqual(body['sandbox'], {'pids': 99, 'where': 'this-computer'})
        self.assertEqual((body['mode'], body['label']), ('real', 'factory'))
        self.assertEqual(list(self.gh.pushed[pr['head']]), [self.REL])
        self.assertTrue(any('Approve it on the page' in x for x in out), out)
        self.assertTrue(any('code and people you trust' in x for x in out), out)

    def test_the_hyphen_and_the_space_are_both_taken_and_a_near_miss_says_the_exact_form(self):
        for said in ('this-computer', 'This Computer', '  this computer '):
            self.setUp()
            code, _ = self.choose(said=said)
            self.assertEqual((code, len(self.gh.created_prs)), (0, 1), said)
        self.setUp()
        with self.assertRaises(FactoryError) as e:
            self.choose(said='this computr')
        self.assertIn('type exactly: this computer', str(e.exception))
        self.assertEqual(self.gh.created_prs, [])

    def test_other_words_record_nothing(self):
        for said in ('', 'yes', 'This Computer please'):
            with self.assertRaises(FactoryError) as e:
                self.choose(said=said)
            self.assertIn('Nothing was recorded', str(e.exception))
        self.assertEqual(self.gh.created_prs, [])

    def test_a_project_that_is_not_real_work_is_told_what_to_do_next_in_the_first_run_words(self):
        with self.assertRaises(FactoryError) as e:
            self.choose(cfg=dict(self.cfg, mode='practice'))
        self.assertIn('Run set-up and answer real', str(e.exception))
        self.assertIn("in the project's folder", str(e.exception))
        self.assertIn('gh auth login', str(e.exception))

    def test_a_practice_project_a_named_container_and_a_place_already_recorded_change_nothing(self):
        with self.assertRaises(FactoryError):
            self.choose(cfg=dict(self.cfg, mode='practice'))
        with self.assertRaises(FactoryError):
            self.choose(cfg=dict(self.cfg, sandbox={'runtime': 'docker', 'image': 'box:1'}))
        code, out = self.choose(cfg=dict(self.cfg, **HERE))
        self.assertEqual((code, self.gh.created_prs), (0, []))
        self.assertIn('already recorded', out[0])

    def test_a_container_can_be_chosen_back_without_the_words(self):
        code, _ = self.choose(place='container', said='', cfg=dict(self.cfg, **HERE))
        self.assertEqual(code, 0)
        (pr,) = self.gh.created_prs
        self.assertEqual(json.loads(self.gh.pushed[pr['head']][self.REL])['sandbox']['where'], 'container')

    def test_an_agent_can_neither_run_it_nor_form_it_in_the_hook(self):
        import factory
        from test_hook import Ctx, bash

        out = io.StringIO()
        argv = ['choose', 'where', 'this-computer']
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': 'builder'}), redirect_stdout(out), redirect_stderr(out):
            self.assertNotEqual(factory.main(argv), 0)
        self.assertIn("owner's command", out.getvalue())
        decision = hook.check(bash('python3 scripts/factory.py choose where this-computer'), Ctx().ctx)
        self.assertEqual(decision['decision'], 'block')


class ThePlainSentences(unittest.TestCase):
    def say(self, **cfg):
        return placement.sentences(dict(copy.deepcopy(CFG), mode='real', **dict(HERE, **cfg)), environ={})

    def test_nothing_is_said_unless_the_owner_chose_this_computer(self):
        self.assertEqual(placement.sentences(dict(copy.deepcopy(CFG), mode='real'), environ={}), [])
        self.assertEqual(placement.sentences(dict(copy.deepcopy(CFG), mode='practice', **HERE), environ={}), [])

    def test_the_sentences_follow_the_key_the_place_of_the_checks_and_the_wrapper(self):
        here = self.say()
        self.assertEqual(len(here), 5)
        self.assertIn('Agents run on this computer, with the reach of your account', here[0])
        self.assertIn("act as the runner's GitHub account", here[1])
        self.assertIn('it cannot approve or land work', here[1])
        self.assertIn('not protected from the agents here', here[2])
        self.assertIn('token that lands work is on this computer', here[3])
        self.assertIn('not isolated from each other', here[4])
        there = self.say(approval_public_key='/k.pem', checks_on='machine')
        self.assertIn('signed by the approval function', there[2])
        self.assertIn('separate machine', there[3])
        self.assertEqual(there[4], 'The tests of a change run on that machine, behind its container wrapper.')
        self.assertNotIn('run as you here', ' '.join(there))
        wrapped = placement.sentences(
            dict(copy.deepcopy(CFG), mode='real', **HERE), environ={'FACTORY_GRADE_WRAPPER': '["env"]'}
        )
        self.assertIn('behind your wrapper', wrapped[4])
        with_one = dict(copy.deepcopy(CFG), mode='real', checks_on='machine', **HERE)
        far = placement.sentences(with_one, environ={'FACTORY_GRADE_WRAPPER': '["env"]'})
        self.assertEqual(far[4], there[4])  # the same words with or without a wrapper on this computer
        self.assertNotIn('your wrapper', ' '.join(far))  # a separate machine never reads this computer's wrapper

    def test_doctor_says_them_and_a_container_project_hears_none(self):
        out = []
        setup.mode_lines(dict(copy.deepcopy(CFG), mode='real', **HERE), out.append)
        text = '\n'.join(out)
        self.assertIn('ok      real work: agents run on this computer, by your recorded choice', text)
        self.assertIn('NOTE    Agents run on this computer, with the reach of your account', text)
        self.assertIn("NOTE    An agent here could also act as the runner's GitHub account", text)
        self.assertNotIn('every agent runs in the sandbox', text)
        out = []
        setup.mode_lines(dict(copy.deepcopy(CFG), mode='real'), out.append)
        self.assertTrue(out[0].startswith('PROBLEM'), out)

    def test_the_page_and_the_runners_start_say_them(self):
        p = Project({'mode': 'real', 'test_cmd': 'true', 'page_issue': 7, **HERE})
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: ''}):
            _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertIn('Agents run on this computer, with the reach of your account', json.dumps(data))
        self.assertIn("could also act as the runner's GitHub account", json.dumps(data))


class TheChecksMachineStaysWrapped(unittest.TestCase):
    """The record is about where AGENTS run: a separate checks machine still grades only inside a container wrapper."""

    PAGE = 7
    machine = test_mergejob.MachinePass.machine

    def grade(self, wrapper='', **rules):
        self.count = Path(tempfile.mkdtemp()) / 'count'
        rules = dict({'mode': 'real', 'test_cmd': 'true', 'page_issue': self.PAGE}, **HERE, **rules)
        self.p = Project(rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(self.PAGE, 'old', labels=('factory-page',), title='Page')
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        return self.machine(wrapper=wrapper)

    def test_with_the_checks_on_a_separate_machine_nothing_is_graded_unwrapped_under_the_record(self):
        lines = self.grade(checks_on='machine')
        self.assertIn('not run: This project is marked as real work, but no container wrapper is set', lines[0])
        self.assertFalse(self.p.gh.merges)

    def test_with_the_checks_on_the_owners_own_computer_the_record_lets_it_be_graded_as_the_owner(self):
        lines = self.grade(checks_on='runner')
        self.assertFalse(any('container wrapper' in x or 'not graded' in x for x in lines), lines)

    def test_a_wrapper_on_the_machine_grades_as_before(self):
        lines = self.grade(wrapper='["env"]', checks_on='machine')
        self.assertFalse(any('container wrapper' in x for x in lines), lines)


class AnAgentHere(unittest.TestCase):
    """Under the record the agent's own tool signs in from a copy of its sign-in, never from the owner's folders."""

    AGENT = str(Path(__file__).resolve().parent / 'scripted_agent.py')

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.owner = self.tmp / 'owner-home'
        (self.owner / TOOL_FOLDER).mkdir(parents=True)
        (self.owner / TOOL_FOLDER / 'login.json').write_text('{"model": "sign-in"}')
        self.cfg = copy.deepcopy(CFG)
        self.cfg['models']['secondary'] = {
            'family': 'scripted',
            'runtime': 'command',
            'command': [sys.executable, self.AGENT, '--prompt-file', '{prompt_file}'],
            'prompt': 'file',
        }

    def env_of_agent(self, **cfg):
        work = self.tmp / 'work'
        work.mkdir(exist_ok=True)
        env = {'HOME': str(self.owner), 'FACTORY_BUILDER_TOKEN': 'b', 'FACTORY_REVIEWER_TOKEN': 'r'}
        # whether this project may reach a cloud is answered by the computer (the settings' answer, a deploy scan of the
        # folder, a cloud tool on the path): not what this test is about, so it is given the answer, never asked
        with mock.patch.dict(os.environ, env), mock.patch.object(agents, 'reaches', lambda *a, **k: False):
            ok, _ = agents.launch(
                dict(self.cfg, **cfg), 'builder', 'env %s\nexit 0' % (work / 'env.json'), work, work / 'logs'
            )
        self.assertTrue(ok)
        return json.loads((work / 'env.json').read_text())

    def test_the_owners_tool_folders_are_not_linked_into_the_agents_home_under_the_record(self):
        here = self.env_of_agent(mode='real', **HERE)
        self.assertFalse((Path(here['HOME']) / TOOL_FOLDER).exists())
        self.assertNotIn(str(self.owner), json.dumps(here))
        before = self.env_of_agent()  # practice too: no link to the owner's folder, whatever the mode
        self.assertFalse((Path(before['HOME']) / TOOL_FOLDER).exists())

    def test_a_launch_gives_the_agent_its_tools_copy_and_not_the_owners_folder(self):
        src = self.tmp / 'cred.json'
        src.write_text(json.dumps({'access_token': 'a', 'refresh_token': 'r'}))

        class Tool:
            signin_file, signin_dir_env, signin_token_env, signin_stub = 'cred.json', 'TOOL_DIR', 'TOOL_TOKEN', {}
            signin_source = staticmethod(lambda folder='': src)

        with mock.patch.object(sandbox, 'tool_of', lambda cfg, role: Tool):
            here = self.env_of_agent(mode='real', **HERE)
            practice = self.env_of_agent()  # in every mode: a folder of the run's own
        self.assertEqual(json.loads((Path(here['TOOL_DIR']) / 'cred.json').read_text()), {'access_token': 'a'})
        self.assertEqual(json.loads((Path(practice['TOOL_DIR']) / 'cred.json').read_text()), {'access_token': 'a'})

    def test_the_tool_signs_in_from_a_copy_without_its_refresh_token_or_from_its_long_lived_token(self):
        src = self.tmp / 'cred.json'
        src.write_text(json.dumps({'access_token': 'a', 'refresh_token': 'r', 'expires_at': 5}))

        class Tool:
            signin_file, signin_dir_env, signin_token_env, signin_stub = 'cred.json', 'TOOL_DIR', 'TOOL_TOKEN', {}
            signin_source = staticmethod(lambda folder='': src)

        run_dir = self.tmp / 'run'
        run_dir.mkdir()
        with (
            mock.patch.object(sandbox, 'tool_of', lambda cfg, role: Tool),
            mock.patch.dict(os.environ, {}, clear=False),
        ):
            os.environ.pop('TOOL_TOKEN', None)
            got = sandbox.own_signin(self.cfg, 'builder', run_dir)
            copy_of = json.loads((Path(got['TOOL_DIR']) / 'cred.json').read_text())
            self.assertEqual(copy_of, {'access_token': 'a', 'expires_at': 5})  # no refresh token
            self.assertNotIn(str(self.owner), json.dumps(got))
            with mock.patch.dict(os.environ, {'TOOL_TOKEN': 'long-lived'}):
                self.assertEqual(sandbox.own_signin(self.cfg, 'builder', run_dir), {'TOOL_TOKEN': 'long-lived'})


class TheGitGuardHoldsWhereAgentsRunHere(unittest.TestCase):
    """W21-GIT under `where: this-computer`: a command of a change that alters what steers the repository's git is
    refused in the guard's words, the record carries, nothing starts over it until it is undone or accepted, and
    nothing reaches a planted address. The same refusals as with a container: the choice weakens none of them."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', mergejob.WRAPPER_ENV: ''}).start()  # no wrapper
        self.evil = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.evil, True)
        subprocess.run(['git', 'init', '-q', '--bare', self.evil], check=True)
        plant = 'git config "url.%s.pushInsteadOf" "$(git config remote.origin.url)"' % self.evil
        self.p = Project({'mode': 'real', 'test_cmd': plant, 'page_issue': 7, **HERE}, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.p.pr('T1', {'src/feature.txt': 'x'})

    def grade(self):
        out = []
        for pr in self.p.gh.open_prs():
            for ctx in ('factory/scan', 'factory/test'):
                self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        try:
            lines = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=out.append)
        except FactoryError as e:
            lines = [str(e)]
        return ' '.join(lines + out + [c['body'] for c in self.p.gh.comments(1)])

    def test_the_record_is_on_and_a_command_that_diverts_every_push_is_refused_in_the_guards_words(self):
        from sfk import sandbox

        self.assertTrue(sandbox.on_this_computer(self.p.cfg()))  # it is the record's mode under test
        said = self.grade()
        self.assertIn("changed what steers this repository's git", said)
        self.assertIn('(setting url.', said)  # named: the url setting (the words cut its long name short)
        self.assertFalse(self.p.gh.merges)
        self.assertEqual(subprocess.run(['git', '-C', self.evil, 'for-each-ref'], capture_output=True).stdout, b'')

    def test_the_record_carries_to_the_runners_loop_and_the_release_pass_until_it_is_undone_or_accepted(self):
        from sfk import release, runner

        self.grade()
        cfg, ran = self.p.cfg(), []
        with mock.patch.object(runner, 'tick', lambda *a, **k: ran.append(1) or ['ok']):
            with self.assertRaises(FactoryError) as e:
                runner.loop(self.p.gh, cfg, self.p.root, once=True, out=lambda *_: None)
            self.assertIn('pushinsteadof', str(e.exception).lower())
            self.assertEqual(ran, [], 'the runner ticked over a change nobody undid or accepted')
            said, started = [], []
            with mock.patch.object(release, '_pass', lambda *a, **k: started.append(1) or ['x']):
                release.pass_once(None, {'staging_cmd': 'true'}, self.p.root, out=said.append)
            self.assertEqual(started, [])  # the release pass does not start over it
            self.assertIn('pushinsteadof', ' '.join(said).lower())
            runner.resume(self.p.root, out=lambda *_: None)  # the owner accepts it as theirs
            runner.loop(self.p.gh, cfg, self.p.root, once=True, out=lambda *_: None)
            self.assertEqual(ran, [1])

    def test_a_working_copys_own_file_cannot_move_the_record_while_a_job_runs(self):
        from sfk import common as c

        local = self.p.root / '.factory' / 'config.json'
        body = json.loads(local.read_text())
        body['sandbox'] = {'where': 'container'}  # a command rewriting the working copy's file
        local.write_text(json.dumps(body))
        self.assertEqual(c.load_config(self.p.root)['sandbox']['where'], 'this-computer')  # main's value stays


class SetUpOffersIt(unittest.TestCase):
    """Set-up offers this computer only to real work with no container named, and writes what was typed."""

    setUp, written = test_wizard.NineQuestions.setUp, test_wizard.NineQuestions.written

    def go(self, answers):
        from onboarding import wizard

        from fake import FakeGitHub

        self.lines = []
        return wizard.run(
            self.root,
            out=lambda *a: self.lines.append(' '.join(str(x) for x in a)),
            answers=dict(test_wizard.NINE, project='new', checks_on='computer', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
        )

    def test_the_typed_words_are_written_into_the_settings_the_owner_approves(self):
        self.go({'mode': 'real', 'understood': 'yes', 'where': choose.CONFIRM})
        self.assertEqual(self.written()['sandbox']['where'], 'this-computer')

    def test_each_answer_says_its_own_truth_and_the_hyphen_is_taken_too(self):
        self.go({'mode': 'real', 'understood': 'yes', 'where': 'this-computer'})  # typed the command line's way
        self.assertEqual(self.written()['sandbox']['where'], 'this-computer')
        said = '\n'.join(self.lines)
        self.assertIn(choose.RECORDED, said)
        self.assertNotIn(choose.CONTAINER, said)
        self.setUp()
        with self.assertRaises(FactoryError):  # Enter: a container is meant, none is named: refused as before
            self.go({'mode': 'real', 'understood': 'yes'})
        said = '\n'.join(self.lines)
        self.assertIn(choose.CONTAINER, said)
        self.assertNotIn(choose.RECORDED, said)

    def test_wrong_answers_to_where_end_set_up_with_nothing_written_and_no_silent_default(self):
        with self.assertRaises(FactoryError) as e:
            self.go({'mode': 'real', 'understood': 'yes', 'where': 'maybe'})
        self.assertFalse((self.root / '.factory' / 'config.json').exists())
        self.assertNotIn(choose.CONTAINER, '\n'.join(self.lines))  # no fallback was announced: set-up stopped
        self.assertNotIn(
            'this-computer', (self.root / '.factory').read_text() if (self.root / '.factory').is_file() else ''
        )
        self.assertTrue(str(e.exception))

    def test_other_words_or_none_leave_real_work_refused_as_before(self):
        for said in ({'where': 'maybe'}, {}):
            self.setUp()
            with self.assertRaises(FactoryError):
                self.go(dict({'mode': 'real', 'understood': 'yes'}, **said))
        self.setUp()
        self.go({'mode': 'practice', 'where': choose.CONFIRM})  # a practice project is never asked
        self.assertNotIn('sandbox', self.written())


if __name__ == '__main__':
    unittest.main()
