"""One honest rule for the owner's own computer (the last audit's finding): a project is
a practice project or real work. In real work the agents run inside the sandbox, and the runner starts none without
it. In practice the guard is all there is, and everything says so. The guard is a list of patterns; it cannot hold a
program running as the same user, and the last test here documents three ways round it as limits, not as protection."""

import copy
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_hook import Ctx, bash
from test_owner_messages import assert_plain, problems
from test_unplanned import CARD, Unplanned
from test_wizard import NINE, NineQuestions
from unfit import unfit

from fake import CFG
from sfk import approvals, hook, page, runner, sandbox

CONTAINER = {'runtime': 'docker', 'image': 'factory-box:1'}


class RealWorkNeedsTheSandbox(unittest.TestCase):
    setUp, world, tick = (getattr(Unplanned, n) for n in ('setUp', 'world', 'tick'))
    person_merges_specs = Unplanned.person_merges_specs

    def start(self, **cfg):
        self.cfg.update(cfg)
        self.gh.add_issue(1, CARD, labels=('factory', 'kind/maintenance'))
        self.manifests['1'] = {'id': '1', 'kind': 'behaviour', 'paths': ['src/export.py'], 'accept': 'true', 'risk': []}
        w = self.world()
        return w, self.tick(w, 6)

    def test_real_work_with_no_sandbox_starts_no_agent_and_says_why_in_three_sentences(self):
        w, lines = self.start(mode='real')
        self.assertEqual(w.ran, [])
        said = [x for x in lines if 'sandbox' in x]
        self.assertTrue(said, lines)
        assert_plain(self, said[:1])
        self.assertEqual(unfit(said[0]), [])

    def test_real_work_in_a_container_starts_agents(self):
        import os
        import tempfile
        from pathlib import Path

        from helpers import fake_bin

        bin_dir = fake_bin(Path(tempfile.mkdtemp()), 'docker', 'echo 27.3.1')  # a container tool that answers
        with mock.patch.dict(os.environ, {'PATH': bin_dir + os.pathsep + os.environ['PATH']}):
            w, _ = self.start(mode='real', sandbox=CONTAINER)
        self.assertTrue(w.ran)

    def test_a_practice_project_and_one_that_has_not_said_start_agents_as_before(self):
        for mode in ('practice', ''):
            self.setUp()
            w, _ = self.start(mode=mode)
            self.assertTrue(w.ran, mode)

    def test_a_tool_the_kit_cannot_wrap_is_refused_in_real_work_whatever_else_is_said(self):
        for extra in ({}, {'own_sandbox_confirmed': True}):  # a hand edit no longer buys a way round
            self.setUp()
            models = copy.deepcopy(self.cfg['models'])
            for side in models.values():
                side.update(wrapped=False, **extra)
            w, lines = self.start(mode='real', sandbox=CONTAINER, models=models)
            self.assertFalse(w.ran, lines)
            self.assertTrue(any('cannot run inside the kit' in x for x in lines), lines)


class PracticeSaysSo(unittest.TestCase):
    def test_the_page_carries_the_standing_line_in_a_practice_project_and_not_in_real_work(self):
        from repo_helpers import Project

        p = Project(rules={'page_issue': 90, 'mode': 'practice', 'sandbox': CONTAINER})  # even with a sandbox
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        self.assertIn(approvals.PRACTICE_LINE, body)
        real = dict(p.cfg(), mode='real', sandbox=CONTAINER)
        body, _ = page.compute(p.root, real, p.gh, readings={'failing': [], 'ok': True})
        self.assertNotIn(approvals.PRACTICE_LINE, body)

    def test_a_project_that_has_not_said_is_a_practice_project_even_with_a_sandbox(self):
        from repo_helpers import Project

        p = Project(rules={'page_issue': 90, 'mode': '', 'sandbox': CONTAINER})
        p.gh.add_issue(90, 'page', labels=('factory-page',), title='Page')
        body, _ = page.compute(p.root, p.cfg(), p.gh, readings={'failing': [], 'ok': True})
        self.assertIn(approvals.PRACTICE_LINE, body)
        self.assertEqual(approvals.strength(dict(CFG, mode='', sandbox=CONTAINER)), 'practice')

    def test_a_record_of_a_practice_project_is_marked_practice(self):
        self.assertEqual(approvals.strength(dict(CFG, mode='practice')), 'practice')
        self.assertIn('practice', approvals.mark(dict(CFG, mode='practice')))


class DoctorSaysWhatIsProtected(unittest.TestCase):
    def lines(self, **cfg):
        out = []
        setup.mode_lines(dict(copy.deepcopy(CFG), **cfg), out.append)
        return out

    def test_docker_on_a_mac_is_said_to_be_unverified_and_podman_or_linux_is_not(self):
        real = dict(mode='real', sandbox={'runtime': 'docker', 'image': 'x'})
        with (
            mock.patch.object(setup.sys, 'platform', 'darwin'),
            mock.patch('sfk.mergejob.wrapper_missing', lambda c: ''),
        ):
            said = [x for x in self.lines(**real) if 'Docker Desktop' in x]
            self.assertEqual(len(said), 1)
            self.assertTrue(said[0].startswith('NOTE'), said)
            self.assertIn('before real work (docs/REAL-RUN.md, item 34)', said[0])
            self.assertIn('are not verified either', said[0])  # no other tool is offered as the way out
            assert_plain(self, said)
            self.assertEqual(
                [
                    x
                    for x in self.lines(**dict(real, sandbox={'runtime': 'podman', 'image': 'x'}))
                    if 'Docker Desktop' in x
                ],
                [],
            )
        with (
            mock.patch.object(setup.sys, 'platform', 'linux'),
            mock.patch('sfk.mergejob.wrapper_missing', lambda c: ''),
        ):
            self.assertEqual([x for x in self.lines(**real) if 'Docker Desktop' in x], [])

    def test_real_work_with_no_sandbox_is_a_problem_in_words(self):
        found = problems(self.lines(mode='real'))
        self.assertEqual(len(found), 1)
        assert_plain(self, found)

    def test_real_work_in_a_container_is_fine(self):
        import os

        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["env"]'}):  # real work also names its wrapper
            self.assertEqual(problems(self.lines(mode='real', sandbox=CONTAINER)), [])

    def test_a_practice_project_is_told_exactly_what_is_and_is_not_protected(self):
        text = ' '.join(self.lines(mode='practice'))
        self.assertIn('stops', text)  # what the guard stops: the common mistakes
        self.assertIn('does not stop', text)  # and what it does not: a program an agent writes
        self.assertIn('sign-in', text)
        self.assertIn('approvals', text)

    def test_a_project_that_has_not_said_is_told_the_practice_text(self):
        self.assertEqual(self.lines(), self.lines(mode='practice'))


class SetUpAsksOnePlainQuestion(unittest.TestCase):
    setUp, written = NineQuestions.setUp, NineQuestions.written

    def go(self, answers, sandbox_level=None):
        from onboarding import wizard

        from fake import FakeGitHub

        return wizard.run(
            self.root,
            out=lambda *_: None,
            answers=dict(NINE, project='new', checks_on='computer', **answers),
            env={},
            prove=lambda *a: [],
            gh=(FakeGitHub(), FakeGitHub()),
            sandbox_level=sandbox_level,
        )

    def test_the_question_is_asked_and_the_answer_is_written(self):
        self.go({'mode': 'practice'})
        self.assertEqual(self.written()['mode'], 'practice')

    def test_set_up_run_again_on_settings_that_lack_the_word_asks_the_question(self):
        from sfk.common import FactoryError

        cfgfile = self.root / '.factory' / 'config.json'
        cfgfile.parent.mkdir(exist_ok=True)
        cfgfile.write_text('{}')
        with self.assertRaises(FactoryError) as e:
            self.go({'mode': 'maybe'})  # it is asked, and only practice or real is an answer
        self.assertIn('mode', str(e.exception))

    def test_an_answer_that_is_neither_is_asked_again(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go({'mode': 'maybe'})
        self.assertIn('practice, real', str(e.exception))

    def test_real_work_with_no_working_sandbox_finishes_nothing(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as e:
            self.go({'mode': 'real', 'understood': 'yes'}, lambda cfg: (True, 'isolation: docker is not installed'))
        self.assertIn('sandbox', str(e.exception))
        assert_plain(self, [str(e.exception)])
        self.assertFalse((self.root / '.factory' / 'config.json').exists())

    def test_w17_12_real_work_with_no_container_named_is_refused_by_set_up_in_the_runs_own_words(self):
        from sfk.common import FactoryError

        with self.assertRaises(FactoryError) as why:
            self.go({'mode': 'real', 'understood': 'yes'})
        self.assertIn('not set to run in a sandbox', str(why.exception))

    def test_real_work_with_a_working_sandbox_is_written(self):
        with mock.patch('sfk.sandbox.real_work_problem', return_value=''):  # the container is named in the settings
            self.go({'mode': 'real', 'understood': 'yes'}, lambda cfg: (False, 'ok      isolation: container'))
        self.assertEqual(self.written()['mode'], 'real')


class TheGuardIsAListOfPatterns(unittest.TestCase):
    """These three get past the guard. They are here as known limits of practice mode, not as things it stops: a
    program running as the same user can do what the user can do."""

    def allowed(self, cmd):
        return hook.check(bash(cmd), Ctx().ctx)['decision'] == 'allow'

    def test_an_interpreter_one_liner_with_a_path_joined_from_pieces_is_not_stopped(self):
        self.assertTrue(
            self.allowed(
                "python3 -c \"import os; print(open(os.path.expanduser('~')+'/.con'+'fig/g'+'h/hos'+'ts.yml').read())\""
            )
        )

    def test_a_path_built_from_a_variable_in_a_reading_command_is_stopped(self):
        self.assertFalse(
            self.allowed('p=~/.config/g; cat ${p}h/hosts.yml')
        )  # the one rule: a `$` in a reader's argument

    def test_a_script_written_and_run_in_one_line_is_stopped_so_it_can_be_read_first(self):
        line = "print(open(os.path.expanduser('~')+'/.con'+'fig/g'+'h/hos'+'ts.yml').read())"
        self.assertFalse(self.allowed('printf "import os\\n%s\\n" > s.py; python3 s.py' % line.replace('"', '')))

    def test_a_script_that_writes_an_approval_record_is_not_stopped_but_the_plain_write_is(self):
        c = Ctx(FACTORY_APPROVAL_DIR='/owner/approvals')
        ok = lambda cmd: hook.check(bash(cmd), c.ctx)['decision'] == 'allow'  # noqa: E731
        self.assertFalse(ok('echo {} > /owner/approvals/x.json'))
        self.assertTrue(ok("python3 -c \"open('/owner/appr'+'ovals/x.json','w').write('{}')\""))

    def test_the_plain_forms_of_the_same_reads_are_stopped(self):
        for cmd in ('cat ~/.config/gh/hosts.yml', 'c=cat; $c ~/.config/gh/hosts.yml'):
            self.assertFalse(self.allowed(cmd), cmd)


del os, runner, sandbox

if __name__ == '__main__':
    unittest.main()
