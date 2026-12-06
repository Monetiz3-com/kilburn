"""The walk of a half-built project that has an old process of its own (AD18): its own history and task ids, a
formatter check, an old settings file from an older kit, old skills, an instruction file that closes authoring, a label
already in use, an old merge queue and a person's open pull requests. It goes from install through set-up, adoption,
the plan, observing, the first task approved and waiting, the cut-over and the first task landed by the factory. Every
step is the real command or the real pass; nothing is written by hand, the project's own checks are run after every
step, and nothing the old process owns is written to. Each ruling of the wave has a removal case in
`tests/test_end_to_end.py`."""

import contextlib
import copy
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older
from reporting import pagerender
from test_plan import task, wave
from walk import Failed, Walk, check
from walk_owner import a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused

import fake  # noqa: F401  (puts scripts/ on the import path)
from helpers import repo_with_origin
from repo_helpers import Project, RepoGitHub, commit_all, git_, write
from sfk.common import FactoryError

FACTORY = Path(__file__).resolve().parent.parent / 'scripts' / 'factory.py'

CHECK = """#!/bin/sh
# the project's own checks: every document ends with one newline and holds no tab, then its tests
for f in $(find docs -name '*.md'); do
  [ -n "$(tail -c1 "$f")" ] && { echo "format: $f has no final newline"; exit 1; }
  grep -q "$(printf '\\t')" "$f" && { echo "format: $f holds a tab"; exit 1; }
done
sh scripts/test.sh
"""
FORMAT = """#!/bin/sh
# the project's formatter: a final newline, no tabs
for f in "$@"; do
  case "$f" in *.md|*.json)
    [ -n "$(tail -c1 "$f")" ] && echo >> "$f"
    tab=$(printf '\\t')
    sed "s/$tab/  /g" "$f" > "$f.new" && mv "$f.new" "$f";;
  esac
done
"""
QUEUE = """name: merge-queue
on:
  pull_request:
    types: [labeled]
jobs:
  land:
    if: contains(github.event.pull_request.labels.*.name, 'ready-to-land')
    runs-on: ubuntu-latest
    steps:
      - run: echo land
"""
CI = """name: ci
on: [pull_request]
jobs:
  checks:
    runs-on: ubuntu-latest
    steps:
      - run: sh scripts/check.sh
"""
OLD_SKILL = '---\nname: factory-flow-build\ndescription: the build step\nfactory-kit-version: 0.0.1\n---\nOld.\n'
OLD_SETTINGS = {'repo': 'acme/widgets', 'local_origin': True, 'max_failures': 3, 'gate_profile': 'python-pytest'}
RULES_TEXT = '# Our rules\nAuthoring is closed: do not add files here.\n'


def project_files():
    return {
        'README.md': '# Widgets\n\nWidgets is a command line tool that turns rows into reports for people.\n',
        'CLAUDE.md': RULES_TEXT,
        'package.json': json.dumps({'scripts': {'test': 'sh scripts/test.sh'}}) + '\n',
        'scripts/check.sh': CHECK,
        'scripts/format.sh': FORMAT,
        'scripts/test.sh': 'test -f docs/status.md\n',
        'docs/status.md': 'Status: about half built. PRJ-12 is done; PRJ-14 is open.\n',
        'docs/frozen/decisions.md': 'Decided: PRJ-3 stays as it is.\n',
        '.github/workflows/ci.yml': CI,
        '.github/workflows/merge-queue.yml': QUEUE,
        '.factory/config.json': json.dumps(older.stamp(OLD_SETTINGS)),  # an older kit's file
        '.claude/skills/factory-flow-build/SKILL.md': OLD_SKILL,
    }


class AsBuilder:
    """The job's GitHub seen as the builder account, which is the one that opens the settings pull requests."""

    def __init__(self, inner):
        self.inner = inner

    def login(self):
        return 'bot-build'

    def __getattr__(self, name):
        return getattr(self.inner, name)


class OriginGitHub(RepoGitHub):
    """The in-memory GitHub where a branch made through the contents calls (as set-up makes its pull request) is a real
    branch on the local origin, so the merge job can grade and land it."""

    @property
    def number(self):  # one count of pull requests for every account's view of this GitHub (a copy shares the list)
        return self._count[0]

    @number.setter
    def number(self, value):
        self._count[0] = value

    @property
    def protected(self):  # the branch protection is GitHub's, one for every account's view of it
        return self._shared['protected']

    @protected.setter
    def protected(self, value):
        self._shared['protected'] = value

    def __init__(self, root):
        self._count = [0]
        self._shared = {'protected': True}
        super().__init__(root)
        self.scratch = Path(tempfile.mkdtemp()) / 'github'
        subprocess.run(['git', 'clone', '-q', self.origin_url, str(self.scratch)], check=True, capture_output=True)
        git_(self.scratch, 'config', 'user.email', 'builder@users.noreply.github.com')
        git_(self.scratch, 'config', 'user.name', 'builder')

    def _fresh(self):
        git_(self.scratch, 'fetch', '-q', 'origin')

    def file_on(self, branch, path, bom=False):
        self._fresh()
        r = subprocess.run(
            ['git', '-C', str(self.scratch), 'show', 'origin/%s:%s' % (branch, path)], capture_output=True, text=True
        )
        return (r.stdout, 'blob') if r.returncode == 0 else (None, None)

    def branch_sha(self, name):
        self._fresh()
        r = subprocess.run(
            ['git', '-C', str(self.scratch), 'rev-parse', '-q', '--verify', 'origin/' + name],
            capture_output=True,
            text=True,
        )
        return r.stdout.strip() or None

    def create_branch(self, name, sha):
        git_(self.scratch, 'push', '-q', 'origin', '%s:refs/heads/%s' % (sha, name))

    def put_file(self, branch, path, text, message, sha=None):
        self._fresh()
        git_(self.scratch, 'checkout', '-q', '-f', '-B', 'work', 'origin/' + branch)
        write(self.scratch, {path: text})
        git_(self.scratch, 'add', '-A')
        if not subprocess.run(['git', '-C', str(self.scratch), 'diff', '--cached', '--quiet']).returncode:
            return  # the file is already as asked
        git_(self.scratch, 'commit', '-q', '-m', message)
        git_(self.scratch, 'push', '-q', 'origin', 'HEAD:refs/heads/' + branch)


def project_checks(root, ref=None):
    """Run the project's own checks on a checkout of `ref` (the working copy when none): (green, what they said)."""
    work = Path(root)
    if ref:
        work = Path(tempfile.mkdtemp()) / 'tree'
        origin = git_(
            root, 'remote', 'get-url', 'origin'
        )  # what GitHub holds: a branch or a head, whatever the checkout has
        subprocess.run(['git', 'clone', '-q', origin, str(work)], check=True, capture_output=True)
        git_(work, 'checkout', '-q', ref)
    r = subprocess.run(['sh', 'scripts/check.sh'], cwd=str(work), capture_output=True, text=True)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def old_ci(job, root, pr):
    """The old CI on a pull request: it runs the project's own checks on the head and reports `checks`."""
    green, said = project_checks(root, pr['head']['sha'])
    job.post_status(pr['head']['sha'], 'checks', 'success' if green else 'failure', said[:100] or 'passed')
    return green


class Fixture:
    """The old project on a local origin, with its history and its pull requests."""

    def __init__(self, files=None):
        self.files = files or project_files()  # a walk of another kind of project brings its own
        self.tmp, self.root = repo_with_origin()
        git_(self.root, 'config', 'user.email', 'dev@users.noreply.github.com')
        git_(self.root, 'config', 'user.name', 'dev')
        (self.root / 'app.py').unlink()
        write(self.root, self.files)
        for n in (3, 12):  # its own history, in its own ids
            write(self.root, {'docs/log-%d.md' % n: 'PRJ-%d done.\n' % n})
            git_(self.root, 'add', '-A')
            git_(self.root, 'commit', '-q', '-m', 'PRJ-%d: done' % n)
        write(self.root, {'docs/log-9.md': 'PRJ-9 done by the old agent.\n'})
        git_(self.root, 'add', '-A')
        subprocess.run(  # an old agent of the old process committed too
            [
                'git',
                '-C',
                str(self.root),
                'commit',
                '-q',
                '--author',
                'old-agent[bot] <bot@users.noreply.github.com>',
                '-m',
                'PRJ-9',
            ],
            check=True,
            capture_output=True,
        )
        git_(self.root, 'push', '-q', 'origin', 'main')
        self.job = OriginGitHub(self.root)
        self.job.protected = {  # the old process's own protection: its CI check, and its queue lands what is labelled
            'required_status_checks': {'strict': False, 'contexts': ['checks']},
            'required_pull_request_reviews': None,
            'enforce_admins': {'enabled': False},
        }
        self.job.add_issue(2, 'An old issue that already carries the label.', labels=('factory',), title='Old')
        self.theirs = self.job.open_pr(5, author='old-process-bot')
        self.theirs['head']['ref'] = 'feature/old-work'
        self.job.comments_.setdefault(self.theirs['number'], [])


ANSWERS = {  # what the owner types: only what set-up cannot find in the project (the rest it finds)
    'repo': 'acme/widgets',
    'repo_same': 'y',  # the owner's yes that the remote is the project's address
    'project': 'existing',
    'chat_family': 'codex',  # the chat is the other tool: the plan's check is run by the builder's family
    'builder_model': 'claude',
    'reviewer_model': 'gpt',
    'builder': 'bot-build',
    'reviewer': 'bot-review',
    'reviewer2': 'bot-review2',
    'runner': 'olive',  # the owner's own GitHub login is also the account the runner acts as (ruling one)
    'merger': 'bot-merge',
    'logins_in': 'config',
    'parallel': '2',
    'spec_review': 'always',
    'owners': 'owner-signin',  # who signs in to approve: a name the approval page knows, not a GitHub login
    'id_pattern': 'PRJ-[0-9]+',  # how the project's own ids look
    'old_agent_accounts': 'old-agent[bot]',  # found in the history, and confirmed here by a key of its own
    'mode': 'practice',  # a project with history is given no default
    'project_required_checks': '-',  # the old process's checks are not the project's: the cut-over waits for them to go
    'write': 'y',
    'doctor': 'n',
}


PRD_LINE = '- PRJ-14: a user can export a report as CSV'
REQUIREMENT_TEXT = (
    '# Requirement\n\nUsers can export a report.\n\n## Goal contract\n- Prohibited outcome: a report that drops a row\n'
    '- Environment: a laptop\n- Final observer: the owner\n'
    '- Deciding observation: every row of the report is in the file\n\n'
    '## Decisions made\n- CSV only.\n\n## Open questions\nNone.\n'
)


class OldProject(Project):
    """The project's helpers (main commits, configuration as main holds it, what has landed) on the fixture."""

    def __init__(self, fx):
        self.tmp, self.root, self.gh = fx.tmp, fx.root, fx.job


class HalfBuilt(Walk):
    """The half-built project, from install to the first task landed by the factory. It borrows the new project's
    machinery (the runner and the machine passes, the scripted agents, the owner's press) and none of its settings:
    the settings are the ones set-up wrote and adopt proposed, as main holds them."""

    def fixture(self):
        return Fixture()

    def __init__(self):
        self.fx = self.fixture()
        self.tmp = self.fx.tmp
        self.p, self.job, self.root = OldProject(self.fx), self.fx.job, self.fx.root
        self.theirs = self.fx.theirs
        self.gh = copy.copy(self.job)
        self.gh.me = 'olive'
        self.builder_gh = AsBuilder(self.job)
        self.owner = 'owner-signin'
        self.runner_root = self.tmp / 'runner-computer'
        git_(self.tmp, 'clone', '-q', self.job.origin_url, str(self.runner_root))
        self.keys = self.make_keys()
        self.home = Path(tempfile.mkdtemp())
        self.rules, self.said = {}, []
        self.agents = None
        self.runs, self.prompts, self.builds, self.specs = [], [], {}, {}
        self.card = self.stuck = self.urgent = self.other = 0
        self.page_ready = False
        self.page_issue = 0  # the number set-up gave the page

    # --- the machinery of this walk

    @property
    def cfg(self):
        return self.p.cfg()

    def landed(self):
        """What counts as landed here: the `Task:` lines of main and every change of the factory GitHub shows merged."""
        from adoption import adopt

        git_(self.root, 'fetch', '-q', 'origin')
        return adopt.landed(self.gh, self.cfg, self.root, 'origin/main')

    def store_dir(self):
        return self.root / self.rules['approval_store']

    def cycle(self):
        """One pass of the runner and the machine, with the old CI running the project's own checks on each new head."""
        for pr in self.job.open_prs():
            if pr['number'] != self.theirs['number'] and not self.job.status_of(pr['head']['sha'], 'checks'):
                old_ci(self.job, self.root, pr)
        return super().cycle()

    def spec_files(self, n, file):
        """This project's tests are Python: the card's acceptance test fails until its file exists."""
        manifest = {
            'id': str(n),
            'parent': '',
            'kind': 'behaviour',
            'paths': [file],
            'accept': 'python3 -m pytest -q tests/acceptance/%d/test_it.py' % n,
            'risk': [],
            'depends': [],
        }
        wave = re.search(r'^Wave task: (\S+)', self.job.issue(n).get('body') or '', re.M)  # a card the queue opened
        if wave:
            manifest['wave_task'] = wave.group(1)
        test = (
            'import pathlib\nimport unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n'
            '        self.assertGreater(pathlib.Path(%r).stat().st_size, 0)\n' % file
        )
        return {
            'docs/tasks/%d/task.json' % n: json.dumps(manifest) + '\n',
            'docs/tasks/%d/contract.md' % n: '# %d\n\n%s exists.\n' % (n, file),
            'tests/acceptance/%d/test_it.py' % n: test,
        }

    def spec_writer(self, text, cwd):
        n = int(re.search(r'task/(\d+)\.s', text).group(1))
        return self.agents._commit_push_open(text, cwd, self.spec_files(n, self.work[n]))

    def builder(self, text, cwd):
        n = int(re.search(r'task/(\d+)', text).group(1))
        self.agents._commit_push_open(text, cwd, {self.work[n]: 'rows\n'})

    def settle(self):
        """After every step: the project's own checks are green in the owner's copy and on main, and nothing the old
        process owns has been written to; once there is a page it is read too."""
        self.the_projects_own_checks_are_green(' after the step')
        green, said = project_checks(self.root, 'main')
        check(green, "the project's own checks are red on main: %s" % said[:200])
        self.the_old_process_is_untouched()
        if self.page_ready:
            super().settle()

    def the_old_process_is_untouched(self):
        theirs = self.job.pr(self.theirs['number'])
        check(self.job.statuses(theirs['head']['sha']) == [], 'the factory wrote a status on the old pull request')
        check(not self.job.comments(theirs['number']), 'the factory commented on the old pull request')
        check(not self.job.reviews(theirs['number']), 'the factory reviewed the old pull request')
        check(theirs['state'] == 'open', 'the old pull request was closed')
        for path in (
            '.github/workflows/ci.yml',
            '.github/workflows/merge-queue.yml',
            'CLAUDE.md',
            'docs/frozen/decisions.md',
        ):
            if path not in self.fx.files:
                continue  # a project with no old queue has no such file
            check(self.show('main', path) == self.fx.files[path], 'the old process file %s was changed' % path)

    def refresh(self):
        """The owner's working copy and the runner's clone follow main; the settings are main's."""
        git_(self.root, 'fetch', '-q', 'origin')
        git_(self.root, 'checkout', '-q', '-f', 'main')
        git_(self.root, 'reset', '-q', '--hard', 'origin/main')
        git_(self.runner_root, 'fetch', '-q', 'origin')
        git_(self.runner_root, 'reset', '-q', '--hard', 'origin/main')
        self.rules = dict(self.p.cfg())
        self.page_issue = self.rules.get('page_issue') or 0

    def the_projects_own_checks_are_green(self, where=''):
        green, said = project_checks(self.root)
        check(green, "the project's own checks are red%s: %s" % (where, said[:200]))

    def the_old_ci_and_the_owner_merge(self, pr):
        """The owner merges a pull request the way set-up says (`merge it yourself`): the old CI runs the project's own
        checks on the head first, and a red one stops the merge."""
        green = old_ci(self.job, self.root, pr)
        check(green, "the project's own checks are red on the pull request #%d" % pr['number'])
        message = pr.get('body') or ''  # GitHub's own message: the pull request's text
        try:
            self.job.merge_pr(pr['number'], pr['head']['sha'], pr['title'], message)
        except FactoryError as e:  # GitHub refuses it: the step says so
            raise Failed('GitHub refused the merge of #%d: %s' % (pr['number'], e)) from None
        self.refresh()
        self.the_projects_own_checks_are_green(' after #%d landed' % pr['number'])
        green, said = project_checks(self.root, 'main')
        check(green, "the project's own checks are red on main: %s" % said[:200])

    # --- the steps

    def install_leaves_the_instruction_file_the_old_skills_and_the_checks_alone(self):
        env = dict(os.environ, HOME=str(self.home), FACTORY_ROOT=str(self.root))
        env.pop('CODEX_HOME', None)
        r = subprocess.run(
            [sys.executable, str(FACTORY), 'install', '--tool', 'claude-code', '--before-set-up'],
            cwd=self.root,
            env=env,
            capture_output=True,
            text=True,
        )
        check(r.returncode == 0, 'install refused: %s' % (r.stdout + r.stderr)[-200:])
        check((self.root / 'CLAUDE.md').read_text() == RULES_TEXT, "install changed the project's instruction file")
        old = (self.root / '.claude/skills/factory-flow-build/SKILL.md').read_text()
        check(old == OLD_SKILL, "install changed the project's own skill folder")
        check(git_(self.root, 'status', '--short') == '', 'install left files in the working copy')
        self.the_projects_own_checks_are_green(' after install')

    def set_up_asks_only_what_it_cannot_find_and_opens_one_settings_pull_request(self):
        from _paths import REAL_CLEAN

        from onboarding import wizard

        asked = []
        answers = dict(ANSWERS, format_cmd='sh %s/scripts/format.sh' % self.root, approval_public_key=str(self.keys[1]))
        with (
            mock.patch.object(wizard, 'clean_working_copy', REAL_CLEAN),
            mock.patch.dict(os.environ, {'HOME': str(self.home)}),
        ):
            code = wizard.run(
                self.root, out=asked.append, answers=answers, env={}, prove=lambda *a: [], gh=(self.job, self.job)
            )
        self.said = asked
        check(code == 0, 'set-up refused its answers: %s' % ' '.join(asked)[-200:])
        text = '\n'.join(asked)
        check('ready-to-land' in text, 'set-up did not show the old queue it found')
        found = [p for p in self.job.prs if p['head']['ref'] == 'factory/setup']
        check(len(found) == 1, 'set-up did not open one settings pull request')
        self.setup_pr = found[0]
        cfg = json.loads(self.show(self.setup_pr['head']['sha'], '.factory/config.json'))
        check(cfg['test_cmd'] == 'npm test', 'the test command was not found in the project: %r' % cfg.get('test_cmd'))
        check(cfg.get('old_queue_label') == 'ready-to-land', 'the old queue label was not found')
        check(cfg.get('lander') == 'old', 'set-up did not write that the old process lands: %r' % cfg.get('lander'))
        check(
            git_(self.root, 'status', '--short') == '', 'set-up left files in the working copy its pull request brings'
        )
        self.the_projects_own_checks_are_green(' after set-up')
        green, said = project_checks(self.root, self.setup_pr['head']['sha'])
        check(green, "the project's own checks are red on the settings pull request: %s" % said[:200])

    def the_owner_merges_the_settings_pull_request_and_main_stays_green(self):
        self.the_old_ci_and_the_owner_merge(self.setup_pr)
        check(self.rules.get('lander') == 'old', 'the settings on main do not say the old process lands')

    def adopt_writes_the_project_facts_and_proposes_what_it_measured_through_a_pull_request(self):
        from adoption import adopt

        said = []
        before = len(self.job.prs)
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            facts = adopt.run(self.root, self.cfg, self.job, out=said.append, builder=self.builder_gh)
        text = '\n'.join(said)
        check(
            'edit' not in text.lower() or 'edit the settings' not in text.lower(), 'adopt asks for an edit: %s' % text
        )
        mine = [x for x in facts['open_pull_requests'] if x['ours']]
        check(len(facts['open_pull_requests']) == 1 and not mine, 'the old pull request is not listed as not ours')
        check('1 not ours' in text, 'adopt does not say what it leaves alone')
        found = [p for p in self.job.prs[before:] if p['head']['ref'].startswith('factory/')]
        check(len(found) == 1, 'adopt did not propose what it measured in one pull request: %s' % text[-300:])
        self.adopt_pr = found[0]
        check(self.job.statuses(self.theirs['head']['sha']) == [], 'adopt wrote on the old process pull request')
        self.the_projects_own_checks_are_green(' after adopt')

    def the_owner_merges_the_adoption_settings_and_main_stays_green(self):
        self.the_old_ci_and_the_owner_merge(self.adopt_pr)

    def the_owner_writes_the_plan_and_the_plan_check_is_clean(self):
        import re

        prd = self.show('main', 'docs/program/PRD.md')
        prd = prd.replace('- R-1: <describe what the user gets, in a sentence a test can decide>', PRD_LINE)
        for hint, text in (
            (
                '<describe the parts, the data and where it runs, in a few lines>',
                'A command line tool that reads rows.',
            ),
            (
                '<name each outside service the product depends on and what it is for; write None. when there are none>',  # noqa: E501
                'None.',
            ),
            (
                '<what the owner pays each month to run the product, one line each; write None. when there is none>',
                'None.',
            ),
            (
                '<each thing only the owner can do, and by when: `- what: by <date>`; write None. when there is none>',
                'None.',
            ),
            ('- TBD: <name each open question; write None. when there are none>', 'None.'),
        ):
            prd = prd.replace(hint, text)
        prd = re.sub(r'Requirements no task serves yet.*?\n', 'None.\n', prd, count=1)
        write(
            self.root,
            {
                'docs/program/PRD.md': prd,
                'docs/plan/requirement.md': REQUIREMENT_TEXT,
                'docs/plan/wave-1.json': wave(
                    [task('PRJ-14', ['PRJ-14'], paths=['src/export.txt'], creates=['src/export.txt'])], reqs=('PRJ-14',)
                ),
            },
        )
        import contextlib
        import io

        import factory

        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_ROOT': str(self.root)}):
            with contextlib.redirect_stdout(io.StringIO()) as said:  # the real command: it reads the project's ids
                code = factory.main(['plan', 'check'])
            check(code == 0, 'the plan does not check clean: %s' % said.getvalue()[-300:])

    def plan_open_makes_one_pull_request_and_touches_no_document_of_the_project(self):
        from sfk import plan

        self.owner_says_the_names_are_not_private(self.cfg, self.root)  # the real question, the owner signs the yes
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            card, number = plan.open_change(
                self.root, self.cfg, self.gh, 'plan', out=lambda *_: None
            )  # the runner's account opens it
        self.plan_card, self.plan_pr = card, self.job.pr(number)
        changed = git_(self.root, 'diff', '--name-only', 'main', self.plan_pr['head']['sha']).split()
        check(
            all(f.startswith(('docs/plan/', 'docs/program/')) for f in changed),
            'the plan pull request touches a document of the project: %s' % changed,
        )
        green, said = project_checks(self.root, self.plan_pr['head']['sha'])
        check(green, "the project's own checks are red on the plan pull request: %s" % said[:200])

    def the_plan_checker_reads_it_and_the_owner_approves_it_on_the_page(self):
        card = self.plan_card
        self.scripted()
        self.card = card  # the runner works the plan card from here
        branch, head = 'task/%d.p' % card, self.plan_pr['head']['sha']
        self.until('the plan checker did not read the plan', lambda: self.ran('plan_checker', branch))
        self.page_ready = True
        self.until('the page did not offer the plan', lambda: self.page_has(version=head))
        check('%d.p' % card not in self.landed(), 'the plan landed without the owner')
        self.record(self.offer('the plan', version=head), 'approve', '2030-01-01T09:30:00Z')

    def the_factory_lands_the_plan_while_the_old_process_lands_everything_else(self):
        card = self.plan_card
        self.until('the plan did not land', lambda: '%d.p' % card in self.landed())
        self.refresh()
        self.the_projects_own_checks_are_green(' after the plan landed')

    def the_plan_is_on_main(self):
        """What the owner does when the factory has not landed its own plan: merge it as the settings were merged."""
        if '%d.p' % self.plan_card not in self.landed():
            self.the_old_ci_and_the_owner_merge(self.job.pr(self.plan_pr['number']))
        check('%d.p' % self.plan_card in self.landed(), 'the plan is not on main')
        check(self.rules.get('lander') == 'old', 'the settings on main changed under the plan')

    def the_queue_opens_the_card_for_the_projects_first_task(self):
        from sfk import queue

        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            queue.run(self.root, self.runner_cfg(), self.gh, out=lambda *_: None)
        cards = self.queue_cards()
        check(sorted(cards) == ['wave-1/PRJ-14'], 'the queue opened %s, not the one task of the plan' % sorted(cards))
        self.card = cards['wave-1/PRJ-14']
        self.work = {self.card: 'src/export.txt'}
        self.scripted()
        self.cycle()
        line = [c for c in self.page_data()['cards'] if c['n'] == self.card]
        check(line and line[0].get('plan_id') == 'PRJ-14', "the page does not show the project's own id: %s" % line)

    def the_spec_is_written_checked_and_observed_beside_the_old_process(self):
        branch = 'task/%d.s' % self.card
        self.until('the spec writer did not run', lambda: self.ran('spec_writer', branch))
        self.until(
            'the spec was not checked and reviewed',
            lambda: self.ran('spec_checker', branch) and self.ran('spec_reviewer', branch),
        )
        pr = self.job.prs_for_branch(branch)[-1]
        self.spec_pr = pr
        self.until('the spec was not observed', lambda: bool(self.job.status_of(pr['head']['sha'], 'factory/observe')))
        check(self.job.statuses(self.theirs['head']['sha']) == [], 'the factory wrote on the old process pull request')
        check(not self.job.comments(self.theirs['number']), 'the factory commented on the old process pull request')

    def the_owner_merges_the_spec_through_the_old_process(self):
        self.the_old_ci_and_the_owner_merge(self.job.pr(self.spec_pr['number']))
        check('%d.s' % self.card in self.landed(), 'the spec is not counted as landed')

    def the_build_is_built_gated_and_checked(self):
        branch = 'task/%d' % self.card
        self.until('the builder did not run', lambda: self.ran('builder', branch))
        self.until('the build was not checked', lambda: self.ran('build_checker', branch))

    def the_cut_over_starts_and_stops_at_the_step_the_owner_must_do(self):
        from unittest import mock

        from adoption import cutover

        said = []
        done = 0
        for kind in ('label', 'workflow', 'agents'):  # this project names none: the owner says so, typed
            heard = io.StringIO()  # its answer is the owner's, not the demo's: kept out of the demo's own lines
            with mock.patch('sys.stdin.isatty', return_value=True), contextlib.redirect_stdout(heard):
                cutover.say_none(self.gh, self.cfg, self.root, kind, ask=lambda q, k=kind: 'there is no old ' + k)
            check('the old process has no ' + kind in heard.getvalue(), 'the typed none was not recorded: ' + kind)
        for _ in range(len(cutover.STEPS)):
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if now == done:
                break
            done = now
        check(0 < done < len(cutover.STEPS), 'the cut-over did not start and stop part of the way: %d done' % done)
        check(cutover.in_progress(self.gh, self.cfg, self.root), 'the cut-over is not under way')
        waits = any('is not true yet' in x for x in said[-2:])  # the last step may add the settings change it opened
        check(waits, 'the cut-over does not say what it waits for: %s' % said[-2:])

    def the_owner_approves_the_build_on_the_page(self):
        pr = self.build_of(self.card)
        self.until('the page did not offer the build', lambda: self.page_has(version=pr['head']['sha']))
        self.record(self.offer('the build', version=pr['head']['sha']), 'approve', '2030-01-01T10:00:00Z')

    def the_approved_change_is_held_and_handed_to_nobody_while_the_old_process_lands(self):
        for _ in range(4):
            self.cycle()
        pr = self.build_of(self.card)
        check(str(self.card) not in self.landed(), 'the factory landed a change while the old process lands')
        check(self.job.pr(pr['number']).get('state') == 'open', 'the factory merged the build while the old lands')
        check(('label', pr['number'], ('ready-to-land',)) not in self.job.log, 'the factory handed it to the old queue')

    def the_page_says_the_approved_change_lands_after_the_cut_over(self):
        def said():
            return ' '.join(str(x) for x in self.page_data().get('notes') or []).lower()

        self.until('the page does not say it lands after the cut-over', lambda: 'lands after the cut-over' in said())
        # one state, shown once: approved and waiting for the cut-over; the approval can be taken back
        pr = self.build_of(self.card)
        offer = self.offer('the approved build', version=pr['head']['sha'])
        check(offer['values'] == ['hold'], 'the page still offers %s for a build the owner approved' % offer['values'])
        check(offer['labels'] == {'hold': 'Take my approval back'}, 'the one action left is not named as that')
        check('You approved this exact version' in offer['sentence'], 'the page does not say it is approved')
        row = next(c for c in self.page_data()['cards'] if c['n'] == self.card)
        check('and by the owner' in row['blocker'], 'the card does not say the owner approved: %s' % row['blocker'])
        check('needs an owner to approve' not in row['blocker'], 'the card asks again: %s' % row['blocker'])
        # the same, when the machine posted no status for it (nothing hands it over): the owner's own record is enough
        sha = pr['head']['sha']
        kept = [x for x in self.job.statuses_.get(sha, []) if x['context'] == 'factory/merge']
        self.job.statuses_[sha] = [x for x in self.job.statuses_.get(sha, []) if x['context'] != 'factory/merge']
        site = self.tmp / 'site-no-status'
        pagerender.write_files(self.p.root, self.p.cfg(), self.job, site, readings={'failing': [], 'ok': True})
        fresh = json.loads((site / 'page.json').read_text())
        bare = next(w for w in fresh['waiting'] if w['version'] == sha)
        words = next(c for c in fresh['cards'] if c['n'] == self.card)['blocker']  # the card, read the same way
        check('and by the owner' in words, 'with no status the card does not say the owner approved: %s' % words)
        check('needs an owner to approve' not in words, 'with no status the card asks again: %s' % words)
        check(bare['values'] == ['hold'], 'with no status the page offers %s for an approved build' % bare['values'])
        check('You approved this exact version' in bare['sentence'], 'with no status it does not say it is approved')
        self.job.statuses_[sha] = kept + self.job.statuses_[sha]
        try:
            self.signed_press(offer | {'values': ['approve', 'hold']}, 'approve', '2030-01-01T10:05:00Z')
        except Failed:
            pass
        else:
            check(False, 'a press of approve on an already approved version was accepted')

    def with_the_hand_over_switched_on_nothing_is_handed_over_while_the_cut_over_is_under_way(self):
        """The owner turns the hand-over on and stops only observing, in the settings (merged the way set-up says); the
        cut-over is under way and the old queue is frozen, so the approved change is held with its reason, not labelled
        for the old queue."""
        settings = json.loads(self.show('main', '.factory/config.json'))
        write(
            self.root,
            {
                '.factory/config.json': json.dumps(
                    dict(settings, old_queue_handover=True, adoption='enforce'), indent=2
                )
                + '\n'
            },
        )
        commit_all(self.root, 'The owner turns the hand-over on')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.refresh()
        for _ in range(4):
            self.cycle()
        pr = self.build_of(self.card)
        check(
            ('label', pr['number'], ('ready-to-land',)) not in self.job.log, 'the change was handed to a frozen queue'
        )
        mark = self.job.status_of(pr['head']['sha'], 'factory/merge') or {}
        check(
            (mark.get('description') or '').startswith('held: '), 'the change is not held: %s' % mark.get('description')
        )

    def the_owner_takes_the_old_checks_out_of_the_protection_and_the_cut_over_goes_on(self):
        """A setting on GitHub, not a file: the old required check is removed, and the cut-over moves on."""
        from adoption import cutover

        before = len(cutover.load(self.gh, self.cfg, self.root)['done'])
        self.job.protected = dict(self.job.protection('main'), required_status_checks={'strict': False, 'contexts': []})
        said = []
        done = before
        for _ in range(len(cutover.STEPS)):
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if now == done:
                break
            done = now
        check(done > before, 'the cut-over did not go on after the old checks left the protection: %s' % said[-1:])

    def the_cut_over_opens_the_settings_change_that_makes_the_factory_the_lander(self):
        from adoption import cutover

        said = []
        done = len(cutover.load(self.gh, self.cfg, self.root)['done'])
        for _ in range(len(cutover.STEPS) + 2):
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if now == done:
                break
            done = now
        found = [p for p in self.job.prs if p['head']['ref'].startswith('factory/setup') and p['state'] == 'open']
        check(len(found) == 1, 'the cut-over did not open the settings pull request at its last step: %s' % said[-2:])
        self.cutover_pr = found[0]
        cfg = json.loads(self.show(self.cutover_pr['head']['sha'], '.factory/config.json'))
        check((cfg['lander'], cfg['adoption']) == ('factory', 'enforce'), 'the change does not make the factory lander')
        self.the_projects_own_checks_are_green(' after the cut-over opened its change')

    def a_hand_edit_of_the_lander_alone_does_not_end_the_cut_over(self):
        """The owner sets only `lander: factory` by hand, with the factory still only observing: the cut-over does not
        count its lander step as done, and says adoption is the one thing left. The edit is put back after."""
        from adoption import cutover

        settings = json.loads(self.show('main', '.factory/config.json'))
        steps = len(cutover.STEPS)
        for lander, adoption in (('factory', 'observe'), (settings['lander'], settings['adoption'])):
            write(
                self.root,
                {'.factory/config.json': json.dumps(dict(settings, lander=lander, adoption=adoption), indent=2) + '\n'},
            )
            commit_all(self.root, 'The owner edits the lander by hand' if lander == 'factory' else 'Put back')
            git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
            self.refresh()
            said = []
            done = len(cutover.load(self.gh, self.cfg, self.root)['done'])
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if lander == 'factory':
                check(now < steps and now <= done, 'the cut-over counted the lander step with adoption still observe')
                check(
                    'adoption' in ' '.join(said), 'the cut-over does not say adoption is what is left: %s' % said[-2:]
                )

    def the_owner_merges_the_settings_change_the_cut_over_opened(self):
        from adoption import cutover

        self.the_old_ci_and_the_owner_merge(self.cutover_pr)
        said = []
        done = len(cutover.load(self.gh, self.cfg, self.root)['done'])
        for _ in range(len(cutover.STEPS)):
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if now == done:
                break
            done = now
        check(
            len(cutover.load(self.gh, self.cfg, self.root)['done']) < len(cutover.STEPS),
            'the cut-over ended while main is not protected',
        )
        check(
            'the factory is the lander' in ' '.join(said),
            'the cut-over did not see the factory as lander: %s' % said[-1:],
        )
        self.the_projects_own_checks_are_green(' after the factory became the lander')

    def the_owner_protects_main_with_the_command_and_the_cut_over_ends(self):
        from adoption import cutover
        from onboarding import setup

        said = []
        try:
            setup.protect(self.cfg, True, out=said.append, gh=self.job, root=self.root)
        except (
            FactoryError
        ) as e:  # main had rules of its own: the owner reads what would change, then says to keep them
            check('--replace-existing' in str(e), 'protect refused for another reason: %s' % e)
            setup.protect(self.cfg, True, out=said.append, gh=self.job, root=self.root, replace=True)
        check(self.job.protection('main').get('required_status_checks'), 'protect did not protect main: %s' % said[-1:])
        check(self.gh.protection('main') == self.job.protection('main'), 'the two views of GitHub disagree on main')
        done = len(cutover.load(self.gh, self.cfg, self.root)['done'])
        for _ in range(len(cutover.STEPS) + 2):
            now = cutover.run(self.gh, self.cfg, self.root, out=said.append, builder=self.builder_gh)
            if now == done and now < len(cutover.STEPS):
                break
            done = now
        check(done == len(cutover.STEPS), 'the cut-over stopped at step %d: %s' % (done + 1, ' | '.join(said[-2:])))

    def the_owner_approves_the_settings_change_the_cut_over_opened_and_the_factory_lands_it(self):
        """With the cut-over over, the kit opens the change that clears the old settings. Main is protected as the
        factory needs it, so nobody merges it: it is an item on the page and the machine lands it on the owner's
        record."""
        from adoption import cutover

        cutover.run(self.gh, self.cfg, self.root, out=lambda *_: None, builder=self.builder_gh)
        found = [p for p in self.job.prs if p['head']['ref'].startswith('factory/setup') and p['state'] == 'open']
        check(len(found) == 1, 'the finished cut-over did not open the change that clears the old settings')
        pr = found[0]
        self.until('the page did not offer the settings change', lambda: self.page_has(version=pr['head']['sha']))
        self.record(self.offer('the settings change', version=pr['head']['sha']), 'approve', '2030-01-02T10:00:00Z')
        self.until('the factory did not land it', lambda: any(m[0] == pr['number'] for m in self.job.merges))
        self.refresh()
        settings = json.loads(self.show('main', '.factory/config.json'))
        check(not settings.get('old_queue_label'), 'the old settings are still on main: %s' % settings)

    def the_factory_lands_the_approved_change_and_the_projects_checks_stay_green(self):
        for _ in range(8):
            self.cycle()
            if str(self.card) in self.landed():
                break
        self.refresh()
        check(str(self.card) in self.landed(), 'the factory did not land the approved change after the cut-over')
        check(
            any(m[0] == self.build_of(self.card)['number'] for m in self.job.merges),
            'the change was not merged by the factory',
        )
        self.the_projects_own_checks_are_green(' after the factory landed the first task')
        green, said = project_checks(self.root, 'main')
        check(green, "the project's own checks are red on main: %s" % said[:200])
        check(self.job.statuses(self.theirs['head']['sha']) == [], 'the factory wrote on the old process pull request')

    def show(self, ref, path):
        r = subprocess.run(['git', '-C', str(self.root), 'show', '%s:%s' % (ref, path)], capture_output=True, text=True)
        return r.stdout

    STEPS = [
        (install_leaves_the_instruction_file_the_old_skills_and_the_checks_alone, ''),
        (set_up_asks_only_what_it_cannot_find_and_opens_one_settings_pull_request, ''),
        (the_owner_merges_the_settings_pull_request_and_main_stays_green, ''),
        (adopt_writes_the_project_facts_and_proposes_what_it_measured_through_a_pull_request, ''),
        (the_owner_merges_the_adoption_settings_and_main_stays_green, ''),
        (the_owner_writes_the_plan_and_the_plan_check_is_clean, ''),
        (plan_open_makes_one_pull_request_and_touches_no_document_of_the_project, ''),
        (the_plan_checker_reads_it_and_the_owner_approves_it_on_the_page, ''),
        (the_factory_lands_the_plan_while_the_old_process_lands_everything_else, ''),
        (the_plan_is_on_main, ''),
        (the_queue_opens_the_card_for_the_projects_first_task, ''),
        (the_spec_is_written_checked_and_observed_beside_the_old_process, ''),
        (the_owner_merges_the_spec_through_the_old_process, ''),
        (the_build_is_built_gated_and_checked, ''),
        (the_owner_approves_the_build_on_the_page, ''),
        (the_approved_change_is_held_and_handed_to_nobody_while_the_old_process_lands, ''),
        (the_page_says_the_approved_change_lands_after_the_cut_over, ''),
        (the_cut_over_starts_and_stops_at_the_step_the_owner_must_do, ''),
        (with_the_hand_over_switched_on_nothing_is_handed_over_while_the_cut_over_is_under_way, ''),
        (the_owner_takes_the_old_checks_out_of_the_protection_and_the_cut_over_goes_on, ''),
        (the_cut_over_opens_the_settings_change_that_makes_the_factory_the_lander, ''),
        (a_hand_edit_of_the_lander_alone_does_not_end_the_cut_over, ''),
        (the_owner_merges_the_settings_change_the_cut_over_opened, ''),
        (the_owner_protects_main_with_the_command_and_the_cut_over_ends, ''),
        (the_owner_approves_the_settings_change_the_cut_over_opened_and_the_factory_lands_it, ''),
        (the_factory_lands_the_approved_change_and_the_projects_checks_stay_green, ''),
        (a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused, ''),
    ]
