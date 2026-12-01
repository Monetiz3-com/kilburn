"""The whole walk of a small project through every step of the factory, on the in-memory GitHub with scripted agents
and a real local origin: set-up answers, the plan, the queue, spec, spec check, build, gate, build check, the owner's
record, landing, the page, staging, promotion and a lesson. Each step is a function with a plain-words name; the walk
stops at the first step that fails and names it. A step marked `waits` belongs to a task not built yet: it is expected
to fail, and it is a failure of the walk if it passes (then the marker comes off). `tests/test_end_to_end.py` runs it
and `factory demo` shows it."""

import copy
import json
import os
import re
import stat
import sys
import tempfile
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from hiddenproof import proof
from lessons import propose as lessons
from onboarding import wizard
from reporting import pagerender
from test_plan import PRD, README, REQUIREMENT, task, wave
from walk_infra import (
    an_infrastructure_apply_with_the_folder_of_this_computer_lost_is_refused_not_guessed,
    an_infrastructure_change_is_planned_approved_twice_applied_once_and_drift_opens_one_card,
)
from walk_owner import a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused

import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import FakeGitHub
from helpers import dictated_first_line
from repo_helpers import RULES, Project, git_, write
from sfk import (
    agents,
    approvals,
    flow,
    hidden,
    learn,
    machine,
    mergejob,
    plan,
    queue,
    runner,
    selfreport,
    tasks,
)
from sfk.common import config_problems, load_config, review_first_line

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'cloud'))  # the approval function's own folder
LIMIT = 14  # the most passes of the runner and the machine a step may take: a step that needs more has failed


OPEN_QUESTION = '## Open questions\n- Should the export be CSV or JSON?'


COUNT = 'def full(n):\n    return n == 10\n'  # product code a fault can be planted in
SECRET = 'SECRET-HIDDEN-MARKER-7731'
HIDDEN_CHECK = (
    '# %s\npython3 -c \'import sys; sys.path.insert(0, "src"); import count; '
    "sys.exit(0 if count.full(10) and not count.full(9) else 1)'\n"
)


class Failed(AssertionError):
    pass


def page_github():
    """An empty GitHub with the page issue that set-up publishes and then writes the first page into."""
    gh = FakeGitHub()
    gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
    return gh


def check(ok, why):
    if not ok:
        raise Failed(why)


def script(body):
    path = Path(tempfile.mkdtemp()) / 'cmd.sh'
    path.write_text('#!/bin/sh\n' + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class Steps:
    """Steps in order. `run` returns [(step name, 'done' | 'waits for <task>' | 'FAILED: why' | 'not reached')].
    After each step the page is read: it must offer the owner exactly what GitHub's facts say waits for the owner."""

    def page_data(self):
        """The page's data as `factory page --out` writes it (what the web page is drawn from)."""
        written = Path(self.p.root) / '.factory' / 'page.json'  # what the machine's last pass wrote: no second read
        if written.is_file():
            return json.loads(written.read_text())
        out = self.tmp / 'site'
        pagerender.write_files(self.p.root, self.p.cfg(), self.job, out, readings={'failing': [], 'ok': True})
        return json.loads((out / 'page.json').read_text())

    def offered(self, entry):
        """An offer as (kind, version); a parked card's version is its state, so any version stands for it."""
        return (
            ('card', 'parked')
            if entry['title'] in self.parked_titles
            else (entry['item'].split('/')[0], entry['version'])
        )

    parked_title = 'Import a report'
    parked_titles = ('Import a report', 'Print a ping')

    def should_be_offered(self):
        return []

    def settle(self):
        for _ in range(LIMIT):
            got = sorted(self.offered(w) for w in self.page_data()['waiting'])
            want = sorted(self.should_be_offered())
            if got == want:
                return
            self.step_cycle()
        raise Failed(
            'the page offers the owner %s, and exactly %s should be offered'
            % ([(k, v[:8]) for k, v in got], [(k, v[:8]) for k, v in want])
        )

    def run(self, say=lambda *_: None):
        from sfk import plan

        plan.use_id_pattern(
            None
        )  # a walk starts from the kit's own ids: the last project's pattern is not carried over
        try:
            with (
                _paths.real_owner_checks(),
                _paths.real_same_repository(),  # the owner's typed yes about the remote is asked too: the answers say y
                mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            ):
                return self.walk(say)  # the owner's checks and key are real for the whole walk, as for a person
        finally:
            plan.use_id_pattern(None)

    def walk(self, say):
        out, broken = [], False
        for fn, waits in self.STEPS:
            name = fn.__name__.replace('_', ' ')
            if broken:
                out.append((name, 'not reached'))
                say(name, 'not reached')
                continue
            try:
                fn(self)
                self.settle()  # the page is read after every step
                result = (
                    'FAILED: this step waits for %s but it passed: take the marker off' % waits if waits else 'done'
                )
            except Failed as e:
                result = 'waits for %s' % waits if waits else 'FAILED: %s' % e
            except Exception as e:  # noqa: BLE001  any other error is a failure of the step, named
                result = 'FAILED: %s: %s' % (type(e).__name__, e)
            broken = result.startswith('FAILED')
            out.append((name, result))
            say(name, result)
        return out


class Walk(Steps):
    """The walk of a new project. The owner's checks are on for the whole walk. Its steps press the owner's yes through
    the approval function (`record`: the machine route, signed with a key the machine never holds), except the
    infrastructure step, which writes it with the owner's own command and its mark (the local route, `walk_infra`); the
    last step puts the forgeries of the machine route to the reader (`walk_owner`), and the infrastructure step the
    forgery of the local one. The records are read against the walk's own settings, not against the store and key main
    names."""

    def __init__(self):

        self.tmp = Path(tempfile.mkdtemp())
        self.staged, self.produced = self.tmp / 'staged', self.tmp / 'produced'
        self.rules = {  # what the walk adds to what set-up writes: set-up does not ask for these
            'risk_policy': {'none': 'reviewer'},
            'local_origin': True,  # the walk's origin is a folder, not GitHub
            'page_issue': 1,
            'sort_cards': True,  # a card nobody planned is sorted once into its kind
            'owner_approval': 'every',
            'hidden_source_dir': str(self.tmp / 'planning'),  # the planning side's folder and the machine's, outside
            'hidden_checks_dir': str(self.tmp / 'machine'),
            'hidden_sync_cmd': 'cp -R {src}/. {dst}/',
            'acceptance_tests': RULES['acceptance_tests'],  # this project's tests are shell scripts
            'acceptance_test_cmd': RULES['acceptance_test_cmd'],
            'acceptance_ran_patterns': RULES['acceptance_ran_patterns'],
            'kit_paths': RULES['kit_paths'],
            'approval_store': str(self.tmp / 'records'),
            'approval_applied': str(self.tmp / 'applied'),
            'records_dir': str(self.tmp / 'run-records'),  # the runner's records, outside the repository
            'staging_cmd': script('echo "$FACTORY_RELEASE_SHA" >> "%s"' % self.staged),
            'verify_cmd': script('test -s "%s"' % self.staged),
            'production_cmd': script('echo "$FACTORY_RELEASE_SHA" >> "%s"' % self.produced),
        }
        self.page_issue = 1
        self.owner = 'olive'  # who signs in to press the buttons
        self.keys = self.make_keys()
        self.rules['approval_public_key'] = str(self.keys[1])  # the machine holds only the public half
        self.prd = PRD.replace('## Later\nNone.', '## Later\n- R-2: after the first export works')
        self.plan_files = {
            'docs/plan/requirement.md': REQUIREMENT.replace('## Open questions\nNone.', OPEN_QUESTION),
            'docs/program/PRD.md': self.prd,
            'docs/plan/wave-1.json': wave(
                [task('export', ['R-1'], paths=['src/export.txt'], creates=['src/export.txt'])], reqs=('R-1',)
            ),
        }
        self.p = Project(
            rules=self.rules,
            files={'README.md': README, 'src/count.py': COUNT, '.gitignore': '\n'.join(plan.IGNORE) + '\n'},
        )
        self.job = self.p.gh
        self.gh = copy.copy(self.job)  # the runner's view of the same GitHub
        self.gh.me = 'bot-run'
        self.job.add_issue(1, 'old page', labels=('factory-page',), title='Page')
        self.cfg = self.p.cfg()
        # the runner is on one computer and the machine on another: the runner has a clone and ledger of its own
        self.runner_root = self.tmp / 'runner-computer'
        git_(self.tmp, 'clone', '-q', git_(self.p.root, 'remote', 'get-url', 'origin'), str(self.runner_root))
        self.agents = None
        self.runs = []  # (role, branch) of every agent run, so a step asks about its own card and never "at some point"
        self.prompts = []  # (role, the text it was given) of every agent run: what the next agent is told
        self.specs = {}  # card -> how many times its spec writer was started
        self.builds = {}  # card -> how many times its builder was started
        self.card = 0
        self.stuck = 0  # a card whose spec writer never delivers
        self.urgent = 0  # a card nobody planned, named as urgent by the sorter

    # --- the machinery of the walk

    def make_keys(self):
        import subprocess

        key, pub = self.tmp / 'owner.pem', self.tmp / 'owner.pub'
        subprocess.run(
            ['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', str(key)],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            ['openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(pub)], check=True, capture_output=True
        )
        return key, pub

    def sign(self, message):
        import base64
        import subprocess

        out = subprocess.run(
            ['openssl', 'dgst', '-sha256', '-sign', str(self.keys[0])], input=message, check=True, capture_output=True
        ).stdout
        return base64.b64encode(out).decode()

    def cycle(self):
        """One pass of the runner and one of the machine, as a person would see them run."""
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}
        with mock.patch.dict(os.environ, env):
            if self.card:
                runner.tick(self.gh, self.runner_cfg(), self.runner_root, launch=self.launch)
            return mergejob.machine_once(self.job, self.p.cfg(), self.p.root, out=lambda *_: None)

    def runner_cfg(self):
        return dict(self.cfg, parallel=1, approval_applied=str(self.tmp / 'runner-applied'))

    def launch(self, cfg, role, text, cwd, log_dir):
        """The scripted agents, except that a card named in `self.cannot_build` never gets a spec out of its writer."""
        self.runs.append((role, self.run_branch(text)))
        self.prompts.append((role, text))
        if role in agents.REVIEW_ROLES:  # the line the prompt dictates is the one the guard holds this launch to
            assert dictated_first_line(text) == review_first_line(role, flow.family(cfg, role)), role
        if role.endswith('reviewer2'):  # the second reviewer account looks as itself
            m = re.search(r'pulls/(\d+)/reviews -f commit_id=([0-9a-f]{40}) -f event=APPROVE', text)
            pr = self.job.pr(int(m.group(1)))
            self.job.review_at(pr, 'bot-review2', 'APPROVED', m.group(2))
            self.job.reviews_[pr['number']][-1]['body'] = dictated_first_line(text) + '\nok'
            return True, None
        if role == 'spec_writer' and ('task/%d.s' % self.stuck) in text:
            self.agents.ran.append(role)
            return False, None
        return self.agents.launch(cfg, role, text, cwd, log_dir)

    def run_branch(self, text):
        """The branch an agent run is about: where it was told to work, or the pull request it was told to review."""
        m = re.search(r'on branch (\S+?)\.(?:\s|$)', text)
        if m:
            return m.group(1)
        m = re.search(r'pulls/(\d+)/reviews', text)
        if m:
            return self.job.pr(int(m.group(1)))['head']['ref']
        m = re.search(r'Sort issue #(\d+)', text)
        return 'issue/%s' % m.group(1) if m else ''

    def ran(self, role, branch):
        return (role, branch) in self.runs

    def until(self, what, ready):
        for _ in range(LIMIT):
            if ready():
                return
            self.cycle()
        check(ready(), what)

    def landed(self):
        return self.p.landed()

    def step_cycle(self):
        self.cycle()

    def should_be_offered(self):
        """What waits for the owner, worked out from GitHub's own facts (pull requests, reviews, statuses) and never
        from the page: a checked plan, a checked build, a version staged and not yet in production, a parked card."""
        want = []
        for pr in self.job.open_prs():
            ref, head = pr['head']['ref'], pr['head']['sha']
            reviews = self.job.reviews(pr['number'])

            def checked(role, head=head, reviews=reviews):
                return any(
                    r['state'] == 'APPROVED'
                    and r['commit_id'] == head
                    and r['body'].startswith('Factory check: ' + role)
                    for r in reviews
                )

            if re.fullmatch(r'task/\d+\.p', ref) and checked('plan_checker'):
                want.append(('plan', head))
            elif re.fullmatch(r'task/\d+\.l', ref) and checked('plan_checker'):
                want.append(('lessons', head))
            elif re.fullmatch(r'task/\d+', ref) and checked('build_checker'):
                risky = ref == 'task/%d' % getattr(self, 'card_b', 0)  # a risky build needs the planning side as well
                if not risky or any(r['user']['login'] == 'bot-review2' and r['commit_id'] == head for r in reviews):
                    want.append(('card', head))
        main = git_(self.p.root, 'rev-parse', 'origin/main')
        staged = self.job.status_of(main, 'factory/staging')
        if (
            staged
            and staged['state'] == 'success'
            and not (self.produced.exists() and main in self.produced.read_text())
        ):
            want.append(('release', main))
        for n in (self.stuck, getattr(self, 'other', 0)):
            if n and self.job.issues_[n].get('state') != 'closed':
                parked = flow.read_state(self.job.comments(n), self.rules['accounts']['runner'])[1].get('parked')
                if parked and 'stage/human' in [
                    x['name'] for x in self.job.issues_[n]['labels']
                ]:  # a held, cut card has no park
                    want.append(('card', 'parked'))
        return want

    def offer(self, what, **match):
        """What the page offers the owner for `what`, found by the version or the title it shows. The walk never builds
        an item name itself: it writes the record for exactly what the page offered."""
        found = [w for w in self.page_data()['waiting'] if all(w.get(k) == v for k, v in match.items())]
        check(len(found) == 1, 'the page offers the owner nothing for %s' % what)
        return found[0]

    def record(self, offer, value, at):
        check(value in offer['values'], 'the page does not offer %r for %s' % (value, offer['title']))
        if not self.p.cfg().get('approval_public_key'):  # no key on main yet: the owner's own command, with its mark
            return self.local_record(offer, value, at)
        self.signed_press(offer, value, at)

    def signed_press(self, offer, value, at):
        """The press through the approval function the button calls (the machine route): it refuses what it must."""
        import approve_handler  # the approval function the button calls: it signs with the key the machine never holds

        ok, why = approve_handler.handle(
            {'identity': self.owner, 'item': offer['item'], 'version': offer['version'], 'value': value},
            approve_handler.DirStore(self.store_dir()),
            self.page_data(),
            allowed=[self.owner],
            now=at,
            sign=self.sign,
        )
        check(ok, 'the approval function refused the press: %s' % why)

    def local_record(self, offer, value, at):
        """The owner's yes through the owner's own command (the local route), where the page's row for it exists."""
        from sfk import approvals

        root = getattr(self, 'root', None) or self.p.root
        page = Path(root) / '.factory' / 'page.json'
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(json.dumps(self.page_data()))
        approvals.make_key(self.store_dir())
        with mock.patch.dict(os.environ, {'FACTORY_NOW': at}):
            approvals.write_local(self.p.cfg(), root, offer['item'], offer['version'], value, self.owner)

    def signed_record(self, item, version, value, at):
        """The record the approval function would write for a version the owner read, for a test that needs a version
        the page no longer offers: made and signed the same way."""
        rec = {'item': item, 'version': version, 'value': value, 'who': 'olive', 'at': at, 'via': 'page'}
        rec['sig'] = self.sign(approvals.signed_text(rec).encode())
        approvals.Store(self.store_dir()).put(rec)

    def store_dir(self):
        """The folder the approval function writes the owner's records into (where main's settings name it)."""
        return self.rules['approval_store']

    def asks_about(self, card):
        """Whether the page's data offers the owner a choice on this card: read from the data, never the wording."""
        return any(w['item'] == approvals.item('card', card) for w in self.page_data()['waiting'])

    # --- the steps, in order

    def set_up_answers_write_a_usable_config(self):
        from test_e2e import TEST_CMD
        from test_wizard import ANSWERS

        from helpers import repo_with_origin

        answers = dict(
            ANSWERS,
            builder='bot-build',
            reviewer='bot-review',
            reviewer2='bot-review2',
            runner='bot-run',
            merger='bot-merge',
            owners='olive',
            parallel='2',  # two cards at a time; the runner here works one card at a time, see `cycle`
            test_cmd=TEST_CMD,
            project='new',  # the walk is a new project's: the answer is given, not read from the files here
            repo_same='y',  # the owner's yes that the remote is the project's address
        )
        _tmp, root = repo_with_origin()
        with mock.patch.object(wizard.gates, 'prove_gate', lambda *a, **k: []):
            with mock.patch.object(wizard.publishing, 'publish', lambda body, *a, **k: (dict(body, page_issue=7), 1)):
                code = wizard.run(root, out=lambda *_: None, answers=answers, env={}, gh=(page_github(), page_github()))
        check(code == 0, 'set-up refused its answers')
        check(config_problems(load_config(root), root) == [], 'the config set-up wrote is not usable')
        written = json.loads((root / '.factory' / 'config.json').read_text())
        # from here the walk runs on what set-up wrote, with only what set-up does not ask for added to it
        self.rules = dict(written, **self.rules)
        write(self.p.root, {'.factory/config.json': self.rules})
        self.p.main_commit('settings written by set-up')
        self.cfg = self.p.cfg()
        for key, want in (
            ('owners', ['olive']),
            ('test_cmd', TEST_CMD),
            ('parallel', 2),
            ('approval_source', 'records'),
            ('accounts', {k: 'bot-' + v for k, v in (('builder', 'build'), ('merger', 'merge'), ('runner', 'run'))}),
        ):
            got = self.cfg[key]
            if key == 'accounts':
                got = {k: got[k] for k in want}
            check(got == want, 'the walk is not running on what set-up wrote for %s: %r' % (key, got))

    def owner_says_the_names_are_not_private(self, cfg=None, root=None):
        """The owner's `names --yes` for the words of the plan that look like names (the real question is asked)."""
        from sfk import answers, common

        cfg, root = cfg or self.p.cfg(), root or self.p.root
        for n in answers.unanswered(cfg, root, plan.pending_text(root)):
            if cfg.get('approval_public_key'):  # a project that signs its approvals: the owner's signed record
                self.signed_record(answers.NAME_ITEM, answers.name_version(n), 'approve', common.fmt(common.now()))
            else:
                answers.record(cfg, root, answers.NAME_ITEM, answers.name_version(n))

    def the_plan_is_opened_as_a_pull_request_with_its_card(self):
        write(self.p.root, self.plan_files)
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            self.owner_says_the_names_are_not_private()
            card, number = plan.open_change(self.p.root, self.p.cfg(), self.job, 'plan', out=lambda *_: None)
        self.plan_card, self.plan_pr = card, self.job.pr(number)
        check(self.plan_pr['head']['ref'] == 'task/%d.p' % card, 'the plan is not on the factory branch for its card')
        check(self.job.issues_[card]['labels'][-1]['name'] == 'plan', 'the plan card is not marked as a plan')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'clean', '-qfd')
        check(
            'wave-1.json' not in git_(self.p.root, 'ls-tree', '-r', '--name-only', 'origin/main'), 'the plan is on main'
        )

    def a_plan_with_an_open_question_is_refused_by_the_plan_check(self):
        self.scripted()
        self.card = self.plan_card  # the runner works the plan card from here
        branch = 'task/%d.p' % self.plan_card
        self.until(
            'the plan check did not refuse the open question',
            lambda: self.gate(self.job.pr(self.plan_pr['number'])['head']['sha']) == 'failure',
        )
        bad = self.job.pr(self.plan_pr['number'])['head']['sha']
        why = self.job.status_of(bad, 'factory/grader')['description']
        check('open question' in why, 'the plan was refused for another reason: %s' % why[:90])
        for _ in range(3):
            self.cycle()
        check(not self.ran('plan_checker', branch), 'the plan checker read a plan that was refused')
        check('%d.p' % self.plan_card not in self.landed(), 'the refused plan landed')
        check(not self.page_has(version=bad), 'the page asks the owner to approve a refused plan')
        self.bad_plan = bad

    def the_owner_answers_the_question_and_the_fixed_plan_is_pushed(self):
        branch = 'task/%d.p' % self.plan_card
        git_(self.p.root, 'fetch', '-q', 'origin')
        git_(self.p.root, 'checkout', '-q', '-f', '-B', 'tmp-fix', 'origin/' + branch)
        write(self.p.root, {'docs/plan/requirement.md': REQUIREMENT})
        git_(self.p.root, 'add', '-A')
        git_(self.p.root, 'commit', '-q', '-m', 'Answer the open question: CSV only')
        git_(self.p.root, 'push', '-q', 'origin', 'HEAD:refs/heads/' + branch)
        head = git_(self.p.root, 'rev-parse', 'HEAD')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'branch', '-q', '-D', 'tmp-fix')
        self.job.stored(self.plan_pr['number'])['head']['sha'] = head
        check(head != self.bad_plan, 'the fix did not change the plan')

    def the_plan_checker_reads_the_plan_and_the_plan_waits_for_the_owner(self):
        self.until(
            'the plan check did not pass the fixed plan',
            lambda: self.gate(self.job.pr(self.plan_pr['number'])['head']['sha']) == 'success',
        )
        self.until(
            'the plan checker did not read the plan', lambda: self.ran('plan_checker', 'task/%d.p' % self.plan_card)
        )
        check('%d.p' % self.plan_card not in self.landed(), 'the plan landed without the owner')

    def the_owners_record_approves_the_plan_and_it_lands_on_main(self):
        head = self.job.pr(self.plan_pr['number'])['head']['sha']
        self.until('the page did not offer the plan', lambda: self.page_has(version=head))
        self.record(self.offer('the plan', version=head), 'approve', '2030-01-01T09:30:00Z')
        self.until('the plan did not land', lambda: '%d.p' % self.plan_card in self.landed())
        git_(self.p.root, 'fetch', '-q', 'origin')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'reset', '-q', '--hard', 'origin/main')  # `plan check` reads the files of the checkout
        check(plan.run(self.p.root, self.p.cfg(), out=lambda *_: None) == 0, 'the plan on main does not check clean')

    def the_queue_opens_the_card_for_the_first_task(self):
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            queue.run(self.p.root, self.cfg, self.job, out=lambda *_: None)
        cards = self.queue_cards()
        check(
            sorted(cards) == ['wave-1/export'],
            'the queue opened %s, not the one task of the first wave' % sorted(cards),
        )
        self.card = cards['wave-1/export']
        self.work = {self.card: 'src/export.txt'}  # the file each card's task is about
        self.scripted()

    def scripted(self):
        """The scripted agents, made once: each role does what its prompt asks, as its own account."""
        if self.agents is None:
            from test_e2e import Agents

            self.agents = Agents(self.job, self.p.root)
            self.agents.spec_writer = self.spec_writer
            self.agents.sorter = self.sorter
            self.agents.builder = self.builder
            self.agents.recut = self.recut
            self.agents.plan_checker = lambda text, cwd: self.agents.reviewer(
                text, cwd, dictated_first_line(text) + '\nread it'
            )
        return self.agents

    def spec_writer(self, text, cwd):
        n = int(re.search(r'task/(\d+)\.s', text).group(1))
        if n == self.urgent:
            return self.urgent_spec(text, cwd, n)
        files = self.spec_files(n, self.work[n])
        self.specs[n] = self.specs.get(n, 0) + 1
        if n == self.card and self.specs[n] == 1:
            del files['tests/acceptance/%d/test_it.sh' % n]  # the first try names an acceptance test it never wrote
        if (
            n == getattr(self, 'other', 0) and self.specs[n] == 1
        ):  # a judging command that passes before any code exists
            manifest = json.loads(files['docs/tasks/%d/task.json' % n])
            files['docs/tasks/%d/task.json' % n] = json.dumps(dict(manifest, accept='true')) + '\n'
        self.agents._commit_push_open(text, cwd, files)
        if n == self.card and self.specs[n] == 1:
            self.bad_spec = git_(cwd, 'rev-parse', 'HEAD')
        if n == getattr(self, 'other', 0) and self.specs[n] == 1:
            self.bad_judge = git_(cwd, 'rev-parse', 'HEAD')

    def spec_files(self, n, file):
        """A card task: a manifest of its one file, a contract, and the acceptance test that fails until it exists."""
        manifest = {
            'id': str(n),
            'parent': '',
            'kind': 'behaviour',
            'paths': [file],
            'accept': 'sh tests/acceptance/%d/test_it.sh' % n,
            'risk': ['security'] if n == getattr(self, 'card_b', 0) else [],  # the second card is a risky one
            'depends': [],
        }
        wave = re.search(r'^Wave task: (\S+)', self.job.issue(n).get('body') or '', re.M)  # a card the queue opened
        if wave:
            manifest['wave_task'] = wave.group(1)
        return {
            'docs/tasks/%d/task.json' % n: json.dumps(manifest) + '\n',
            'docs/tasks/%d/contract.md' % n: '# %d\n\n%s exists.\n%s' % (n, file, self.risky_sections(n)),
            'tests/acceptance/%d/test_it.sh' % n: 'test -s %s\n' % file,
        }

    def risky_sections(self, n):
        if n != getattr(self, 'card_b', 0):
            return ''
        return (
            '\n## Who can use it\nAnyone who can run the export.\n\n## What could go wrong\n'
            'A slow export holds a worker.\n\n## How it is undone\nRevert the landing.\n'
        )

    def builder(self, text, cwd):
        n = int(re.search(r'task/(\d+)', text).group(1))
        self.builds[n] = self.builds.get(n, 0) + 1
        files = (
            {'src/export.txt': 'fixed\n'} if n == self.urgent else {self.work[n]: 'rows\n' * max(self.builds[n] - 1, 1)}
        )
        if n in (self.card, getattr(self, 'card_b', 0)) and self.builds[n] == 1:
            files = {self.work[n]: ''}  # the first try of each card leaves an empty file: its acceptance test fails
        self.agents._commit_push_open(text, cwd, files)

    def queue_cards(self):
        found = {}
        for n, i in self.job.issues_.items():
            m = queue.MARK.search(i.get('body') or '')
            if m:
                found[m.group(1)] = n
        return found

    def land_plan(self, files, what, at):
        """Change the plan as the owner does: the files go in a plan pull request with its card, the checker reads
        it, the page offers it, the owner's record for that offer approves it, and the machine lands it."""
        git_(self.p.root, 'fetch', '-q', 'origin')
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'reset', '-q', '--hard', 'origin/main')
        write(self.p.root, files)
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            self.owner_says_the_names_are_not_private()
            card, number = plan.open_change(self.p.root, self.p.cfg(), self.job, 'plan', out=lambda *_: None)
        git_(self.p.root, 'checkout', '-q', '-f', 'main')
        git_(self.p.root, 'clean', '-qfd')
        self.until('the plan checker did not read %s' % what, lambda: self.ran('plan_checker', 'task/%d.p' % card))
        head = self.job.pr(number)['head']['sha']
        self.until('the page did not offer %s' % what, lambda: self.page_has(version=head))
        self.record(self.offer(what, version=head), 'approve', at)
        self.until('%s did not land' % what, lambda: '%d.p' % card in self.landed())

    def recut(self, text, cwd):
        """The planning side re-cuts a task whose requirement changed: the same file, one more acceptance case."""
        n = int(re.search(r'task/(\d+)\.r', text).group(1))
        files = self.spec_files(n, self.work[n])
        manifest = json.loads(files['docs/tasks/%d/task.json' % n])
        manifest['accept'] = 'sh tests/acceptance/%d/test_it.sh tests/acceptance/%d/test_changed.sh' % (n, n)
        files['docs/tasks/%d/task.json' % n] = json.dumps(manifest) + '\n'
        files['tests/acceptance/%d/test_changed.sh' % n] = 'test -s %s\n' % self.work[n]
        self.agents._commit_push_open(text, cwd, files)

    def sorter(self, text, cwd):
        """The planning side's sorter: an urgent fix is named urgent, anything else is a defect."""
        n = int(re.search(r'Sort issue #(\d+)', text).group(1))
        kind = 'urgent' if n == self.urgent else 'defect'
        self.job.say(n, 'bot-review', 'Factory sort: %s\nread the card' % kind)

    def urgent_spec(self, text, cwd, n):
        """An urgent card's task: of kind fix, its paths exactly the file the card names, and nothing else."""
        manifest = {
            'id': str(n),
            'parent': '',
            'kind': 'fix',
            'paths': ['src/export.txt'],
            'accept': 'test -f src/export.txt',
            'risk': [],
            'depends': [],
        }
        self.agents._commit_push_open(
            text,
            cwd,
            {
                'docs/tasks/%d/task.json' % n: json.dumps(manifest) + '\n',
                'docs/tasks/%d/contract.md'
                % n: '# %d\n\nsrc/export.txt exists.\n\n## Design\n\n### Changes\n- src/export.txt\n'
                '### Adds\n- none\n### Follows\n- none\n### Data\n- none\n### Tests\n- none\n' % n,
            },
        )

    def a_hidden_check_is_copied_to_the_machine_and_stays_out_of_the_repository(self):
        folder = Path(self.rules['hidden_source_dir']) / str(self.card)
        folder.mkdir(parents=True)
        (folder / 'a.sh').write_text(HIDDEN_CHECK % SECRET)
        (folder / 'a.sh.line').write_text('the count is wrong\n')
        Path(self.rules['hidden_checks_dir']).mkdir()
        hidden.sync(self.p.root, self.p.cfg(), out=lambda *_: None)
        copied = Path(self.rules['hidden_checks_dir']) / str(self.card) / 'a.sh'
        check(copied.is_file() and SECRET in copied.read_text(), 'the hidden check was not copied to the machine')
        for pr in self.job.prs:
            check(SECRET not in json.dumps(pr), 'the hidden check is in a pull request')

    def a_planted_fault_is_caught_by_the_hidden_check_and_the_page_says_nothing(self):
        planted = Path(self.p.root) / '.factory' / proof.PLANTED
        self.until('the machine did not try a planted fault', planted.exists)
        got = json.loads(planted.read_text())
        check(got.get('wave-1', {}).get('caught') is True, 'the planted fault was not caught: %s' % got)
        check(got['wave-1']['fault'], 'no fault was planted')
        check(
            proof.notes(self.p.root) == [],
            'the page has a note about the hidden checks: %s' % proof.notes(self.p.root),
        )
        check(SECRET not in json.dumps([self.job.statuses_, self.job.comments_, self.job.issues_]), 'the check leaked')

    def the_spec_writer_writes_the_spec(self):
        self.until('the spec writer did not run for the card', lambda: self.ran('spec_writer', 'task/%d.s' % self.card))
        self.cycle()
        check(
            '<!-- factory-page -->' in self.job.issues_[self.page_issue]['body'],
            'the page was not written on its issue',
        )
        check(any(c['n'] == self.card for c in self.page_data()['cards']), 'the page does not list the card')

    def a_spec_without_an_acceptance_test_is_refused_and_written_again(self):
        branch = 'task/%d.s' % self.card

        def spec():
            found = self.job.prs_for_branch(branch)
            return found[-1] if found else None

        bad = self.bad_spec
        self.until('the spec without its acceptance test was not refused', lambda: self.gate(bad) == 'failure')
        why = self.job.status_of(bad, 'factory/grader')['description']
        check('no acceptance test' in why, 'the spec was refused for another reason: %s' % why[:90])
        check(
            not any(r['commit_id'] == bad for r in self.job.reviews(spec()['number'])),
            'the refused spec was checked or reviewed',
        )
        self.until(
            'the spec writer was not asked again',
            lambda: self.specs[self.card] >= 2 and spec()['head']['sha'] != bad,
        )

    def the_spec_is_checked_and_reviewed(self):
        spec = 'task/%d.s' % self.card
        self.until(
            'the spec was not checked and reviewed',
            lambda: self.ran('spec_checker', spec) and self.ran('spec_reviewer', spec),
        )

    def the_spec_lands_on_main(self):
        self.until('the spec did not land', lambda: '%d.s' % self.card in self.landed())

    def the_builder_builds(self):
        self.until('the builder did not run for the card', lambda: self.ran('builder', 'task/%d' % self.card))

    def build_of(self, n):
        found = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % n]
        return found[-1] if found else None

    def gate(self, head, context='factory/grader'):
        status = self.job.status_of(head, context)
        return status['state'] if status else ''

    def approved_by_check(self, pr):
        return any(
            r['state'] == 'APPROVED'
            and r['commit_id'] == pr['head']['sha']
            and r['body'].startswith('Factory check: build_checker')
            for r in self.job.reviews(pr['number'])
        )

    def a_build_that_fails_its_acceptance_test_is_stopped_by_the_gate(self):
        self.until(
            'the gate did not fail the empty build',
            lambda: self.build_of(self.card) and self.gate(self.build_of(self.card)['head']['sha']) == 'failure',
        )
        self.bad_head = self.build_of(self.card)['head']['sha']
        why = self.job.status_of(self.bad_head, 'factory/grader')['description']
        check('accept' in why, 'the gate failed it for another reason: %s' % why[:80])
        self.cycle()
        pr = self.build_of(self.card)
        check(self.builds[self.card] >= 1 and str(self.card) not in self.landed(), 'the failing build landed')
        looked = [r for r in self.job.reviews(pr['number']) if r['commit_id'] == self.bad_head]
        check(not looked, 'the failing build was reviewed: %s' % [r['body'][:30] for r in looked])
        check(not self.page_has(version=self.bad_head), 'the page asks the owner about a build that failed its gate')

    def the_gate_passes_on_the_rebuilt_build(self):
        self.until(
            'the builder was not asked again',
            lambda: self.builds[self.card] >= 2 and self.build_of(self.card)['head']['sha'] != self.bad_head,
        )
        head = self.build_of(self.card)['head']['sha']
        self.until('the gate never passed on the rebuilt build', lambda: self.gate(head, 'factory/test') == 'success')

    def editing_the_runners_state_comment_to_zero_changes_nothing(self):
        runner_login = self.rules['accounts']['runner']
        cid, state = flow.read_state(self.job.comments(self.card), runner_login)
        counted = {k: v for k, v in state.items() if isinstance(v, int) and v > 0 and k != 'ledger'}
        check(counted, 'the card carries no count of its misses to attack')
        self.job.edit_comment(cid, runner.state_body({k: 0 if isinstance(v, int) else v for k, v in state.items()}))
        after = flow.read_state(self.job.comments(self.card), runner_login)[1]
        check(
            all(after.get(k, 0) >= v for k, v in counted.items()),
            'editing the state comment to zero gave back the attempts: %s' % {k: after.get(k) for k in counted},
        )

    def the_build_is_checked(self):
        self.until('the build was not checked', lambda: self.ran('build_checker', 'task/%d' % self.card))
        build = self.build_of(self.card)
        check(self.approved_by_check(build), 'the build checker has not approved the head that passed the gate')
        check(self.gate(build['head']['sha'], 'factory/test') == 'success', 'checked before the gate')

    def the_machine_waits_for_the_owners_record(self):
        def waiting():
            prs = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % self.card]
            st = self.job.status_of(prs[-1]['head']['sha'], mergejob.REVIEW) if prs else None
            return bool(st) and 'owner' in st['description']

        self.until('the machine did not wait for the owner', waiting)
        check(str(self.card) not in self.landed(), 'the card landed without the owner')
        self.cycle()
        check(self.asks_about(self.card), 'the page does not ask the owner')

    def a_change_waiting_for_the_owner_does_not_keep_the_machine_loop_awake(self):
        clock, passes = [0.0], [0]

        def sleep(seconds):
            passes[0] += 1
            check(passes[0] < 200, 'the machine loop ran 200 passes with one change waiting and did not stop')
            clock[0] += seconds

        cfg = dict(self.p.cfg(), machine_interval_seconds=60, machine_idle_minutes=15)
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}
        with mock.patch.dict(os.environ, env):
            got = machine.loop(self.job, cfg, self.p.root, sleep=sleep, clock=lambda: clock[0], out=lambda *_: None)
        check(got == 'idle', 'the machine loop did not say it was idle: %s' % got)
        check(str(self.card) not in self.landed(), 'the change landed while it waited for the owner')

    def a_second_plan_adds_the_second_requirement_and_the_queue_opens_its_card(self):
        wave2 = wave(
            [
                task(
                    'speed',
                    ['R-2'],
                    paths=['src/speed.txt'],
                    creates=['src/speed.txt'],
                    title='Export 10,000 rows fast',
                )
            ],
            reqs=('R-2',),
        )
        files = {
            'docs/plan/wave-2.json': self.second_wave(wave2),
            'docs/program/PRD.md': PRD,  # R-2 is now served by a task and leaves the later list
        }
        self.land_plan(files, 'the second wave', '2030-01-01T09:40:00Z')
        self.until('the queue did not open the second card', lambda: 'wave-2/speed' in self.queue_cards())
        self.card_b = self.queue_cards()['wave-2/speed']
        self.work[self.card_b] = 'src/speed.txt'

    @staticmethod
    def second_wave(text):
        """A wave after the first landing carries its own limits and the number it should move."""
        data = json.loads(text)
        data.update(wave=2, limits={'new_files': 3, 'new_packages': 0})
        data['measure'] = {'name': 'files in src', 'command': 'ls src | wc -l', 'target': 'two'}
        return json.dumps(data, indent=2) + '\n'

    def reviewed(self, n):
        build = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % n]
        return bool(build) and any(r['state'] == 'APPROVED' for r in self.job.reviews(build[-1]['number']))

    def states(self, n):
        build = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % n][-1]
        return [r['state'] for r in self.job.reviews(build['number'])]

    def a_risky_card_needs_the_planning_sides_review_as_well_as_the_check(self):
        branch = 'task/%d' % self.card_b
        self.until(
            'the planning side did not review the risky build',
            lambda: self.ran('reviewer2', branch) and self.approved_by_second(self.build_of(self.card_b)),
        )
        pr = self.build_of(self.card_b)
        check(self.approved_by_check(pr), 'the risky build has the planning side but not the check at its head')
        title = self.job.issues_[self.card_b]['title']
        self.until('the page did not offer the risky card', lambda: self.page_offers_title(title))
        check(self.offer('the risky card', title=title)['version'] == pr['head']['sha'], 'the page offers another head')

    def approved_by_second(self, pr):
        return any(
            r['state'] == 'APPROVED' and r['user']['login'] == 'bot-review2' and r['commit_id'] == pr['head']['sha']
            for r in self.job.reviews(pr['number'])
        )

    def changing_one_requirement_sends_back_only_the_card_that_serves_it(self):
        mine_before = self.states(self.card)
        title = self.job.issues_[self.card]['title']
        a_offer = self.offer('the build of card %d' % self.card, title=title)
        changed = PRD.replace('10,000 rows finishes in 5 seconds', '20,000 rows finishes in 5 seconds')
        self.land_plan({'docs/program/PRD.md': changed}, 'the changed requirement', '2030-01-01T09:50:00Z')
        self.until('the second card was not sent back', lambda: self.ran('recut', 'task/%d.r' % self.card_b))
        check(
            'DISMISSED' in self.states(self.card_b),
            'the second card keeps its approvals: %s' % self.states(self.card_b),
        )
        check(self.states(self.card) == mine_before, 'the first card lost an approval')
        check(self.page_has(version=a_offer['version']), 'the page lost the first card')

    def the_owners_record_lands_the_card(self):
        """The owner answers what the page offers now: if main moved, the branch is brought up to date, its head changes
        and the page offers the new version, which the earlier record no longer covers."""
        for round_ in range(5):
            build = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % self.card][-1]
            head = build['head']['sha']
            self.until(
                'the page did not offer the build of card %d' % self.card, lambda h=head: self.page_has(version=h)
            )
            offer = self.offer('the build of card %d' % self.card, version=head)
            if round_ == 0:  # a record in the owner's name that the approval function never signed
                approvals.Store(self.rules['approval_store']).put(
                    {
                        'item': offer['item'],
                        'version': head,
                        'value': 'approve',
                        'who': 'olive',
                        'at': '2030-01-01T09:59:00Z',
                        'via': 'page',
                    }
                )
                for _ in range(4):
                    self.cycle()
                check(str(self.card) not in self.landed(), 'the card landed on a record nobody signed')
            self.record(offer, 'approve', '2030-01-01T10:%02d:00Z' % round_)
            for _ in range(4):
                if str(self.card) in self.landed():
                    return
                self.cycle()
        check(str(self.card) in self.landed(), 'the card did not land on the owner record')

    def the_risky_card_lands_with_the_check_the_planning_sides_review_and_the_owner(self):
        n = self.card_b
        self.until('the recut card was not built again', lambda: self.build_of(n) and self.reviewed(n))
        for round_ in range(5):
            head = self.build_of(n)['head']['sha']
            self.until('the page did not offer the risky card', lambda h=head: self.page_has(version=h))
            check(self.approved_by_second(self.build_of(n)), 'the risky card was offered without the planning side')
            self.record(self.offer('the risky card', version=head), 'approve', '2030-01-01T10:%02d:30Z' % round_)
            if round_ == 0:  # the owner approved, but the planning side's look is taken back: the merge job must refuse
                for r in self.job.reviews_[self.build_of(n)['number']]:  # the store: a read is a copy
                    if r['user']['login'] == 'bot-review2':
                        r['state'] = 'DISMISSED'
                for _ in range(4):
                    self.machine_only()
                check(str(n) not in self.landed(), 'the risky card landed with the owner and one look')
            for _ in range(4):
                if str(n) in self.landed():
                    break
                self.cycle()
            if str(n) in self.landed():
                break
        check(str(n) in self.landed(), 'the risky card did not land')
        pr = self.build_of(n)
        said = [
            s['description']
            for s in self.job.statuses(pr['head']['sha'])
            if s['context'] == mergejob.REVIEW and 'security: two reviewer accounts' in s['description']
        ]
        check(said, 'the merge job never said that a security change needs two looks')

    def machine_only(self):
        env = {mergejob.WRAPPER_ENV: '["env"]', 'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}
        with mock.patch.dict(os.environ, env):
            return mergejob.machine_once(self.job, self.p.cfg(), self.p.root, out=lambda *_: None)

    def the_card_is_closed_as_done(self):
        self.until('the card did not close', lambda: self.job.issues_[self.card].get('state') == 'closed')

    def the_page_shows_it_done(self):
        self.cycle()
        check('<!-- factory-page -->' in self.job.issues_[self.page_issue]['body'], 'the page was not written')
        done = set(self.page_data()['landed'])
        check({str(self.card), str(self.card_b)} <= done, 'the page does not count the landed cards: %s' % sorted(done))
        check(not self.asks_about(self.card), 'the page still asks the owner about a landed card')

    def staging_verifies_the_landed_version(self):
        self.until('nothing was staged', self.staged.exists)
        main = git_(self.p.root, 'rev-parse', 'origin/main')
        check(main in self.staged.read_text(), 'the newest main version was not staged')
        offered = [w for w in self.page_data()['waiting'] if w['values'] == ['promote']]
        check(len(offered) == 1 and offered[0]['version'] == main, 'the page does not offer the staged version')

    def the_owner_promotes_it_to_production(self):
        main = git_(self.p.root, 'rev-parse', 'origin/main')
        offer = self.offer('the release of main', version=main)
        self.record(offer, 'promote', '2030-01-01T11:00:00Z')
        self.until('production did not move', self.produced.exists)
        check(offer['version'] in self.produced.read_text(), 'production moved to another version')
        self.cycle()
        check(self.page_data()['release'].get('state') == 'released', 'the page does not say it was released')

    def an_urgent_fix_nobody_planned_is_sorted_built_first_reviewed_after_and_lands(self):
        body = (
            '## Goal\nThe export stops on an empty file.\n\n## Acceptance\n- src/export.txt exists\n\n'
            'Paths it may change: `src/export.txt`\n'
        )
        self.other = max(self.job.issues_) + 1  # a card in flight first: the urgent fix must go ahead of it
        self.job.add_issue(
            self.other,
            '## Goal\nThe export prints a ping.\n\n## Acceptance\n- src/ping.txt exists\n',
            labels=('factory', 'kind/defect'),
            title='Print a ping',
        )
        self.work[self.other] = 'src/ping.txt'
        self.urgent = max(self.job.issues_) + 1
        self.job.add_issue(  # the card the machine opens for a failure: only that card takes the urgent path
            self.urgent,
            body + '\n%swalk-%d\n' % (selfreport.MARKER, self.urgent),
            labels=('factory',),
            title='Hotfix: the export stops on an empty file',
            author=self.job.me,
        )
        self.job.say(
            self.urgent,
            self.job.me,
            'Factory: opened by the machine.\n\n' + selfreport.MADE % ('walk-%d' % self.urgent),
        )
        self.until('the builder did not build the fix', lambda: self.urgent_pr() is not None)
        pr = self.urgent_pr()
        self.until(
            'the urgent fix did not land',
            lambda: str(self.urgent) in self.landed() or self.page_has(version=pr['head']['sha']),
        )
        if str(self.urgent) not in self.landed():  # whatever the page asks the owner for, the walk answers exactly that
            self.record(self.offer('the urgent fix', version=pr['head']['sha']), 'approve', '2030-01-01T10:30:00Z')
            self.until('the urgent fix did not land', lambda: str(self.urgent) in self.landed())
        build, spec = self.urgent_pr(), self.job.prs_for_branch('task/%d.s' % self.urgent)[-1]
        check(
            any(br.startswith('task/%d' % self.other) for _, br in self.runs),
            'the other card was never worked: it was not in flight',
        )
        check(
            str(self.other) not in self.landed() and self.job.issues_[self.other].get('state') != 'closed',
            'the other card finished before the urgent fix: nothing shows the fix did not wait for it',
        )
        check(tasks.show(self.p.root, 'origin/main', 'src/export.txt') == 'fixed\n', 'the fix is not on main')
        looked = [
            r['user']['login'] for r in self.job.reviews(spec['number']) if r['user']['login'].startswith('bot-review')
        ]
        check(not looked, 'the urgent task was reviewed before it landed: %s: not built first' % looked)
        reviewed = any(
            r['state'] == 'APPROVED'
            and r['body'].startswith('Factory check: build_checker')
            and r['commit_id'] == build['head']['sha']
            for r in self.job.reviews(build['number'])
        )
        check(reviewed, 'the urgent fix was not reviewed after it was built')

    def urgent_pr(self):
        found = [p for p in self.job.prs if p['head']['ref'] == 'task/%d' % self.urgent]
        return found[-1] if found else None

    def a_judging_command_that_always_passes_is_refused(self):
        branch = 'task/%d.s' % self.other
        bad = self.bad_judge
        self.until('the judging command that always passes was not refused', lambda: self.gate(bad) == 'failure')
        why = self.job.status_of(bad, 'factory/grader')['description']
        check('judging command' in why, 'the spec was refused for another reason: %s' % why[:90])
        reviewed = [r for pr in self.job.prs_for_branch(branch) for r in self.job.reviews(pr['number'])]
        check(not any(r['commit_id'] == bad for r in reviewed), 'the spec with a judge that never fails was reviewed')
        self.until('the spec writer was not asked again', lambda: self.specs[self.other] >= 2)

    def a_card_whose_state_comment_was_deleted_is_held_in_words_and_nothing_runs_on_it(self):
        n = self.other
        self.until(
            'the card has no record to delete', lambda: any('factory-state' in c['body'] for c in self.job.comments(n))
        )
        ran = len([1 for _, br in self.runs if br.startswith('task/%d' % n)])
        self.job.comments_[n] = [c for c in self.job.comments_[n] if 'factory-state' not in c['body']]
        for _ in range(3):
            self.cycle()
        check(
            len([1 for _, br in self.runs if br.startswith('task/%d' % n)]) == ran,
            'an agent ran on a card whose record was deleted',
        )
        names = [x['name'] for x in self.job.issues_[n]['labels']]
        check('stage/human' in names, 'the card was not held: %s' % names)
        said = ' '.join(c['body'] for c in self.job.comments(n))
        check("part of this card's record was removed" in said, 'the card does not say its record was removed')

    def the_owner_clears_the_held_card_from_the_page(self):
        n, runner_login = self.other, self.rules['accounts']['runner']
        title = self.job.issues_[n]['title']
        self.until(
            'the page offers the owner nothing for a card held for a cut record', lambda: self.page_offers_title(title)
        )
        offered = self.offer('the held card', title=title)
        check(set(offered['values']) == {'retry', 'drop'}, 'the page offers %s' % offered['values'])
        misses = flow.read_state(self.job.comments(n), runner_login)[1].get('spec_fails', 0)
        self.record(offered, 'retry', '2030-01-01T12:15:00Z')
        self.until(
            "the owner's retry was not acted on",
            lambda: (
                not flow.removed_record(self.job.comments(n), runner_login, True)
                and 'stage/human' not in [x['name'] for x in self.job.issues_[n]['labels']]
            ),
        )
        after = flow.read_state(self.job.comments(n), runner_login)[1].get('spec_fails', 0)
        check(after >= misses, 'the retry gave back attempts: %d before, %d after' % (misses, after))

    def a_lesson_is_proposed_from_the_miss_two_cards_shared(self):
        for pr in self.job.prs:  # the stand-in lists a pull request's comments only once it has had one
            self.job.comments_.setdefault(pr['number'], [])
        text, report = lessons.propose(self.p.root, self.cfg, self.job)
        check(learn.lessons_problems(text) == [], 'the lessons file is not well formed')
        lines = [x for x in text.splitlines() if x.startswith('- ')]
        check(len(lines) == 1, 'expected one lesson, from the one miss two cards shared: %s' % lines)
        check(
            'accept' in lines[0] and learn.LESSON.match(lines[0]), 'the lesson is not about the missed test: %s' % lines
        )
        seen = learn.LESSON.match(lines[0]).group(3)
        check(
            seen == '#%d, #%d' % (self.card, self.card_b),
            'the lesson does not name the two cards that missed: %s' % seen,
        )

    def the_lesson_is_opened_as_a_card_and_a_pull_request_of_kind_lessons(self):
        with mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}):
            n = lessons.open_proposal(self.p.root, self.p.cfg(), self.job, out=lambda *_: None)
            again = lessons.open_proposal(self.p.root, self.p.cfg(), self.job, out=lambda *_: None)
        check(n, 'no card was opened for the proposed lesson')
        check(again == 0, 'the same proposal was opened a second time (card %s)' % again)
        pr = next((x for x in self.job.open_prs() if x['head']['ref'] == 'task/%d.l' % n), None)
        check(pr is not None, 'the lesson is not on the factory branch for its card')
        check(
            'lessons' in [x['name'] for x in self.job.issues_[n]['labels']], 'the card is not marked as a lessons card'
        )
        self.lesson_card, self.lesson_pr = n, pr

    def the_lesson_is_graded_read_by_the_checker_and_waits_for_the_owner(self):
        n, number = self.lesson_card, self.lesson_pr['number']
        self.until(
            'the grade did not pass the lesson',
            lambda: self.gate(self.job.pr(number)['head']['sha']) == 'success',
        )
        self.until('the checker did not read the lesson', lambda: self.ran('plan_checker', 'task/%d.l' % n))
        check('%d.l' % n not in self.landed(), 'the lesson landed without the owner')

    def something_said_to_the_team_becomes_a_requirement_the_owner_confirms(self):
        """Said at the command line, kept as an item, proposed by the one read-only run (a stand-in here), confirmed by
        the owner's press for exactly that proposal, opened as a plan change the owner approves like any other, and
        closed with the requirement it became."""
        from inbox import command, propose, store

        said = 'Exports can be cancelled while they run.'
        proposal = {'kind': 'new requirement', 'reqs': [], 'text': 'an export can be cancelled', 'conflicts': []}
        with mock.patch.object(propose, 'classifier', lambda cfg, root=None: lambda row: dict(proposal)):
            code, _ = command.command(self.job, self.p.cfg(), self.p.root, said.split())
            check(code == 0, 'the command did not keep what was said')
            (item,) = [r for r in store.items(self.job, self.p.cfg()) if r['state'] != 'closed']
            offers = lambda: [  # noqa: E731
                w for w in self.page_data()['waiting'] if w['item'].startswith('inbox/%d/' % item['n'])
            ]
            self.until('the page did not offer the owner the item', lambda: len(offers()) == 1)
            check('approve' in offers()[0]['values'], 'the page does not offer approve for the item')
            self.record(offers()[0], 'approve', '2030-01-01T13:00:00Z')
            plan_change = lambda: [  # noqa: E731
                x for x in self.job.open_prs() if x['head']['ref'].endswith('.p')
            ]
            self.until("the owner's yes did not open a plan change", lambda: len(plan_change()) == 1)
            pr = plan_change()[0]
            card = int(pr['head']['ref'].split('/')[1].split('.')[0])
            self.until('the plan checker did not read it', lambda: self.ran('plan_checker', pr['head']['ref']))
            head = self.job.pr(pr['number'])['head']['sha']
            self.until('the page did not offer the plan change', lambda: self.page_has(version=head))
            self.record(self.offer('the plan change', version=head), 'approve', '2030-01-01T13:10:00Z')
            self.until('the plan change did not land', lambda: '%d.p' % card in self.landed())
            row = lambda: next(r for r in store.items(self.job, self.p.cfg()) if r['n'] == item['n'])  # noqa: E731
            self.until('the item did not close', lambda: row()['state'] == 'closed')
        check(row()['pointer'].startswith('requirement:R-'), 'the item closed with %r' % row()['pointer'])

    def the_owners_record_approves_the_lesson_and_it_lands_on_main(self):
        n, head = self.lesson_card, self.job.pr(self.lesson_pr['number'])['head']['sha']
        self.until('the page did not offer the lesson', lambda: self.page_has(version=head))
        offered = self.offer('the lesson', version=head)
        check(offered['item'].startswith('lessons/'), 'the page offers it as %s, not as a lesson' % offered['item'])
        self.record(offered, 'approve', '2030-01-01T12:30:00Z')
        self.until('the lesson did not land', lambda: '%d.l' % n in self.landed())
        on_main = tasks.show(self.p.root, 'origin/main', learn.LESSONS_FILE) or ''
        check('Next time I see' in on_main, 'the lessons file on main holds no lesson')

    def a_card_that_cannot_be_built_is_parked_and_the_owner_drops_it_by_the_record_the_page_offers(self):
        body = '## Goal\nUsers can import a report.\n\n## Acceptance\n- src/import.txt exists\n'
        self.stuck = max(self.job.issues_) + 1  # the stand-in's own numbering would reuse a hand-opened card's number
        self.job.add_issue(self.stuck, body, labels=('factory', 'kind/defect'), title='Import a report')
        title = self.job.issues_[self.stuck]['title']
        # it goes up the ladder first (the other model, the planning side's look); the owner is asked once it is parked
        self.until(
            'the card was not parked for the owner',
            lambda: (
                self.page_offers_title(title)
                and flow.read_state(self.job.comments(self.stuck), self.cfg['accounts']['runner'])[1].get('parked')
            ),
        )
        offered = self.offer('the parked card', title=title)
        check({'drop', 'more'} <= set(offered['values']), 'the page offers %s' % offered['values'])
        self.record(offered, 'drop', '2030-01-01T12:00:00Z')
        self.until('the choice was not acted on', lambda: self.job.issues_[self.stuck].get('state') == 'closed')
        names = [x['name'] for x in self.job.issues_[self.stuck]['labels']]
        check('dropped' in names, 'the card is closed but not marked dropped')
        self.cycle()
        check(not self.page_offers_title(title), 'the page still offers a choice on a dropped card')

    def the_lesson_that_landed_is_what_the_next_builder_is_told(self):
        """The miss was a build's (the gate refused its acceptance test), so the line is in the Build section: the
        builder is given it, the spec writer is not (the prompt itself is held through the runner's tick in
        tests/test_w21_lessons_drive.py)."""
        line = next(
            x
            for x in (tasks.show(self.p.root, 'origin/main', learn.LESSONS_FILE) or '').splitlines()
            if x.startswith('- ')
        )
        signal = learn.LESSON.match(line).group(1)
        check(signal in agents.lessons(self.p.root, self.cfg, 'builder'), 'the next builder is not told the lesson')
        check(
            signal not in agents.lessons(self.p.root, self.cfg, 'spec_writer'), "a spec writer is told a build's lesson"
        )

    def page_has(self, **match):
        return any(all(w.get(k) == v for k, v in match.items()) for w in self.page_data()['waiting'])

    def page_offers_title(self, title):
        return [w for w in self.page_data()['waiting'] if w['title'] == title]

    STEPS = [
        (set_up_answers_write_a_usable_config, ''),
        (the_plan_is_opened_as_a_pull_request_with_its_card, ''),
        (a_plan_with_an_open_question_is_refused_by_the_plan_check, ''),
        (the_owner_answers_the_question_and_the_fixed_plan_is_pushed, ''),
        (the_plan_checker_reads_the_plan_and_the_plan_waits_for_the_owner, ''),
        (the_owners_record_approves_the_plan_and_it_lands_on_main, ''),
        (the_queue_opens_the_card_for_the_first_task, ''),
        (a_hidden_check_is_copied_to_the_machine_and_stays_out_of_the_repository, ''),
        (the_spec_writer_writes_the_spec, ''),
        (a_spec_without_an_acceptance_test_is_refused_and_written_again, ''),
        (the_spec_is_checked_and_reviewed, ''),
        (the_spec_lands_on_main, ''),
        (the_builder_builds, ''),
        (a_build_that_fails_its_acceptance_test_is_stopped_by_the_gate, ''),
        (the_gate_passes_on_the_rebuilt_build, ''),
        (editing_the_runners_state_comment_to_zero_changes_nothing, ''),
        (the_build_is_checked, ''),
        (the_machine_waits_for_the_owners_record, ''),
        (a_change_waiting_for_the_owner_does_not_keep_the_machine_loop_awake, ''),
        (a_second_plan_adds_the_second_requirement_and_the_queue_opens_its_card, ''),
        (a_risky_card_needs_the_planning_sides_review_as_well_as_the_check, ''),
        (changing_one_requirement_sends_back_only_the_card_that_serves_it, ''),
        (the_owners_record_lands_the_card, ''),
        (a_planted_fault_is_caught_by_the_hidden_check_and_the_page_says_nothing, ''),
        (the_risky_card_lands_with_the_check_the_planning_sides_review_and_the_owner, ''),
        (the_card_is_closed_as_done, ''),
        (staging_verifies_the_landed_version, ''),  # a task is done when staging shows it working, not when it lands
        (the_page_shows_it_done, ''),
        (the_owner_promotes_it_to_production, ''),
        (an_urgent_fix_nobody_planned_is_sorted_built_first_reviewed_after_and_lands, ''),
        (a_judging_command_that_always_passes_is_refused, ''),
        (a_card_whose_state_comment_was_deleted_is_held_in_words_and_nothing_runs_on_it, ''),
        (the_owner_clears_the_held_card_from_the_page, ''),
        (a_lesson_is_proposed_from_the_miss_two_cards_shared, ''),
        (the_lesson_is_opened_as_a_card_and_a_pull_request_of_kind_lessons, ''),
        (the_lesson_is_graded_read_by_the_checker_and_waits_for_the_owner, ''),
        (the_owners_record_approves_the_lesson_and_it_lands_on_main, ''),
        (a_card_that_cannot_be_built_is_parked_and_the_owner_drops_it_by_the_record_the_page_offers, ''),
        (the_lesson_that_landed_is_what_the_next_builder_is_told, ''),
        (something_said_to_the_team_becomes_a_requirement_the_owner_confirms, ''),
        (an_infrastructure_change_is_planned_approved_twice_applied_once_and_drift_opens_one_card, ''),
        (an_infrastructure_apply_with_the_folder_of_this_computer_lost_is_refused_not_guessed, ''),
        (a_record_nobody_signed_and_a_signed_one_with_the_owners_mark_are_refused, ''),
    ]


def __getattr__(name):  # the half-built project's walk lives in walk_old and loads when it is first asked for
    if name == 'HalfBuilt':
        from walk_old import HalfBuilt

        return HalfBuilt
    raise AttributeError(name)
