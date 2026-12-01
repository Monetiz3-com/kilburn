"""W12 (docs/program/BUILD-W12.md), the audit's findings for set-up, install, plan, documents and skills. Each test is
driven through a real entry and fails when the code it guards is taken out; the change note names the line taken out."""

import copy
import re
import shutil
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup
from test_plan import PRD, REQUIREMENT, plan_dir, task, wave
from test_unplanned import CARD, Unplanned

from fake import CFG
from helpers import no_fetch, not_a_mac, repo_with_origin, sh
from repo_helpers import Project, manifest, write
from sfk import agents, mergejob, plan
from sfk.common import ROLES, FactoryError

HIDDEN = '/var/lib/factory/hidden-checks-of-the-planning-side'


class A25AJudgeThatRunsNoTestIsRefused(unittest.TestCase):
    def refused(self, accept, shapes=None):
        from sfk.common import DEFAULTS

        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
                'acceptance_ran_patterns': DEFAULTS['acceptance_ran_patterns'],
            }
        )
        failing = (
            'import unittest\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 2)\n'
        )
        files = dict(manifest('T5', ['src/**'], accept), **{'tests/acceptance/T5/test_a.py': failing})
        p.pr('T5.s', files)
        return p.run()[0][0]

    def test_a_command_that_only_checks_that_the_code_file_exists_is_refused(self):
        out = self.refused('test -f src/greet.py')  # fails now, runs no test, and would pass once any file is there
        self.assertIn('judging command', out)

    def test_a_command_that_fails_with_no_test_result_in_its_output_is_refused(self):
        out = self.refused('pytest tests/acceptance/T5/nothing_here -q')  # the runner says no test ran: it did not run
        self.assertIn('did not run, so it proves nothing', out)

    def test_a_command_that_runs_the_test_but_ends_in_another_check_that_fails_is_refused(self):
        out = self.refused('python3 -m unittest tests/acceptance/T5/test_a.py && test -f src/greet.py')
        self.assertIn('judging command', out)  # without a shell the `&&` is a word of the test runner's own line
        self.assertNotIn('waiting for approvals', out)

    def test_a_command_that_runs_the_added_test_is_accepted(self):
        self.assertIn('waiting for approvals', self.refused('python3 -m unittest tests/acceptance/T5/test_a.py'))


class A19TheHiddenFolderIsInNoPrompt(unittest.TestCase):
    ISSUE = {'number': 3, 'title': 't', 'body': 'b'}

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = dict(copy.deepcopy(CFG), hidden_checks_dir=HIDDEN)

    def prompt(self, role, **more):
        text = agents.skills(self.root, self.cfg, role)
        return agents.prompt(role, self.cfg, self.ISSUE, {'pr': {'number': 9, 'head': 'abc'}}, skills=text, **more)

    def test_the_prompt_of_every_role_holds_nothing_of_it(self):
        for role in ROLES:
            self.assertNotIn(HIDDEN, self.prompt(role), role)

    def test_a_prompt_that_would_name_it_is_refused_whatever_put_it_there(self):
        for role in ROLES:
            for where, value in (
                ('lessons', 'see %s/T1/check' % HIDDEN),
                ('untrusted', {'pull_request': 1, 'head': 'x', 'items': [HIDDEN]}),
            ):
                with self.assertRaises(FactoryError, msg='%s via %s' % (role, where)):
                    self.prompt(role, **{where: value})
            carries = 'MARK' in agents.prompt(role, self.cfg, dict(self.ISSUE, body='MARK'), {})
            if carries:  # a reviewer reads evidence in place of the card's body
                with self.assertRaises(FactoryError, msg=role):
                    agents.prompt(role, self.cfg, dict(self.ISSUE, body='read %s' % HIDDEN), {})


class A20FourRefusalsNameTheFileAndTheLine(unittest.TestCase):
    def line(self, root, path, n):
        return (Path(root) / path).read_text().splitlines()[n - 1]

    def refusal(self, out, needle):
        found = [p for p in out if needle in p]
        self.assertEqual(len(found), 1, out)
        m = re.match(r'(\S+?):(\d+): ', found[0])
        self.assertTrue(m, found[0])
        return m.group(1), int(m.group(2)), found[0]

    def test_an_unfinished_marker_names_the_line_that_holds_it(self):
        root = plan_dir(**{plan.PRD: PRD.replace('## Later', 'TBD: pricing\n\n## Later')})
        path, n, _ = self.refusal(plan.check(root), 'unfinished')
        self.assertIn('TBD', self.line(root, path, n))

    def test_an_unserved_requirement_names_the_line_of_that_requirement(self):
        root = plan_dir(**{'docs/plan/wave-1.json': wave([task('A')], ['R-1', 'R-2'])})
        path, n, msg = self.refusal(plan.check(root), 'R-2 has no task')
        self.assertIn('R-2', self.line(root, path, n))

    def test_a_wave_that_is_too_large_names_the_first_task_beyond_the_limit(self):
        root = plan_dir(**{'docs/plan/wave-1.json': wave([task(x) for x in 'ABCDEF'], ['R-1', 'R-2'])})
        path, n, msg = self.refusal(plan.check(root, wave_size=5), 'more than the wave size')
        self.assertIn('"F"', self.line(root, path, n))

    def test_an_id_that_is_gone_names_the_line_it_had_on_main(self):
        tmp, repo = repo_with_origin()
        write(repo, {plan.PRD: PRD})
        sh('git', '-C', str(repo), 'add', '-A')
        sh('git', '-C', str(repo), 'commit', '-q', '-m', 'prd')
        sh('git', '-C', str(repo), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(repo), 'fetch', '-q', 'origin')
        write(repo, {plan.PRD: PRD.replace('- R-2: an export of 10,000 rows finishes in 5 seconds\n', '')})
        write(repo, {'docs/plan/requirement.md': REQUIREMENT, 'docs/plan/wave-1.json': wave([task('A')], ['R-1'])})
        _, n, msg = self.refusal(plan.check(repo, ref='origin/main'), 'and is gone')
        self.assertIn('R-2', PRD.splitlines()[n - 1])  # the line it had on main
        self.assertIn('on main', msg)


class A21TheMaintenanceKindAndTheDefectWithNoTest(unittest.TestCase):
    setUp, world, tick, state, manifest, person_merges_specs = (
        getattr(Unplanned, n) for n in ('setUp', 'world', 'tick', 'state', 'manifest', 'person_merges_specs')
    )

    def test_a_maintenance_card_walks_spec_then_build_then_a_check_and_is_never_sorted(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'kind/maintenance'))
        self.manifest(kind='behaviour')
        w = self.world()
        self.tick(w, 14)
        self.assertNotIn('sorter', w.ran)  # it came with its kind
        ran = [r for r in w.ran if r in ('spec_writer', 'builder', 'build_checker', 'reviewer')]
        self.assertEqual(ran[:2], ['spec_writer', 'builder'], w.ran)

    def test_a_defect_whose_spec_adds_no_failing_test_is_refused_and_no_build_follows(self):
        p = Project()
        spec = dict(manifest('T5', ['src/**'], 'sh tests/acceptance/T5/test_a.sh', kind='fix'))
        p.pr('T5.s', spec)  # a manifest and a contract, and no test that fails by showing the fault
        lines, _ = p.run()
        self.assertIn('adds no acceptance test', lines[0])
        self.assertEqual(p.gh.merges, [])


class A23TheFirstWaveRuleOnEveryPath(unittest.TestCase):
    """A new project's first wave holds one task: the command line, the queue and the merge job's grade of a plan all
    read the project kind, from the one function."""

    def project(self, kind):
        from test_mergejob import FEATURE
        from test_mergejob import PlanAndLessonsPRs as P

        from sfk.common import DEFAULTS

        p = Project(
            {
                'risk_policy': DEFAULTS['risk_policy'],
                'owner_approval': 'every',
                'owners': ['the-owner'],
                'project': kind,
            },
            files=dict(FEATURE, **{'README.md': P.PLAN.get('README.md', '')}),
        )
        return p, P.PLAN

    def graded(self, kind):
        from test_plan import README

        p, files = self.project(kind)
        p.main_commit('readme', {'README.md': README})
        p.pr('1.p', files)  # the plan holds two tasks in its first wave
        return p.run()[0][0]

    def test_the_merge_job_refuses_a_first_wave_of_two_tasks_in_a_new_project(self):
        self.assertIn('the first wave of a new project holds one task', self.graded('new'))

    def test_the_same_plan_of_an_existing_project_is_graded_as_before(self):
        self.assertNotIn('the first wave of a new project', self.graded('existing'))

    def test_the_command_line_and_the_queue_and_the_merge_job_use_the_one_function(self):
        import inspect

        from sfk import mergejob, queue

        for module in (mergejob, queue, plan):
            self.assertIn('check_cfg(', inspect.getsource(module), module.__name__)


class A22DoctorItselfAfterASetUp(unittest.TestCase):
    """Set-up runs for real; GitHub then answers as it would once the owner applied the protection set-up asks for."""

    def script(self, cfg):
        import base64
        import json

        prot = mergejob.protection(cfg)
        on = {'enabled': True}
        github = {
            'required_status_checks': prot['required_status_checks'],
            'required_pull_request_reviews': prot['required_pull_request_reviews'],
            'enforce_admins': on,
            'restrictions': {'users': [{'login': cfg['accounts']['merger']}], 'teams': [], 'apps': []},
            'allow_force_pushes': {'enabled': False},
            'allow_deletions': {'enabled': False},
        }
        owners = {'type': 'file', 'sha': 's', 'content': base64.b64encode(setup.codeowners(cfg).encode()).decode()}
        who = {
            t: cfg['accounts'][a] for a, t in (('builder', 'b'), ('reviewer', 'r'), ('merger', 'm'), ('runner', 'n'))
        }
        users = ';;\n'.join('  %s*) echo \'{"login":"%s"}\'' % (t, login) for t, login in who.items())
        return (
            'case "$*" in\n'
            '  *"api -X GET user"*) case "$GH_TOKEN" in\n%s;;\n  esac ;;\n'
            '  *"collaborators/"*) echo \'{"permission":"write"}\' ;;\n'
            '  *"/protection"*) echo \'%s\' ;;\n'
            '  *"contents/.github/CODEOWNERS"*) echo \'%s\' ;;\n'
            '  *"api -X GET repos/acme/widgets"*) echo \'{"private": true}\' ;;\n'
            '  *"page=1"*) printf \'[]\\n\' ;;\n  *) echo "unexpected $*" >&2; exit 1 ;;\nesac\n'
            % (users, json.dumps(github), json.dumps(owners))
        )

    def test_doctor_after_a_complete_set_up_finds_nothing_to_fix(self):
        no_fetch(self)
        not_a_mac(self)
        import json
        import os
        from unittest import mock

        from onboarding import wizard
        from test_wizard import NINE, quiet

        from fake import FakeGitHub
        from helpers import fake_bin
        from sfk.common import load_config

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', 'https://github.com/acme/widgets.git')
        answers = dict(NINE, project='new', checks_on='computer', services='-', secret_cmd='-')
        wizard.run(root, out=quiet, answers=answers, env={}, prove=lambda *a: [], gh=(FakeGitHub(), FakeGitHub()))
        path = root / '.factory' / 'config.json'
        body = json.loads(path.read_text())
        path.write_text(json.dumps(dict(body, mode='practice')))  # a practice project: its approvals may be local
        cfg = load_config(root)
        bins = fake_bin(tmp, 'gh', self.script(cfg))
        fake_bin(tmp, 'codex', 'echo ok')
        fake_bin(tmp, 'claude', 'echo ok')
        tokens = {
            cfg['tokens'][a]: t
            for a, t in (('builder', 'b1'), ('reviewer', 'r1'), ('merger', 'm1'), ('runner', 'n1'))
            if cfg['tokens'].get(a)
        }
        lines = []
        with mock.patch.dict(os.environ, dict(tokens, PATH=bins + ':/usr/bin:/bin')):
            bad = setup.doctor(cfg, out=lines.append, root=root)
        self.assertEqual([x for x in lines if x.startswith('PROBLEM')], [])
        self.assertEqual(bad, 0, lines)


if __name__ == '__main__':
    unittest.main()
