"""THE WHOLE FIRST DAY on a project with its own way of working and no kit (a pnpm workspace with vitest, Python parts
with tests, an AI agent's tool folder with its own hook and saved rules, git hooks, build specifications, an
infrastructure folder that defines a build started by a push, three timed workflows, a large folder of documents): the
look with each answer, set-up at a terminal, the settings pull request merged, and the owner's yes in place; and, on a
second copy of the project, the yes in a new home (`--folder` in the temp area): the old project untouched, the new
home complete and building, no hosted workflow, nothing of the old install, a reason for each path left out. How the
walk is built is in `test_the_whole_first_day.py`.
A mark (`known_fault`) whose test passes is stale: remove it."""

import ast
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes
from firstday_steps import (
    ANSWERS,
    LOOK,
    SAY_THE_PLAN,
    TYPED_REAL,
    YES,
    TheDay,
    lines,
    properties,
    says,
    the_plan,
)

from helpers import need_openssl, needs_sockets

OWNER = {'tty': True}


@properties
@needs_sockets
class TheOwnWayInPlace(TheDay):
    """The look, set-up and the yes in place, on a project with its own way of working."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.own_way()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.kept = kept
        cls.r = r = {}
        r['look'] = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True)
        r['look yes'] = d.run('fresh', '--look', answers={'new_repo': 'yes'}, readonly=True)
        r['look stay'] = d.run('fresh', '--look', '--must-stay', answers={'new_repo': 'yes'}, readonly=True)
        r['setup'] = d.run('setup', answers=dict(ANSWERS, project='existing'), typed=TYPED_REAL, limit=240, **OWNER)
        d.merge(1)
        d.store_tokens()
        r['look merged'] = d.run(
            'fresh', '--look', answers={'new_repo': 'no'}, readonly=True
        )  # the plan names the commit
        r['yes'] = d.run(
            'fresh',
            '--yes',
            *the_plan(r['look merged']),
            answers={'new_repo': 'no'},
            typed=[(r'deploy wired outside', 'yes'), SAY_THE_PLAN],
            **OWNER,
        )
        r['tests'] = d.shell('sh scripts/test.sh')

    def test_the_look_finds_the_timed_job_that_writes_and_not_the_two_that_only_report(self):
        out = self.r['look'].out
        timer = ' '.join(lines(out, '  - A job on a timer that I could not show harmless'))
        self.holds('sync-docs.yml' in timer, says(LOOK), 'the writing timer is not named: %r' % timer)
        self.holds(
            'nightly-report.yml' not in timer and 'weekly-audit.yml' not in timer,
            says(LOOK),
            'a job that only reports is named: %r' % timer,
        )

    def test_the_look_finds_the_hooks_the_agent_tool_the_build_files_and_the_deploy(self):
        out = self.r['look'].out
        for found in (
            'hooks that act when work is merged or sent: yes',
            '.claude/settings.json',
            'Dockerfile',
            'infra/main.tf',
        ):
            self.holds(found in out, says(LOOK), 'the look does not say %r' % found)

    def test_the_look_names_the_build_that_a_push_starts(self):
        self.holds(
            'infra/main.tf' in self.r['look'].out,
            says(LOOK),
            'the look names Dockerfile, buildspec.yml and cloudbuild.yaml, and not infra/main.tf',
        )

    def test_the_look_names_each_file_once(self):
        twice = re.search(r'(\b[\w.-]+\.yml), \1\b', self.r['look'].out)
        self.holds(not twice, 'the look lists the files it found', 'it said %r' % (twice and twice.group(0)))

    def test_a_new_repository_changes_the_call_and_must_stay_says_so(self):
        call = lambda r: lines(r.out, 'What I would do')[0]  # noqa: E731
        self.holds(
            call(self.r['look yes']) != call(self.r['look']),
            'a new repository may be made: the call changes',
            call(self.r['look yes']),
        )
        self.holds(
            'You said the repository must stay where it is' in self.r['look stay'].out,
            'must stay is said back',
            'it is not',
        )

    def test_set_up_at_a_terminal_opens_the_pull_request_and_leaves_the_project_alone(self):
        r = self.r['setup']
        self.holds('opened the settings pull request' in r.out, 'set-up opens the settings pull request', self.tail(r))
        gone = [n for n in self.kept if not (self.day.project / n).is_file()]
        self.holds(
            not gone,
            'set-up leaves alone "your source code, your tests, your build files, your workflows"',
            'missing: %s' % gone,
        )

    def test_the_yes_in_place_opens_the_settings_change_with_the_duties(self):
        r = self.r['yes']
        self.holds(r.code == 0 and 'opened the settings pull request' in r.out, says(YES), self.tail(r))
        self.holds('The duties are in the settings pull request' in r.out, says(YES), self.tail(r))

    def test_the_projects_own_checks_still_pass_after_the_day(self):
        code, out = self.r['tests']
        self.holds(code == 0, "the project's own checks are kept working", out[-300:])


@properties
@needs_sockets
class TheOwnWayInANewHome(TheDay):
    """The yes in a new home: `--folder` in the temp area."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.own_way()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.kept = kept
        cls.r = r = {}
        cls.home = home = str(d.area / 'atlas-home')
        r['setup'] = d.run('setup', answers=dict(ANSWERS, project='existing'), typed=TYPED_REAL, limit=240, **OWNER)
        d.merge(1)
        d.store_tokens()
        cls.tracked = firstday.git(d.project, 'ls-files').split('\n')
        cls.old_before = firstday.tree(d.project)
        cls.old_head = firstday.git(d.project, 'rev-parse', 'HEAD').strip()
        asks = [(r'new private repository', 'yes'), (r'type its name \(new home\)', 'new home')]
        r['look'] = d.run(
            'fresh',
            '--look',
            '--new-home',
            '--folder',
            home,
            answers={'new_repo': 'yes'},
            typed=asks,
            readonly=True,
            **OWNER,
        )
        found = re.search(r'to say yes you type its name: (.+)', r['look'].out)
        code = found.group(1).strip() if found else 'no code'
        r['yes'] = d.run(
            'fresh',
            '--yes',
            *the_plan(r['look']),
            '--new-home',
            '--folder',
            home,
            answers={'new_repo': 'yes'},
            typed=asks[1:]
            + [
                (r'To go on with this plan, type its name', code),
                (r"Run this project's own test commands", 'y'),
                (r'Write PROJECT-MOVED.txt', 'n'),
            ],
            **OWNER,
        )
        r['tests'] = d.shell('sh scripts/test.sh', cwd=home)

    def new_files(self):
        out = firstday.git(self.home, 'ls-files').split('\n')
        return [x for x in out if x]

    def test_the_yes_makes_the_new_home(self):
        r = self.r['yes']
        self.holds(r.code == 0 and 'The new folder is complete' in r.out, says(YES), self.tail(r, 600))

    def test_the_old_repository_is_untouched(self):
        d = self.day
        head = firstday.git(d.project, 'rev-parse', 'HEAD').strip()
        self.holds(head == self.old_head, 'the old repository is not touched', 'its head moved')
        status = firstday.git(d.project, 'status', '--porcelain')
        self.holds(
            not status.strip(), 'the old repository is not touched', 'git status of the old project: %s' % status
        )

    def test_the_old_folder_is_untouched(self):
        changed = firstday.changes(self.old_before, firstday.tree(self.day.project))
        self.holds(
            not any(changed),
            'Never touched: the old repository, its remotes, its deploy wiring',
            'added, removed, changed: %s' % [c[:5] for c in changed],
        )

    def test_the_new_home_holds_the_kept_files_and_they_build(self):
        have = set(self.new_files())
        gone = [n for n in self.kept if n not in have]
        self.holds(not gone, 'the new home holds a verified copy of the code', 'missing in the new home: %s' % gone)
        code, out = self.r['tests']
        self.holds(code == 0, 'the new home builds (its own checks pass)', out[-300:])

    def test_every_kept_file_finds_the_files_it_imports(self):
        import os

        have = set(self.new_files())
        broken = []
        for name in sorted(have):
            if name.endswith('.py'):
                for node in ast.walk(ast.parse(Path(self.home, name).read_text())):
                    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                        mine = os.path.join(os.path.dirname(name), node.module.replace('.', '/') + '.py')
                        if os.path.exists(os.path.join(self.day.project, mine)) and mine not in have:
                            broken.append('%s imports %s, which was left out' % (name, mine))
            if name.endswith('.ts'):
                for rel in re.findall(r"from '(\.[^']+)'", Path(self.home, name).read_text()):
                    target = os.path.normpath(os.path.join(os.path.dirname(name), rel)) + '.ts'
                    if target not in have:
                        broken.append('%s imports %s, which is not in the new home' % (name, target))
        self.holds(not broken, "every kept file's imports of other project files resolve", '; '.join(broken))

    def test_no_hosted_workflow_and_nothing_of_the_old_install_comes_along(self):
        have = self.new_files()
        hosted = [n for n in have if n.startswith('.github/workflows/')]
        self.holds(
            not hosted,
            'no hosted workflow comes along; an engineer adds what the new home needs',
            'came along: %s' % hosted,
        )
        old = [
            n
            for n in have
            if n.startswith(('.factory/', '.claude/', '.husky/', '.githooks/')) or n in ('CLAUDE.md', 'AGENTS.md')
        ]
        self.holds(not old, 'nothing of the old install comes along', 'came along: %s' % old)

    def test_each_path_left_out_has_a_reason_in_the_yes(self):
        out = self.r['yes'].out
        left = [
            x.strip()
            for x in out.split('What is left out of the copy of the one commit, and why')[1]
            .split('The old history is NOT carried')[0]
            .split('\n')
            if x.startswith('    ')
        ]
        reasons = lines(out, '  left out, ')
        self.holds(
            left and reasons,
            'each left-out path has a reason',
            'the yes lists %d paths under %d reasons' % (len(left), len(reasons)),
        )
        outside = [
            p
            for p in self.tracked
            if p and p not in set(self.new_files()) and p not in left and not p.startswith('.github/')
        ]
        self.holds(
            not outside, 'each left-out path has a reason', 'left out and not listed with a reason: %s' % outside[:5]
        )

    def test_the_look_gives_a_reason_for_each_path_and_the_yes_carries_out_that_plan(self):
        look = self.r['look'].out
        said = re.search(r'left out of the copy, (\d+) path', look)
        listed = [
            x.strip()
            for x in look.split('left out of the copy')[1].split('hosted workflows')[0].split('\n')
            if x.startswith('    ')
        ]
        did = [
            x.strip()
            for x in self.r['yes'].out.split('What is left out')[1].split('The old history')[0].split('\n')
            if x.startswith('    ')
        ]
        self.holds(
            sorted(listed) == sorted(did),
            says(YES) + ' (the yes carries out exactly the plan the last look printed)',
            'the look listed %d paths (%s), the yes left out %d: %s'
            % (len(listed), said and said.group(0), len(did), sorted(set(did) - set(listed))),
        )


if __name__ == '__main__':
    unittest.main()
