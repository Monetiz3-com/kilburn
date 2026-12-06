"""setup: a guided, interactive way to write .factory/config.json. It asks each question with a default, checks
every answer, shows what it will write, and writes only on a yes. Answers can also come from a JSON file
(`setup --answers FILE`) so a script or a test gives the same result as a person at a terminal."""

import contextlib
import difflib
import json
import os
import re
import shlex
import tempfile
from pathlib import Path

from adoption import toolprofile
from chatstart import answers as chat_said
from chatstart import arrangement, endings, filesafe, handoff, setupsays, warning
from chatstart.decided import decided_lines
from freshstart import account as accounts_table
from freshstart import chatside, deploysigns, duties, grade, madeby, older
from freshstart import repo as repo_words
from freshstart.existing import ask_existing
from freshstart.outside import (  # noqa: F401  (what set-up would write and keep for the owner, said in words)
    OWNER_BEGIN,
    OWNER_END,
    admin_file,
    admin_items,
    owner_block,
    touch_lines,
)
from freshstart.signscan import waiting
from hostos import procs
from management import copyroom
from planning.formatting import format_file
from projectasks import personal, projectqs, testsfound
from protection import keys
from readers import buildtools
from readers.buildtools import (
    build_tool,
    module_dirs,
    one_test_cmd,
    setup_command,
)  # (their home: what a project's files hold)
from reporting import buildsays
from setupguard import guard
from teampack import profilesays

from sfk import adapters, approvals, gates, leaks, plan, sandbox, setupstops, tasks, words
from sfk import answers as answers_kept
from sfk.common import (
    DEFAULTS,
    LOGIN_ENV,
    REPO_NAME,
    FactoryError,
    config_path,
    config_problems,
    git,
    load_config,
    merge,
    need_terminal,
    own_keys_in,
    with_env_logins,
)
from sfk.common import run as run_command
from sfk.github import GitHub
from sfk.learn import LESSONS_TEMPLATE
from sfk.services import name_problem

from . import choose, firstrun, setup
from . import publish as publishing
from .install import Journal, broken_checks, check_results, put_back_message, set_up_as_existing, undone, with_block

FAMILIES = {'claude': ['claude', '-p', '--output-format', 'json'], 'gpt': ['codex', 'exec', '-']}
TOOL_FAMILY = {'codex': 'gpt', 'claude-code': 'claude', 'claude code': 'claude'}  # the tool's name is the family's too
FAMILY_TOOL = {'claude': 'claude', 'gpt': 'codex'}  # the family a model is, as the chat's own tool is named
ACCOUNT_KEYS = ('builder', 'reviewer', 'reviewer2')
ENVIRONMENTS = ('staging', 'production')
# the language of a new project's starter -> the command that runs its test
NAMES = {'python': 'Python', 'typescript': 'TypeScript'}  # the language of a starter, as an owner writes it
STARTERS = {'python': 'python3 -m unittest discover -s tests', 'typescript': 'npm test'}
# the seed list of risky paths for a project that has none yet (sign-in, secrets, payments, billing, migrations,
# deploy files, public interfaces); a label adds review, nothing removes it
RISK_SEED = {
    '**/signin*': 'security',
    '**/login*': 'security',
    '**/secrets*': 'security',
    '**/payments/**': 'spend',
    '**/billing/**': 'spend',
    '**/migrations/**': 'database',
    'deploy/**': 'ci',
    '**/api/public/**': 'access',
}
PLAN_TEMPLATES = (
    ('requirement.md', 'docs/plan/requirement.md'),
    ('prd.md', 'docs/program/PRD.md'),
    ('wave-1.json', 'docs/plan/wave-1.json'),
)


# The questions an owner is always asked, in words an owner can answer. Every other key is answered by the kit from
# what it finds (or its default) and said in the summary; it is asked only when nothing usable is found. What needs
# whoever administers GitHub is collected by `Asker.later` and shown once, at the end.
ASKED = frozenset(
    (
        'builder',
        'reviewer',
        'owners',
        'mode',
        'where',
        'sandbox_runtime',
        'sandbox_image',
        'deploy_vouch',
        'about',
        'one_family_ok',
        'reach_here',
        'revise',
        'write',
        'publish',
        'gates_unproven_ok',
        'deploy_goes_live',
        'private_names',
        'tool',
        'destructive_reach',
    )
)
CODE = frozenset('py js jsx ts tsx java kt scala go rb rs cs cpp c h php swift sh sql'.split())
BUILD_FILES = frozenset(
    'package.json pyproject.toml setup.py setup.cfg requirements.txt pom.xml build.gradle build.gradle.kts '
    'build.sbt cargo.toml go.mod gemfile composer.json makefile'.split()
)
OURS = ('.factory/', '.claude/', '.codex/', '.github/', 'docs/', 'node_modules/')


def detect_project(root):
    """('existing' or 'new' or '', what was seen in words): from the commits, the source files and the build files of
    the repository. '' when it cannot tell: a repository with no code and a long history."""
    listing = ['git', '-C', str(root), 'ls-files', '--cached', '--others', '--exclude-standard']
    files = run_command(listing).stdout.split()  # an old folder that was never committed counts too
    code = [f for f in files if f.rsplit('.', 1)[-1].lower() in CODE and not f.startswith(OURS)]
    build = [f for f in files if f.rsplit('/', 1)[-1].lower() in BUILD_FILES]
    n = run_command(['git', '-C', str(root), 'rev-list', '--count', 'HEAD']).stdout.strip() or '0'
    seen = '%s commit%s, %d file%s with a code ending%s' % (
        n,
        's' * (n != '1'),
        len(code),
        's' * (len(code) != 1),
        ', a build file (%s)' % build[0] if build else '',
    )
    if code or build:
        return 'existing', 'I found %s here, so I treat this as an existing project.' % seen
    if int(n) <= 3:
        return 'new', 'I found %s here, so I treat this as a new project.' % seen
    return '', 'I found %s here and cannot tell whether it holds work you want to keep.' % seen


BLANK_ASKS = 50  # a person who presses Enter this often is not there: a script or a stuck key, not an answer


class Asker:
    """One question at a time. `answers` (a dict) answers by key without asking; otherwise `ask` is called with the
    prompt, but only for the keys in ASKED, or when the kit's own answer (the default) is not usable. A blank reply
    takes the default (where `blank` is given, a blank reply typed at the terminal is no answer: `blank` is said and the
    question is asked again); a single '-' clears it (an optional answer becomes empty). A wrong reply is said and asked
    again, at most three times."""

    def __init__(self, ask=input, out=print, answers=None, file=False):
        self.ask, self.out, self.answers, self.file = ask, out, answers, file
        self.revised = set()  # the keys the owner asked to be asked about again
        self.vouched = False  # the owner typed their own check over a scan that was cut
        self.empty_said = []  # the line of the guards left empty, as last said
        self.names, self.typed = [], set(chat_said.TYPED)  # a file never gives the owner's own words: those are typed
        self.admin = []  # what whoever administers GitHub must do or give: shown once, at the end
        self.prompts = {}  # the words each question was asked in, for the summary of what a file left out
        self.asked, self.defaulted = set(), set()  # the keys the owner was asked; those a file left out (own answer)
        self.given, self.extra = {}, set()  # what the owner answered; the keys the owner asked to be asked about again
        self.dry, self.reaches = False, None  # a look that keeps nothing; what tells whether GitHub can be reached
        self.gh, self.first, self.personal = (
            None,
            False,
            False,
        )  # the clients set-up reads GitHub with; the first commit the owner wants
        self.old = {}  # the values an older install's file holds: shown beside each question, never taken
        self.cmd = 'setup'  # the command the owner typed: the prefix of a refusal

    def text_of(self, key, raw, prompt):
        """An answer of a file as the text the questions read. A list of text is its items joined by the separator
        the question reads (semicolons for commands and services, commas for the rest); an item that holds that
        separator is refused, since it would be read as two. A value of another kind than the key takes is refused."""
        many = key in LIST_KEYS
        if isinstance(raw, list) and all(isinstance(x, str) for x in raw):
            if not many:
                raise FactoryError(
                    '%s: the answer "%s" takes one piece of text, not a list (the keys that end in _cmd take one '
                    'command each): give the text' % (self.cmd, key)
                )
            sep = ';' if key in SEMICOLON else ','
            if clash := next((x for x in raw if sep in x), None):
                raise FactoryError(
                    '%s: the answer "%s" has an item with a "%s" in it (%r), which would be read as two: give it as '
                    'separate items, or without it' % (self.cmd, key, sep, clash[:60])
                )
            return (sep + ' ').join(x.strip() for x in dict.fromkeys(raw) if x.strip())
        if isinstance(raw, (list, dict)) or (many and isinstance(raw, (bool, int, float))):
            kind = {dict: 'a table', list: 'a list that holds more than text', bool: 'true or false'}.get(
                type(raw), 'a number'
            )
            raise FactoryError('%s: the answer "%s" must be text, or a list of text; it is %s' % (self.cmd, key, kind))
        return raw

    def later(self, *what):
        self.admin += [w for w in dict.fromkeys(what) if w not in self.admin]

    def guards(self, *what):
        """The guards left empty, said once with the final count: a second round of questions replaces the first's."""
        self.admin = [w for w in self.admin if w not in self.empty_said]
        self.empty_said = list(what)
        self.later(*what)

    def __call__(self, key, prompt, default='', check=None, blank=None):
        typed = key in self.typed or key.startswith(chat_said.KEPT_RULE)
        by_file = self.answers is not None and not (self.file and typed)  # a typed key is asked at the terminal
        if not by_file and key in self.given and (key not in self.extra or typed and key not in self.revised):
            return self.given[
                key
            ]  # asked before, in the first round: the owner is not asked twice (a typed yes stands)
        if not by_file and key not in ASKED and key not in self.extra:  # the kit answers, when it can
            quiet = '' if default in (None, '-') else str(default)
            if not (check and check(quiet)):
                return quiet
        if typed and not by_file and self.ask is input:
            need_terminal()  # the owner's own words are typed at a terminal: a pipe is refused
        for _ in range(3):
            if by_file:
                self.defaulted |= {key} - set(self.answers)
                self.prompts[key] = prompt
                raw = self.answers.get(key, default)
                raw = default if raw is None else raw
                raw = '' if raw == '-' else raw
                raw = self.text_of(key, raw, prompt)
            else:
                shown = (' [%s]' % default if default != '' and not blank else '') + older.beside(self.old, key)
                for _blank in range(BLANK_ASKS):  # Enter alone, where `blank` is given, asks again: it is no try used
                    try:
                        raw = (
                            self.ask('%s%s: ' % (prompt, shown)).encode('utf-8', 'replace').decode().strip()
                        )  # text, whatever was typed
                    except EOFError:
                        raise FactoryError(
                            'setup: input ended before "%s" was answered: set-up asks at a terminal, run it there'
                            % prompt[:80]
                        ) from None
                    raw = raw or (self.given.get(key) if typed else '')  # Enter keeps a typed yes of this run
                    if raw or not blank:
                        break
                    self.out('  %s' % blank)
                else:
                    raise FactoryError('setup: nothing was typed to "%s" in %d tries' % (prompt[:80], BLANK_ASKS))
                raw = raw or default
            if raw == '-':
                raw = ''
            why = check(raw) if check else None
            if why is None:
                if not by_file:
                    self.given[key] = raw
                    self.asked.add(key)
                    self.extra.discard(key)
                return raw
            self.out('  %s' % why)
            if by_file:
                asked = re.split(r'[?(:;]', prompt)[0].strip()  # the question in the owner's words, then the file's key
                raise FactoryError('%s: %s (answer "%s"): %s' % (self.cmd, asked, key, why))
        said = prompt if len(prompt) < 120 else prompt[:117] + '...'
        raise FactoryError('%s: no usable answer to "%s" after three tries: %s' % (self.cmd, said, why or 'none given'))


def clean_working_copy(journal, out):
    """The pull request brings these files: none that set-up wrote is left here to be refused at the next pull."""
    guard.kept_yes()  # what the owner typed a yes to (the two marker lines in their own document) stays
    journal.undo()
    journal.leftovers(out)  # and what changed meanwhile that is not set-up's: said, never touched


def _minutes(v):
    try:
        return None if float(v) > 0 else 'give a number of minutes above zero'
    except ValueError:
        return 'give a number of minutes above zero'


def _key_problem(v, root):
    """Why the answer cannot be the owner's public key on the machine path, or None. It is required there."""
    from sfk import approvals

    if not v:
        return (
            "the machine path needs the owner's public key: without it no approval can be believed. Give the path of "
            'the key file, kept outside the repository'
        )
    why = approvals.key_problem({'approval_public_key': v, 'checks_on': 'machine'})
    if why:
        return why
    try:
        Path(v).resolve().relative_to(Path(root).resolve())
    except ValueError:
        return None
    return 'the key is inside the repository: keep it outside, where the machine reads it'


def _family(v):
    """The model family an answer names: the family itself, or the name of its tool (codex, claude-code)."""
    return TOOL_FAMILY.get(str(v).strip().lower(), str(v).strip().lower())


def _choice(options):
    return lambda v: None if str(v).lower() in options else 'answer one of: %s' % ', '.join(options)


def _typed_or_empty(v):
    return None if str(v) == '' or choose.typed(v) else 'type exactly: %s, or press Enter to skip' % choose.CONFIRM


def signed_in_login():
    """The GitHub login this computer is signed in as ('' when it cannot be told): the default for the runner."""
    r = run_command(['gh', 'api', 'user', '--jq', '.login'])
    return r.stdout.strip() if r.returncode == 0 else ''


def _login(required, taken, role='account'):
    def check(v):
        v = str(v)
        if not v:
            return chat_said.unknown_login(role) if required else None
        if not re.fullmatch(r'(?=[^\[]{1,39}(\[bot\])?$)[A-Za-z0-9]+(-[A-Za-z0-9]+)*(\[bot\])?', v):
            return 'give the GitHub login only (letters, digits, dashes), not an email, a URL or a repository name'
        if v.lower() in taken():
            return chat_said.ROLE_CLASH
        return None

    return check


def _owners_problem(value, agents=()):
    """The rule for the name the owner approves under, as set-up asks it (the same rule holds when a record is made or
    read: `approvals.who_problem`, and the doctor reads it in `setup.merge_checks`): None when `value` names at least
    one owner and none of the names is an account an agent uses (an agent's account is never the owner)."""
    names = [x.strip() for x in str(value).split(',') if x.strip()]
    if not names:
        return (
            'someone has to approve: give the name each person who approves signs in with on the approval page, '
            'separated by commas'
        )
    if any(' ' in x for x in names):
        return (
            'give each name as the owner signs in with it on the approval page, with no spaces, separated by commas%s'
            % (' (for example: %s)' % chat_said.suggest_owner(value) if chat_said.suggest_owner(value) else '')
        )
    roles = {str(k).lower(): v for k, v in dict(agents).items()}  # login -> the roles it holds (a set of logins: none)
    clash = [x for x in names if x.lower() in roles]
    return chat_said.owner_clash(clash[0], roles[clash[0].lower()]) if clash else None


YES_NO = chat_said.check
SEMICOLON = ('project_checks', 'agent_scripts_no', 'services')  # answers whose items are told apart by a semicolon
LIST_KEYS = {  # the answers that are lists of names, paths or commands (every other answer is one piece of text)
    *(k for k, v in DEFAULTS.items() if isinstance(v, list) and not k.endswith('_cmd') and k != 'approval_sync'),
    *SEMICOLON,
    'private_names', 'risk_extra', 'test_services',
}  # fmt: skip


def _count(v):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return 'answer a whole number'
    return None if 1 <= n <= 16 else 'answer a number from 1 to 16'


def _command(v):
    try:
        parts = shlex.split(str(v))
    except ValueError as e:
        return 'not a command line: %s' % e
    return None if parts else 'a command is needed'


def _whole(lo, hi):
    def check(v):
        try:
            n = int(v)
        except (TypeError, ValueError):
            return 'answer a whole number'
        return None if lo <= n <= hi else 'answer a number from %d to %d' % (lo, hi)

    return check


def _optional_command(v):
    return None if not str(v).strip() else _command(v)


def parse_services(text):
    """[{name, for, environment, secret[, check]}] from `name|what for|environment|SECRET NAME[|check]; ...`.
    Raises ValueError with the reason. Only the NAME of a secret is ever taken, never its value."""
    out = []
    for item in [x for x in str(text).split(';') if x.strip()]:
        f = [x.strip() for x in item.split('|', 4)]
        if len(f) < 4 or not all(f[:4]):
            raise ValueError('each service is name|what for|staging or production|SECRET NAME[|check command]')
        if f[2] not in ENVIRONMENTS:
            raise ValueError('%s: the environment is staging or production' % f[0])
        why = name_problem(f[3])
        if why:
            raise ValueError('%s: %s' % (f[0], why))
        row = {'name': f[0], 'for': f[1], 'environment': f[2], 'secret': f[3]}
        if len(f) == 5 and f[4]:
            row['check'] = f[4]
        out.append(row)
    return out


def _services(v):
    try:
        parse_services(v)
    except ValueError as e:
        return str(e)
    return None


def _risk_extra(v):
    labels = {x.split('/', 1)[-1] for x in DEFAULTS['risk_labels']}
    for item in [x for x in str(v).split(',') if x.strip()]:
        glob, _, label = item.strip().partition('=')
        if not glob or label.strip() not in labels:
            return 'give glob=label with a label from: %s' % ', '.join(sorted(labels))
    return None


def _yes(v):
    return chat_said.yes(v) is True


def interview(root, asker, current):
    """The questions, in order. Returns (config to write, logins kept on this machine)."""
    a, cfg = asker, merge(DEFAULTS, current)
    a.out('Kilburn set-up. I ask only what you can answer; the rest I work out from your project and tell you.\n')
    login = a.login = signed_in_login()
    setupsays.opening(a.out, current, login, given=a.answers)
    known = cfg['test_cmd'] or one_test_cmd(root, find_gates(root)) or firstrun.unittest_command(root)
    for line in older.costs(root, dict(cfg, test_cmd=known)):  # what it takes, said before the first question
        a.out(line)
    here = current.get('repo') or setup.detect_repo(root)
    repo = a(
        'repo', firstrun.repo_prompt(here), here, lambda v: None if REPO_NAME.fullmatch(str(v)) else firstrun.REPO_BAD
    )
    repo_words.stop(root, current.get('repo') or '', repo, a.out)  # what was said, against the settings and the folder
    chatside.same_repository(a, root, repo)  # the remote is the repository named: the owner types the yes
    a.dry = a.dry or bool(a.reaches and (why := a.reaches(repo))) and firstrun.stuck(a, why)
    setupsays.names_asked(a)
    chat_tool = chatside.tool_answer(a, cfg.get('chat_family') or '')  # which tool this chat is, as it is stated
    fams = sorted(FAMILIES)
    sec = cfg['models']['secondary']['family']
    builder_family = a(
        'builder_model',
        'Model that writes specs and builds code (%s)' % '/'.join(fams),
        sec,
        lambda v: _choice(fams)(_family(v)),
    )
    builder_family = _family(builder_family)
    other = [f for f in fams if f != builder_family][0]
    pri = cfg['models']['primary']['family']
    reviewer_family = a(
        'reviewer_model',
        'Model that reviews specs and code (%s)' % '/'.join(fams),
        pri if pri != builder_family else other,
        lambda v: _choice(fams)(_family(v)),
    )
    reviewer_family = _family(reviewer_family)
    two = True
    if reviewer_family == builder_family:
        a.out("  one family builds and reviews: a model then grades its own family's work")
        two = not _yes(a('one_family_ok', 'Allow one model family for both (y/n)', 'n', YES_NO))
        if two:
            raise FactoryError('setup: pick a different reviewing model, or allow one family')

    def cmd_of(side, fam):
        now = cfg['models'][side]
        keep = now.get('command') if now.get('family') == fam else FAMILIES[fam]
        return shlex.split(
            a(
                '%s_command' % ('builder' if side == 'secondary' else 'reviewer'),
                'Command that runs the %s model (prompt on stdin)' % fam,
                shlex.join(keep),
                _command,
            )
        )

    sec_cmd = cmd_of('secondary', builder_family)
    pri_cmd = cmd_of('primary', reviewer_family)

    logins = {}

    def taken(skip):  # two accounts, asked after the reviewer: the lander is account two, so it may be the reviewer
        return {v.lower() for k, v in logins.items() if k != skip and v and (skip, k) != ('reviewer', 'merger')}

    before = {**dict(a.old.get('accounts') or {}), **dict(current.get('accounts') or {})}  # an older file's, or ours
    landed_before = str(before.get('merger') or '').lower()  # the account that landed work before this run
    old_acc = a.old.get('accounts') if a.answers is None and isinstance(a.old.get('accounts'), dict) else {}
    acc_now = {k: cfg['accounts'].get(k) or old_acc.get(k, '') for k in {*old_acc, *cfg['accounts']}}  # proposed, typed
    land_now = (
        acc_now.get('merger')
        or os.environ.get(LOGIN_ENV['merger'], '')
        or ('' if cfg.get('mode') == 'real' else login or (a.answers or {}).get('runner', ''))
    )
    if land := chat_said.landing_words(land_now):  # the account that lands work comes first: with none, real work waits
        a.out(land)
    lander = logins['merger'] = a(  # landing is under the lander's identity (the machine's or the owner's login)
        'merger',
        "The account or app that lands work (the machine's own identity, or the one this computer's merge job uses)",
        land_now,
        _login(True, lambda: taken('merger'), 'account that lands work'),
    )
    for key, prompt, required in (
        (
            'builder',
            'The GitHub name of the account the builder AI uses. The factory needs two separate accounts, one that '
            'writes the code and one that reviews it, so that neither checks its own work; they may be accounts you '
            'already have',
            True,
        ),
        (
            'reviewer',
            'The GitHub name of the second account, the one the reviewing AI uses (it must differ from the first)',
            True,
        ),
        ('reviewer2', "Second reviewer login for risky changes ('-' for none: an owner approves instead)", False),
    ):
        logins[key] = a(
            key,
            prompt,
            acc_now.get(key) or os.environ.get(LOGIN_ENV[key], ''),
            _login(required, lambda k=key: taken(k), key),
        )
    a.extra.add('accounts_pool')  # asked once the reviewer's login is known
    pooled = bool(logins.get('reviewer')) and _yes(a('accounts_pool', keys.QUESTION, 'n', YES_NO))
    if not pooled and logins['reviewer'] and logins['reviewer'].lower() == lander.lower():
        raise FactoryError('setup: ' + chat_said.ROLE_CLASH)
    runner_login = a(
        'runner',
        'The GitHub name you are signed in with on this computer (the factory could not read it)',
        acc_now.get('runner') or login,
        lambda v: (
            None
            if v
            else 'the login the runner acts as is needed: set-up cannot finish without it, because the status page '
            'reads what each card waits for through that account'
        ),
    )

    def where_check(v):  # set-up always lands through the merge job, which reads the accounts from the config on main
        why = _choice(['config', 'machine'])(v)
        if why is None and str(v).lower() == 'machine':
            return 'the merge job reads the accounts from the config on main, so answer config'
        return why

    a(
        'logins_in',
        'Keep the logins in the committed config, or only on this machine (config/machine)',
        'config',
        where_check,
    )
    parallel = int(a('parallel', 'How many cards may be worked on at once', str(cfg['parallel']), _count))
    agents_now = {}  # login -> the roles an AI holds with it: not the owner's own sign-in (the runner), and not, in a
    practice_now = cfg.get('mode') != 'real' and (a.answers or {}).get('mode', 'practice') != 'real'
    for role, who in [*logins.items(), *(acc_now or {}).items()]:  # pool of two, the reviewer and the lander
        if who and role != 'runner' and not (pooled and role in ('reviewer', 'merger')):
            agents_now.setdefault(str(who).lower(), []).append(role)
    own = str(lander).lower()  # in practice the owner's own sign-in may land work, and approve too
    if practice_now and own == str(runner_login).lower() and agents_now.get(own) == ['merger']:
        del agents_now[own]
    for o in [o for o in cfg['owners'] if o.lower() in agents_now][:1]:  # an older settings file: said once, then asked
        a.out(_owners_problem(o, agents_now))
    owners_raw = a(
        'owners',
        projectqs.owner_ask(login),
        ','.join(o for o in cfg['owners'] if o.lower() not in agents_now)
        or (login if login.lower() not in agents_now else ''),
        lambda v: _owners_problem(v, agents_now),
    )
    history = older.has_history(root) and not cfg.get('mode')  # a project with history gets no practice default
    if history:
        a.out(older.history_words(root))
    a.out(warning.NOT_REAL)  # said where the mode is chosen, whoever runs set-up
    mode = a(
        'mode',
        'Is this a practice project or real work? Practice: the AIs run as you on this computer, so use it only for '
        'something you can afford to lose. Real: work on a real project; next you choose where its agents run, in a '
        "container (which holds a copy of the tool's sign-in and nothing else of yours) or on this computer (with your "
        "account's reach). Answer practice or real",
        cfg.get('mode') or ('' if history else 'practice'),
        _choice(['practice', 'real']),
    ).lower()
    mode, understood = warning.understood(a, mode, cfg.get('real_understood'))  # real: the owner's typed yes
    where, box = '', {}
    here = cfg.get('sandbox') or {}  # the owner's recorded word on main (a container, or this computer) is kept
    if (
        mode == 'real' and not here.get('runtime') and here.get('where') != 'this-computer'
    ):  # none: this computer is offered
        where = a('where', choose.SAY + ', or press Enter to set up a container instead', '', _typed_or_empty)
        a.out(choose.RECORDED if where else choose.CONTAINER)
        box = {} if where else projectqs.container(a)  # no container named, none chosen to go without: named now
    a.out(chat_said.mode_line(mode, 'mode' in a.asked))  # the mode and where agents run, said together
    if (
        mode != 'real'
        and own == str(runner_login).lower()
        and own in {x.strip().lower() for x in str(owners_raw).split(',')}
    ):
        a.out(chat_said.PRACTICE_OWN % lander)  # the one login lands and approves: said plainly, and for practice only
    landing = logins['reviewer'] if pooled else lander  # with two accounts, account two lands: the lander named is moot
    if mode == 'real' and landing.lower() == runner_login.lower():  # the question came before the mode: asked again
        if a.answers is None and not pooled:  # a person at a terminal, who has not been asked for real work yet
            lander = logins['merger'] = a('merger_real', chat_said.LANDER_REAL, '', _login(True, lambda: (), 'lander'))
        if pooled or lander.lower() == runner_login.lower():
            raise FactoryError(chat_said.POOL_OWN if pooled else chat_said.LANDER_OWN)
    for role in ('builder', 'reviewer', 'reviewer2'):  # in real work no account an agent holds is the owner's own
        if mode == 'real' and logins[role] and logins[role].lower() == runner_login.lower():
            raise FactoryError(chat_said.AGENT_OWN % role)
    models = {
        'primary': dict(family=reviewer_family, command=pri_cmd),
        'secondary': dict(family=builder_family, command=sec_cmd),
    }
    live = chatside.deploy_answer(a, root)  # does a merge build or go live by itself (not sure counts as yes)
    said = dict(deploy_goes_live=live, mode=mode, chat_family=chat_tool, require_two_families=two, models=models)
    if mode == 'practice' and setupstops.may_go_live(
        dict(cfg, deploy_goes_live=live), root
    ):  # refused now, not at Write
        raise FactoryError(  # with the stop for a job no tool may run, in the same message: the ways clear both
            'setup: '
            + repo_words.practice_stop(dict(cfg, **said), root)
            + chat_said.AGAIN * (a.answers is not None)
            + arrangement.also(dict(cfg, **said), root, a.answers is not None)
        )
    unasked = 'destructive_reach' not in (a.answers or {}) and arrangement.asks_reach(
        merge(DEFAULTS, dict(cfg, **said, destructive_reach='')), root
    )  # where set-up would stop for the guard it asks the one question below, with what was found: not this one first
    reach = '' if unasked else chatside.reach_answer(a)  # can its commands reach a cloud account (not sure = yes)
    gate_list = cfg.get('gates') or find_gates(root)
    if unlisted := unlisted_builds(root, cfg):  # one gate, and the folders it may not test said
        a.out(unlisted_sentence(unlisted))
    list(map(a.out, testsfound.said(root, gate_list)))  # what was found and no gate runs, and the lock files: said
    if len(gate_list) > 1:  # one gate per build tool: found in the project's files, so the owner is asked nothing
        a.out(
            'I found %d build tools (%s); each is checked by its own gate.%s'
            % (len(gate_list), ', '.join(g['name'] for g in gate_list), profilesays.wide_sentence(gate_list))
        )
        test_cmd = cfg['test_cmd'] or ' && '.join(  # each command in its own shell: every `cd` starts from the root
            '(%s)' % x for g in gate_list for x in (g['setup_cmd'], g['cmd']) if x
        )
    else:
        one, gate_list = gate_list, []  # a project of one build tool keeps its one command, unless the repository holds
        found = cfg['test_cmd'] or one_test_cmd(root, one) or firstrun.unittest_command(root)
        lost = not found and a.answers is None and project_has_code(root)  # a project with code and no way to run it
        test_cmd = a(  # a launcher of that tool, or its build names the sub-project: the gate then carries it
            'test_cmd',
            firstrun.NO_RUNNER if lost else "Test command the gate runs ('-' for none)",
            found,
            lambda v: firstrun.NO_RUNNER_BAD if lost and not v else None,
        )
        gate_list = (
            [dict(one[0], cmd=test_cmd, setup_cmd='')]
            if one and test_cmd and (one[0].keys() & {'launcher', 'module'})
            else []
        )
    if not test_cmd and project_has_code(root):
        a.later(
            'Tell the factory the command that runs the tests of this project (an engineer knows it): without it '
            'nothing can be proven before work lands.'
        )
    folders = [Path(root) / g['paths'][0].removesuffix('**').rstrip('/') for g in gate_list] or [Path(root)]
    found_setup, notes = setup_command(root)[0] if not gate_list else '', set()
    for folder in folders:  # what a fresh copy needs before its tests can start: found, or said for the administrator
        notes.add(setup_command(folder)[1])
        for line in filter(None, buildsays.odd_ids(folder) + [buildsays.unseen_note(folder)]):
            a.later(line)
    for note, line in (
        ('jvm', 'Give the build tool a folder where it keeps what it downloads, so the checks do not fetch it again.'),
        (
            'unknown',
            "Tell the factory the command that installs this project's packages before its tests run (an engineer "
            'knows it): without it a fresh copy of the project cannot run its tests.',
        ),
    ):
        if note in notes:
            a.later(line)
    grade_setup = a(
        'grade_setup_cmd',
        "Command that installs the project's packages before its tests run ('-' for none)",
        cfg.get('grade_setup_cmd') or found_setup,
        _optional_command,
    )
    format_cmd = a(
        'format_cmd',
        "Command that formats a file the way your own checks want it ('-' for none; I looked in your project's files)",
        cfg.get('format_cmd') or find_formatter(root),
    )
    found_start, found_stop = find_servers(root)
    needs_servers = bool(found_start or cfg.get('gate_servers'))
    gate_start = gate_ready = gate_stop = ''
    gate_minutes = cfg.get('test_timeout_minutes')
    if needs_servers:  # the project's own files show its tests need servers: ask in words how to start and stop them
        gate_start = a(
            'gate_server_start',
            'Your tests need servers running (I found them in your project). The command that starts them '
            "('-' for none)",
            found_start,
        )
        gate_ready = a(
            'gate_server_ready',
            "A command that ends with exit 0 once they are up ('-' when starting them waits until they are)",
            'true',
        )
        gate_stop = a('gate_server_stop', "The command that stops them again ('-' for none)", found_stop)
        gate_minutes = int(
            a(
                'test_timeout_minutes',
                'How many minutes your tests may take, servers included, before they count as too slow',
                str(cfg.get('test_timeout_minutes') or 30),
                _minutes,
            )
        )
    found_kind, seen = detect_project(root)
    if (
        a.file and a.answers is not None and not a.answers.get('project') and not current.get('project')
    ):  # a chat's file: never a kind chosen for the owner
        raise FactoryError('setup: ' + chat_said.NEEDS_PROJECT + ' (I found: %s)' % seen)
    if not current.get('project'):
        a.out(seen)
    project = a(
        'project',
        'Does this repository already hold work you want to keep? Answer existing if it does, new if it is empty',
        current.get('project') or found_kind,
        _choice(['new', 'existing']),
    ).lower()
    if project == 'existing' and not older.commits(root):  # the code map reads a commit: an empty repository has none
        raise FactoryError(chat_said.NO_COMMIT)
    existing = (
        ask_existing(a, dict(cfg, grade_setup_cmd=grade_setup, repo=repo, test_cmd=test_cmd), root)
        if project == 'existing'
        else {}
    )
    for x in existing.get('old_agent_accounts', []):  # asked after the owners: checked below
        agents_now.setdefault(x.lower(), ['old agent'])
    language = None
    if project == 'new' and found_kind == 'existing':  # said new, but code is here: no starter is ever written over it
        a.out('There is code in this repository, so I write no starter code into it.')
    elif project == 'new':  # a new repository has no tests: set-up writes a small starter in this language
        language = a(
            'language', 'Language for the starter project (%s)' % '/'.join(STARTERS), 'python', _choice(list(STARTERS))
        ).lower()
        if not test_cmd:
            test_cmd = STARTERS[language]
    about = ''
    if project == 'new' and plan.readme_problems(root):  # the plan is checked against a README that says something
        about = a(
            'about',
            'In one sentence, what is this project for? It goes in the README, which the first plan is checked against',
            '%s is built with Kilburn. Replace this line with what it is for.' % repo,
        )
    where_now = 'cloud' if cfg.get('checks_on') == 'machine' else 'computer'
    checks_on = a(
        'checks_on',
        'Where tests, merging and deploys run: this computer, or a checks machine in your cloud account '
        '(computer/cloud); say practice for a practice project on this computer, where the agents are not kept '
        'away from your approvals',
        where_now,
        _choice(['computer', 'cloud', 'runner', 'machine', 'practice']),
    ).lower()
    practice = checks_on == 'practice'  # only the owner's own answer writes `mode: practice`
    checks_on = 'machine' if checks_on in ('cloud', 'machine') else 'runner'  # the setting's own two values
    services = parse_services(
        a(
            'services',
            "Outside services, one per ';': name|what for|staging or production|SECRET NAME[|check command] "
            "(the secret's NAME only; '-' for none)",
            '; '.join(
                '|'.join(
                    [r['name'], r['for'], r['environment'], r['secret']] + ([r['check']] if r.get('check') else [])
                )
                for r in cfg.get('services') or []
            ),
            _services,
        )
    )
    release_cmds = {
        key: a(key, "%s command ('-' for none)" % label, cfg.get(key, ''), _optional_command)
        for key, label in (
            ('staging_cmd', 'Staging deploy'),
            ('verify_cmd', 'Verify'),
            ('production_cmd', 'Production deploy'),
        )
    }
    risk_extra = a(
        'risk_extra',
        "Extra risky paths, comma separated as glob=label, added to the list kept ('-' for none)",
        '',
        _risk_extra,
    )
    limits = {
        key: int(a(answer, prompt, str(cfg[key]), _whole(1, hi)))
        for key, answer, prompt, hi in (
            ('max_failures', 'attempts', 'Attempts a card gets before the owner is asked', 20),
            ('max_review_rounds', 'review_rounds', 'Review rounds before the owner is asked', 20),
            ('wave_size', 'wave_size', 'Tasks in one wave', 20),
            ('lessons_max_lines', 'lessons_lines', 'Lines the lessons file may hold', 500),
        )
    }

    # the machine that lands work, and the commands and address the owner's day needs
    machine = checks_on == 'machine'
    clash = _owners_problem(
        ','.join(x for x in str(owners_raw).split(',')),
        agents_now,
    )
    if clash:  # the account that lands work is an agent too
        raise FactoryError('setup: What name will you approve under (answer "owners"): ' + clash)
    public_key = ''
    if machine:  # the machine believes an approval only when it checks against the owner's public key
        public_key = a(
            'approval_public_key',
            "The owner's public key file for approvals (an absolute path, outside the repository; the machine "
            'refuses every approval without it)',
            cfg.get('approval_public_key', ''),
            lambda v: _key_problem(v, root),
        )
    approve_url = ''
    if machine:  # the page's buttons post here; the cloud set-up prints it as ApprovalUrl
        approve_url = a(
            'approve_url',
            'The address the page buttons post to (the ApprovalUrl the cloud set-up printed; it starts with https://)',
            cfg.get('approve_url', ''),
            lambda v: None if re.fullmatch(r'https://[^\s"<>\']+', str(v)) else 'an https:// address is needed here',
        )
    approval_sync = []
    if machine:  # the owner's presses are written in the cloud: this command copies them to the machine's folder
        raw = a(
            'approval_sync',
            "Command that copies the owner's new approval records into the machine's folder ('{store}' stands for "
            'the folder). Without it a press on the page never reaches the machine',
            cfg.get('approval_sync') or '',
            lambda v: None if str(v).strip() and '{store}' in str(v) else 'the command must name {store}',
        )
        approval_sync = raw if isinstance(raw, list) else shlex.split(str(raw))
    org = projectqs.shape(a, repo, cfg)  # a person's own repository or an organisation's; an empty one's first commit
    secret_cmd = ''
    if services:
        secret_cmd = a(
            'secret_cmd',
            "Command that fetches a secret by name ('{name}' is the name; '-' if none yet: doctor keeps saying so)",
            cfg.get('secret_cmd', ''),
            _optional_command,
        )
    summary_cmd = a(
        'summary_cmd',
        "Command that sends the daily summary (it reads the text on its input; '-' for none)",
        cfg.get('summary_cmd', ''),
        _optional_command,
    )
    page_address = a(
        'page_address',
        "The web address of the status page, when it has one ('-' for none yet)",
        cfg.get('page_address', ''),
        lambda v: None if not v or str(v).startswith('https://') else 'a web address starts with https://',
    )
    out = dict(current)
    if mine := own_keys_in(current):  # a project's own keys are kept, said, and never read by the kit
        out['own_keys'] = sorted(set(current.get('own_keys') or []) | set(mine))
        a.out('Your project keeps these settings of its own (%s); the factory leaves them alone.' % ', '.join(mine))
        for k in mine:
            if near := difflib.get_close_matches(k, DEFAULTS, 1):
                a.out(
                    "%s looks like the factory's setting %s; the factory does not read it. If you meant the "
                    "factory's setting, change it and run set-up again." % (k, near[0])
                )
    out['repo'] = repo
    if setup.origin_is_folder(root):
        out['local_origin'] = True
    if (branch := current.get('main') or setup.detect_main(root)) not in ('', DEFAULTS['main']):
        out['main'] = branch  # the project's own default branch, found from origin
        a.out('Your main branch is %s, so I set it as the branch the factory reads.' % branch)
    out['models'] = models
    out['require_two_families'] = two
    if said := str((asker.answers or {}).get('chat_family') or current.get('chat_family') or '').strip().lower():
        out['chat_family'] = said  # as stated, case folded as the `tool` answer is; nothing said leaves the key out
    kept = {}
    accounts = dict(current.get('accounts') or {})
    accounts.update({key: logins[key] for key in ACCOUNT_KEYS})
    accounts['runner'] = runner_login
    out['accounts'] = accounts
    out['parallel'] = parallel
    out['owners'] = [x.strip() for x in str(owners_raw).split(',') if x.strip()]
    out['mode'] = mode
    if understood:
        out['real_understood'] = True  # the owner's typed yes to the warning
    if box:  # a container named in this run
        out['sandbox'] = dict(cfg.get('sandbox') or {}, **box)
    if where:  # the owner typed the words: recorded in the settings the owner approves
        out['sandbox'] = dict(cfg.get('sandbox') or {}, where='this-computer')
    out['test_cmd'] = test_cmd
    out['gates'] = gate_list
    if grade_setup:
        out['grade_setup_cmd'] = grade_setup
    if language:  # the starter this set-up writes
        found = {'ts-vitest' if language == 'typescript' else 'python-unittest'}
    else:
        found = {g['profile'] for g in gate_list} - {''} if gate_list else {toolprofile.detect_profile(root)} - {''}
    if not current.get('gate_profile'):  # an owner's own choice is never overwritten
        if found:
            out['gate_profile'] = sorted(found)[0] if len(found) == 1 else gate_list[0]['profile'] or sorted(found)[0]
        else:  # the files do not say which tool: the owner is asked once, and what is left is said
            shown = toolprofile.shows(root)
            told = ''
            if test_cmd and project_has_code(root):
                told = str(
                    a(
                        'gate_profile',
                        (
                            'The files show %d test tools (%s), so I could not tell which one the gate runs with'
                            % (len(shown), ', '.join(shown))
                            if shown
                            else 'I could not tell which test tool the project uses'
                        )
                        + '. Name it: %s. Press Enter to leave it, and the gate runs as python-unittest'
                        % ', '.join(TOOLS),
                        '',
                        lambda v: None if not v or v in TOOLS else 'answer one of: %s' % ', '.join(TOOLS),
                    )
                ).strip()
            if told:
                out['gate_profile'] = told
            else:
                a.later(
                    'I could not tell which test tool the project uses (vitest, jest, pytest, unittest, Maven, Gradle '
                    'or sbt), so the gate runs as a Python unittest project: an engineer can name the right one in the '
                    'settings (gate_profile).'
                    if not shown
                    else 'The files show %s test tools (%s), so I could not tell which one the gate runs with: an '
                    "engineer can name the right one in the gate's `profile` in the settings."
                    % (len(shown), ', '.join(shown))
                )
    out.update({k: v for k, v in existing.items() if v or k != 'project_checks'})
    out['format_cmd'] = format_cmd
    if gate_start:  # the servers the tests need: a recipe in the project's pack, named by the gate
        out['gate_servers'] = [SERVER_NAME]
        out['_server'] = {'start': gate_start, 'ready': gate_ready or 'true', 'stop': gate_stop, 'limit_seconds': 300}
        out['test_timeout_minutes'] = gate_minutes
    out['project'], out['checks_on'], out['services'] = project, checks_on, services
    if practice:
        out['mode'] = 'practice'  # the older way to say it, in the answer about where the checks run
    if project == 'new':  # work nobody planned (a defect, an urgent fix, upkeep) has its own way in from the start
        out['sort_cards'] = True
        a.out(
            'Because this is a new project, work nobody planned (a defect, an urgent fix, upkeep) is sorted once into '
            'one of five kinds of card from the start (this is the setting sort_cards, described in '
            'docs/SETTINGS.md).'
        )
    if project == 'existing':
        out.setdefault('lander', 'old')  # the old process lands work until the cut-over; protect waits for it
    if project == 'existing' and not out.get('adoption'):
        out['adoption'] = 'observe'  # a half-built project starts by watching: its own checks stay in charge
    out.update(release_cmds, deploy_goes_live=live, destructive_reach=reach)
    out.update(chatside.release_answer(a, out))  # in a new home with no release: "nothing goes live from here", typed
    if chat_tool:
        out['chat_family'] = chat_tool  # only what the chat said: never an empty word
    out['summary_cmd'], out['page_address'] = summary_cmd, page_address
    if secret_cmd:
        out['secret_cmd'] = secret_cmd
    out['personal_repo'] = a.personal
    out['accounts']['merger'] = lander  # derived, and said: the merge job lands, and the owner's approval is a record
    a.former = landed_before if landed_before != str(lander).lower() else ''  # signed for, once the file is written
    out['merge_mode'], out['approval_source'] = 'job', 'records'
    here = str(repo).split('/')[-1]  # the records live beside the project, never in it: a new machine has the project
    out.setdefault('approval_store', '../.factory-records/%s/approvals' % here)  # and the records are kept apart
    out.setdefault('approval_applied', '../.factory-records/%s/applied' % here)
    if machine:
        out['approval_public_key'] = public_key
        out['approve_url'] = approve_url
        out['approval_sync'] = approval_sync
        out.setdefault('hidden_checks_dir', HIDDEN_DIR)  # hidden checks are only hidden on the machine: on there
    a.out(
        'The factory lands work itself, under an account no AI uses. Your approval is a button you press on the page '
        'in real work, and one line you type yourself in practice mode. No AI account can merge or approve.'
    )
    risk = dict(current['risk_paths']) if 'risk_paths' in current else dict(DEFAULTS['risk_paths'], **RISK_SEED)
    for item in [x for x in str(risk_extra).split(',') if x.strip()]:
        glob, _, label = item.strip().partition('=')
        risk[glob.strip()] = label.strip()
    out['risk_paths'] = risk
    out.update(limits)
    a.later(*filter(None, [personal.closing_step(out)]))  # a person's own repository: who to invite, at the end
    if (
        pooled
    ):  # two accounts, not three: the merger and the runner act as the reviewer, and the words say what rests on keys
        out.update(keys.apply(out))
        a.out(projectqs.POOL_SAYS)
    return out, kept, language, org, about


HIDDEN_DIR = '/var/lib/factory/hidden'  # on the machine, outside the repository


def project_has_code(root):
    return detect_project(root)[0] == 'existing'


def is_org(repo):
    """True when GitHub says the repository's owner is an organisation (False when it cannot be told)."""
    r = run_command(['gh', 'api', 'users/%s' % str(repo).split('/')[0], '--jq', '.type'])
    return r.returncode == 0 and r.stdout.strip() == 'Organization'


def _numbers(n):
    def check(v):
        words_ = str(v).replace(',', ' ').split()
        ok = all(w.isdigit() and 1 <= int(w) <= n for w in words_)
        return None if ok else 'answer with numbers from 1 to %d, or nothing' % n

    return check


def find_formatter(root):
    """The command that formats files, found in the project's own files, or '' when none is found."""
    root = Path(root)
    try:
        pkg = json.loads((root / 'package.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        pkg = {}
    deps = {**(pkg.get('devDependencies') or {}), **(pkg.get('dependencies') or {})} if isinstance(pkg, dict) else {}
    if 'prettier' in deps:
        return 'npx prettier --write'
    if 'biome' in deps or '@biomejs/biome' in deps:
        return 'npx biome format --write'
    try:
        toml = (root / 'pyproject.toml').read_text(encoding='utf-8')
    except OSError:
        toml = ''
    if '[tool.ruff' in toml:
        return 'ruff format'
    if '[tool.black]' in toml:
        return 'black'
    return ''


BUILD_DIRS_SKIPPED = set('.git node_modules target build dist vendor .venv .gradle .idea .factory'.split())


def scan_builds(root, depth=3):
    """([gates], [unlisted folders]) of the builds in the project's files, looking `depth` folders down. What makes a
    folder part of a build is that the build SAYS so: a folder that a build above lists as a module (Maven's
    `<module>`, Gradle's `include`, sbt's sub-projects, the workspaces of npm, yarn and pnpm; read from every build
    file in the folder above, whatever tool the gate was classed as) is never a gate. A folder with a build of its own
    that a build above that declares modules does not list is a gate of its own, of the same tool or not. Under a build
    that declares none (a plain single build) a nested build of the same tool cannot be told apart from part of it: the
    one gate stays, and the folder is returned as unlisted, for set-up to say."""
    root, found, unlisted = Path(root), [], []

    def at(rel, c):  # the command, run from the build's own folder
        return 'cd %s && %s' % (shlex.quote(rel), c) if c and rel != '.' else c

    def walk(d, above, declared=frozenset()):
        tool, rel = build_tool(d, root), d.relative_to(root).as_posix()
        label, cmd = testsfound.manager(d, tool) if tool else ('', '')
        if tool and d not in declared and (tool[0] not in above or above[tool[0]]):
            name = label if rel == '.' else re.sub(r'[^a-z0-9]+', '-', ('%s-%s' % (label, rel)).lower()).strip('-')
            found.append(
                {
                    'name': name,
                    'profile': toolprofile.detect_profile(d),
                    'paths': ['**' if rel == '.' else rel + '/**'],
                    'cmd': at(rel, cmd),
                    'setup_cmd': at(rel, tool[2]),
                    **({'launcher': got} if (got := buildtools.launcher(d, tool[0], root)) else {}),
                    **({'module': mod} if tool[0] == 'sbt' and (mod := buildtools.sbt_modules(d)[0]) else {}),
                }
            )
            above = {**above, tool[0]: bool(module_dirs(d))}  # and whether this build lists modules at all
        elif tool and d not in declared:
            unlisted.append(rel)
        declared = declared | {d / m for m in module_dirs(d)}  # what the builds here declare as modules
        if depth > len(d.relative_to(root).parts):
            for sub in sorted(x for x in d.iterdir() if x.is_dir() and x.name not in BUILD_DIRS_SKIPPED):
                with contextlib.suppress(OSError):  # a folder removed while it is read (a build, an editor) is skipped
                    walk(sub, above, declared)

    walk(root, {})
    return found, unlisted


def find_gates(root, depth=3):
    """One gate per build found in the project's files, [{name, paths, cmd, setup_cmd}]: see `scan_builds`."""
    return scan_builds(root, depth)[0]


def unlisted_builds(root, cfg, depth=3):
    """The folders with a build of their own that the root build does not list and no gate of the settings covers."""
    covered = [p.removesuffix('**').rstrip('/') for g in cfg.get('gates') or [] for p in g.get('paths') or []]
    return [f for f in scan_builds(root, depth)[1] if not any(f == c or f.startswith(c + '/') for c in covered)]


def unlisted_sentence(folders):
    """The plain words for the folders with a build of their own that the build above does not list."""
    return words.say(
        'These folders have a build of their own that the build above does not list: %s' % ', '.join(folders),
        'Its test command may not run their tests, so a change to them is guarded by a gate that never tests it',
        "To guard one, give it a gate of its own: its folder in the gate's `paths` and its test command in `cmd`",
    )


TOOLS = tuple(sorted(f.stem for f in (setup.KIT / 'profiles').glob('*.json')))  # the test tools a gate knows
SERVER_NAME = 'tests'  # the server the set-up interview names: the one the gate's tests need
COMPOSE_FILES = ('docker-compose.yml', 'docker-compose.yaml', 'compose.yml', 'compose.yaml')


def find_servers(root):
    """(start command, stop command) of the servers the project's tests need, when its own files show it needs them
    (a compose file), else ('', '')."""
    if any((Path(root) / f).is_file() for f in COMPOSE_FILES):
        return 'docker compose up -d --wait', 'docker compose down'
    return '', ''


def formatted(root, cmd, path, text, out=print):
    """`text` as the project's formatter leaves it, written at `path` (the file stays as formatted). Raises
    FactoryError, in words, when the formatter does not run."""
    return format_file(root, cmd, path, text, out=out)  # from the project's root, as every other caller runs it


def file_changes(root, body, language=None, about='', server=None):  # noqa: C901
    """[(path, new text, old text or None)] for what set-up writes besides the config: the plan templates and the
    lessons file when they are missing, and the owner section of the README (only what is between its markers)."""
    root, out = Path(root), []
    for src, dst in PLAN_TEMPLATES:
        if not (root / dst).exists():
            out.append((root / dst, (setup.KIT / 'templates' / 'plan' / src).read_text(encoding='utf-8'), None))
    base = setup.KIT / 'templates' / 'starter' / (language or '')
    for rel in sorted(str(p.relative_to(base)) for p in base.rglob('*') if p.is_file()) if language else ():
        if not (root / rel).exists():
            out.append((root / rel, (base / rel).read_text(encoding='utf-8'), None))
    if server:  # the one recipe the interview asked for, in the pack of the project's own additions
        pack = root / '.factory' / 'packs' / 'project'
        if not (pack / 'pack.json').exists():
            meta = {'name': 'project', 'summary': "The servers the project's tests need.", 'applies_to': []}
            out.append((pack / 'pack.json', json.dumps(meta, indent=2) + '\n', None))
        recipe = dict(server, stop=server['stop'] or None, **{'for': 'the tests'})
        file = pack / 'servers' / (SERVER_NAME + '.json')
        out.append(
            (
                file,
                json.dumps({k: v for k, v in recipe.items() if v}, indent=2) + '\n',
                file.read_text(encoding='utf-8') if file.exists() else None,
            )
        )
    if not (root / '.factory' / 'lessons.md').exists():
        out.append((root / '.factory' / 'lessons.md', LESSONS_TEMPLATE, None))
    if gi := setup.ignore_text(root):  # so the installed skills and the runner's own files are never staged
        out.append((root / '.gitignore', gi[0], gi[1] or None))
    readme = root / 'README.md'
    old = readme.read_text(encoding='utf-8') if readme.exists() else ''
    if set_up_as_existing(root, body):  # an existing project's own README is not ours to change
        return out
    new = with_block(old.rstrip() + '\n\n' + about + '\n' if about else old, owner_block(body), OWNER_BEGIN, OWNER_END)
    if new != old:
        out.append((readme, new, old or None))
    return out


WRITING = {'on': False}  # whether this run has begun to write (the answers file is kept when it refused before that)


@waiting
def run(root, ask=input, out=print, answers=None, **kwargs):  # `file=True`: the answers came from a file
    """Set-up, the interview and the writing (`_run`): while it runs, Ctrl-C, the terminate and the hang-up signal stop
    it where its own code can put the project back, instead of ending the process with files written; one set-up at
    a time in a folder, and a killed one is said by the next."""
    WRITING['on'] = False
    repo_words.stop(root, None, '', out, True)  # the repository and the folder, before any lock, question or call
    with guard.session(root, 'set-up', out, ask, answers), adapters.guard(lambda _: None, also=(procs.HANGUP,)):
        try:
            return _run(root, ask, out, answers, **kwargs)
        except BaseException:  # a stop before the end: the two lines the owner said yes to go back with the rest
            if guard.undo_yes():
                out('The two lines set-up added to your own master document were taken back: set-up stopped.')
            raise


def _run(root, ask=input, out=print, answers=None, env=None, prove=None, gh=None, sandbox_level=None, file=False):
    """Interview, show, confirm, write, then check. Returns the number of problems left (0 is ready)."""
    older.master_stop(root, out, ask)  # the project's own master document: said first, before any question
    if answers is not None and env is None:  # a chat's route: a missing or signed-out tool is said before the interview
        from chatstart import precheck

        shown, bad = precheck.report(root, dict(os.environ), Path.home())
        for line in shown:
            out(line)
        setupsays.go_on(
            ask, shown, bad, root
        )  # a problem the check counts stops set-up, unless the owner types the words
    env = os.environ if env is None else env
    path = config_path(root)
    current, garbled = {}, False
    if path.exists():
        try:
            current = json.loads(path.read_text(encoding='utf-8'))
        except ValueError:  # garbled by hand: kept aside when the new ones are written, and the questions start again
            garbled = True
            out(
                'Your settings could not be read. I start the questions again and keep the old ones aside if you write.'
            )
        if not isinstance(current, dict):
            raise FactoryError('%s must hold a JSON object' % path)
    current, old = older.look(root, path, current, out)  # an older install's values are shown, never taken
    if why := firstrun.behind_main(root, current.get('main') or 'main', run_command) or guard.deleted_settings(
        root, run_command
    ):  # behind main, or its settings deleted here while origin holds them
        raise FactoryError(why)
    if file and (refused := chat_said.typed_refusals(answers)):  # a chat wrote the file: its yes is not the owner's
        raise FactoryError('setup: ' + refused[0])
    asker = Asker(ask, out, answers, file)
    asker.gh = gh
    asker.old = old
    who = older.readers(root, path) if old else []  # tests of the older install read its file: for the administrator
    who and asker.later(endings.old_tests(who)[1])
    if gh is None and answers is None:  # a person at the real GitHub: found out before the questions
        asker.reaches = lambda r: firstrun.github_problem(r, run_command)
        asker.dry = bool(why := asker.reaches('')) and firstrun.stuck(asker, why)
    list(map(out, copyroom.first_lines(root)))  # the disk the proof needs: said before the first question
    body, kept, language, org, about = interview(root, asker, current)
    setupsays.chat_stated(answers, out, *(FAMILY_TOOL[body['models'][s]['family']] for s in ('secondary', 'primary')))
    found, seen = decided_lines(body, asker, root, current, language)
    body.update(copyroom.advise(root, dict(merge(DEFAULTS, current), **body), out))  # what one work area takes
    out('\nI found these and decided as follows (answer with a number to be asked instead):')
    for i, (_keys, line) in enumerate(found, 1):
        out('  %d. %s' % (i, line))
    if asker.answers is None:  # an owner at a terminal can say "no, ask me" for any line, by its number
        picked = asker(
            'revise',
            'Numbers of the lines you want to be asked about instead, or Enter to go on',
            '',
            _numbers(len(found)),
        )
        if picked:
            for n in picked.replace(',', ' ').split():
                asker.extra.update(found[int(n) - 1][0])
                asker.revised.update(found[int(n) - 1][0])  # asked about on purpose: its typed words too
            body, kept, language, org, about = interview(root, asker, current)
    if who:  # until it is done the page shows the duty: it stays in the settings as one of the kit's own duty keys
        body['fresh_duties'] = sorted(
            {*(current.get('fresh_duties') or []), *duties.entries(['old_tests'], {'old_tests': ', '.join(who)})}
        )
    now_ = merge(DEFAULTS, body)
    if body.get('destructive_reach') != 'no' and (why := arrangement.stop(now_, root, answers is not None)):
        # one question about the reach in a set-up: where the owner answered it already (typed), it is not asked again
        typed = 'destructive_reach' not in asker.asked and arrangement.ask_reach(asker, now_, root, body)
        if not typed or (why := arrangement.stop(now_, root, answers is not None, True)):
            raise FactoryError(
                'setup: ' + (arrangement.NOT_KEPT if typed else '') + why
            )  # known from the answers, and said before the table and the write
    for line in accounts_table.lines(merge(DEFAULTS, body)):  # which account runs what, said and confirmed
        out(line)
    asker.extra.add('accounts_ok')
    said_no = chat_said.yes((answers or {}).get('accounts_ok')) is False  # a file may say no, never yes
    if said_no or not _yes(asker('accounts_ok', 'Is this table right (y/n)', 'y', YES_NO)):
        raise FactoryError('setup: ' + accounts_table.STOP)
    for line in older.costs(root, body):  # what it takes, said before the owner's yes
        out('\n' + line)
    if line := setupsays.hazard(
        body.get('deploy_goes_live'), deploysigns.signs(root, body, body.get('project') == 'new')
    ):
        out('\n' + line)
    if body.get('mode') == 'real':  # real work on this computer: the sandbox must work before set-up finishes
        problem, line = (sandbox_level or sandbox.level)(cfg_now := merge(DEFAULTS, body))
        if why := sandbox.real_work_problem(cfg_now):  # no container named at all: said as run would say it
            raise FactoryError(why)
        if problem:
            raise FactoryError(
                words.say(
                    'You chose real work, but the sandbox the agents must run in does not work yet (%s)'
                    % line.replace('isolation: ', ''),
                    'Without it nothing keeps an agent from your sign-in or your approvals',
                    'Get the sandbox working and run set-up again, or choose a practice project',
                )
            )
    server = body.pop('_server', None)  # what the interview learned of the servers: a file of the pack, not a setting
    rules = body.pop('_rules', {})  # the old rules the owner kept: a convention file of the pack, not a setting
    listed = body.pop('_hidden_list', [])  # the whole list of the files hidden, when it is too long to print
    body = older.stamp(body)  # the digest of what is written, so the pops come first
    text = json.dumps(body, indent=2) + '\n'
    old_text = path.read_text(encoding='utf-8') if path.exists() else None
    files = file_changes(root, body, language, about, server) + grade.files(root, rules)
    if listed:
        there = path.with_name('hidden-files.txt')
        files.append(
            (there, ''.join(x + '\n' for x in listed), there.read_text(encoding='utf-8') if there.exists() else None)
        )
    unsaved = [  # a file set-up edits that holds changes git has not saved would reach the pull request as set-up's
        os.path.relpath(str(f), str(root))
        for f, _, was in files
        if was is not None and git(root, 'status', '--porcelain', '--', str(f), check=False).stdout.strip()
    ]
    if unsaved:
        out(
            'PROBLEM '
            + words.say(
                'Set-up has to add lines to %s, which has changes you have not saved to git' % ', '.join(unsaved),
                'They would be sent to GitHub in the settings pull request as if set-up had written them',
                'Save those changes with git (or set them aside), then run set-up again',
            )
        )
        return 1
    landed = (
        tasks.show(root, 'refs/remotes/origin/' + (body.get('main') or 'main'), os.path.relpath(str(path), str(root)))
        == text
    )
    if old_text == text and not files and body.get('page_issue') and landed:  # not yet on main: goes on to publish
        out('\nnothing to change: the settings and files already match these answers')
        return 0
    rel = os.path.relpath(str(path), str(root))
    if old_text is not None and old_text != text:  # a new file is not dumped: the lists below say what is written
        changed = [
            x
            for x in difflib.unified_diff(old_text.splitlines(), text.splitlines(), n=0, lineterm='')
            if not x.startswith(('---', '+++', '@@'))
        ]
        if len(changed) > 12:  # a long change is not something an owner can read as lines: the list above says it
            out(
                '\nYour factory settings change in %d places; the numbered list above says what matters.' % len(changed)
            )
        else:
            out('\nThis changes %s:\n' % rel)
            for line in changed:
                out('  ' + line)
    for line in touch_lines(root, files, body) + older.changes(asker.old, body):
        out(line)
    if body.get('approval_store') and (
        kept_in := Path(os.path.normpath(Path(root) / body['approval_store'])).parent.name
    ) != (folder := Path(root).resolve().name):  # two names, said once as they are
        out(
            'Two folders are used there: %s (named after this folder) holds the list for the administrator, and %s '
            '(named after the repository) holds the approval records and what was applied.' % (folder, kept_in)
        )
    for item in admin_items(body, asker.admin):
        asker.later(item)
    for svc in body.get('services', []):
        store = body.get('secret_store_cmd')
        how = (
            'run this in your own terminal, it asks for the value there: %s' % store.replace('{name}', svc['secret'])
            if store
            else 'store it yourself in your own terminal with your secret store'
        )
        out(
            '  %s (%s, %s): its secret is %s; %s. Never here, in a file or in a chat.'
            % (svc['name'], svc['for'], svc['environment'], svc['secret'], how)
        )
    if kept:
        out('Set these on this machine (for example in the shell profile of the account that runs the factory):')
        for k, v in sorted(kept.items()):
            out('  export %s=%s' % (k, shlex.quote(v)))
    if asker.dry or not _yes(asker('write', '\nWrite it (y/n)', 'n', YES_NO)):  # a dry look is never offered the write
        out(
            'nothing written'
            + ' (a look only: fix what was said at the start, then run set-up again in this folder)' * asker.dry
        )
        return 1
    setupsays.store_names(root, asker.names, out)  # the owner's private names, kept out of git
    if asker.first:  # an empty repository's first commit: the owner's yes to its sentence, then the typed name
        personal.first_commit(root, body.get('main') or 'main')
    if chatside.settle(
        body, root, out, asker.vouched
    ):  # a "no" over deploy signs stands only as the owner's typed words, now
        out(setupsays.hazard('unsure', deploysigns.signs(root, body, body.get('project') == 'new')))
        body = older.stamp(body)
        text = json.dumps(body, indent=2) + '\n'
    if why := arrangement.stop(
        merge(DEFAULTS, body), root, answers is not None
    ):  # a job no tool may run: before a write
        raise FactoryError('setup: ' + why)
    WRITING['on'] = True  # from here files are written: a refusal after this ends the answers file
    then = endings.changed(root, run_command)  # the owner's own changes as they are before set-up writes a file
    before, journal = check_results(root, body), Journal()  # the project's own checks must keep passing
    journal.leftovers = lambda say: endings.report_changes(root, then, run_command, say)
    try:  # Ctrl-C, a closed input or any error part way puts the project back, as the kit's own error does
        fmt = body.get('format_cmd') or ''
        try:
            if old_text != text:
                n = 0
                while garbled and (aside := path.with_name('config.json.broken%s' % (n or ''))).exists():
                    n += 1  # a second garble never replaces the first copy
                if garbled:
                    journal.write(aside, old_text)
                journal.write(path, text)
                older.keep(root, body)  # set-up's own copy of the digest, where the settings file cannot write it
                if fmt:
                    formatted(root, fmt, path, text, out)  # the settings file goes through the project's formatter too
                out('wrote %s' % rel)
            shaped = []
            for f, new, _old in files:
                if _old == new:  # the same answers change nothing: it is not written, and not said to be
                    shaped.append((f, new, _old))
                    continue
                journal.write(f, new)
                shaped.append((f, formatted(root, fmt, f, new, out) if fmt else new, _old))
                out('wrote %s' % os.path.relpath(str(f), str(root)))
            files = shaped
            madeby.note_files(root, [(f, new) for f, new, _ in shaped])  # the bytes written: what uninstall may remove
        except FactoryError as e:
            journal.undo()
            raise e
        broken = broken_checks(root, body, before)
        if broken:
            journal.undo()
            out('PROBLEM ' + put_back_message(broken, 'set-up'))
            return 1
        try:  # the last word on the settings: read back from the file, the way doctor reads them
            load_config(root)
        except FactoryError as e:
            journal.undo()
            out('PROBLEM ' + words.say(str(e), 'The factory could not start from these settings', 'Run set-up again'))
            return 1
        check_env = {**env, **kept}
        cfg = approvals.keyed(with_env_logins(merge(DEFAULTS, body), check_env), root)
        bad = config_problems(cfg, root)
        for b in bad:
            out('PROBLEM ' + words.settings_unusable(b))
        if getattr(asker, 'former', '') and not bad:  # the owner's own record that this account landed work before
            try:
                owners = [str(o) for o in body['owners']]
                answers_kept.record_former(
                    cfg, root, asker.former, asker.login if asker.login.lower() in map(str.lower, owners) else ''
                )
            except FactoryError as e:
                out('note    The account that landed work before is not recorded as one (%s)' % e)
        sent = [json.dumps(body), about] + [new for _, new, was in files if was is None]  # what the pull request adds
        if not bad and leaks.scan_text('\n'.join(sent), [], 'builtin'):
            bad.append(
                words.say(
                    'Something in your answers looks like a secret (a key typed into a command?)',
                    'It would be sent to GitHub in the settings pull request, where anyone with access can read it',
                    'Keep it out of the settings (put keys in your environment or secret store), then run set-up again',
                )
            )
            out('PROBLEM ' + bad[-1])
        if not bad:  # the gate is proved before the first card: it passes as it is and fails on a planted fault
            unclear = [
                profilesays.unproven(n, t) for n, t in profilesays.undecided(cfg, root)
            ]  # no profile to prove by
            with guard.scratch():  # the proof's scratch copies are made where a clean-up finds them
                took = []
                proved = list((prove or gates.prove_gate)(root, cfg, out, took))
            if not proved and (allow := projectqs.timeout(asker, took, cfg)) not in (None, cfg['test_timeout_minutes']):
                body['test_timeout_minutes'] = allow  # from the measured clean run: written now, with its stamp
                journal.write(path, json.dumps(older.stamp(body), indent=2) + '\n')
                older.keep(root, body)
            for why in unclear + proved:
                out('PROBLEM ' + why)
                bad.append(why)
            names = sorted({x.gate for x in bad if isinstance(x, gates.Unproven)})
            if names and len(names) == len(
                bad
            ):  # nothing is wrong but what could not be proven: the owner may accept it
                say = 'Accept that %s not shown to catch a fault, and go on (y/n)' % endings.unproven(names)
                if _yes(asker('gates_unproven_ok', say, 'n', YES_NO)):
                    body['gates_unproven_ok'] = names  # recorded in the settings, and said on the page from then on
                    journal.write(path, json.dumps(body, indent=2) + '\n')
                    bad = []
        if bad:  # a refused set-up leaves nothing behind, so the next try starts from the project as it was
            journal.undo()
            out(
                'Nothing in your project was kept: your settings and files are as they were before set-up.%s '
                'Fix the problem above, then run set-up again.' % firstrun.stays(root, body)
            )
            return len(bad)
        send = not bad and _yes(
            asker('publish', 'Send the settings to GitHub now, as a pull request (y/n)', 'y', YES_NO)
        )
        # a person at the terminal: the kit's own `input` (a wrapper around it keeps the files, as an answers file does)
        if not bad and not send and ask is input and answers is None:
            journal.undo()
            out(guard.DECLINED)
            return 0
        pr = None
        if send:
            runner_gh, builder_gh = map(
                guard.watch,
                gh
                or (
                    GitHub(cfg['repo'], cfg['tokens'].get('runner', '')),
                    GitHub(cfg['repo'], cfg['tokens']['builder']),
                ),
            )
            from adoption import adopt

            label, why = adopt.safe_label(runner_gh, cfg)  # open issues that already carry the label are not ours
            if label != cfg['label']:
                body = older.sign(root, dict(body, label=label))
                filesafe.put(root, path, json.dumps(body, indent=2) + '\n')
                out('  ' + why)
            extra = [(os.path.relpath(str(f), str(root)), new) for f, new, _old in files]
            if label != DEFAULTS['label']:  # an issue filed from the template must get the label chosen here
                extra.append((setup.CARD_TEMPLATE, setup.card_template(label)))

            def shape(rel_path, new_text):
                journal.note(
                    root / rel_path
                )  # what is there now goes back when set-up ends, whatever the formatter does
                return (
                    formatted(root, body.get('format_cmd') or '', root / rel_path, new_text, out)
                    if body.get('format_cmd')
                    else new_text
                )

            def keep(kept_body):
                new_text = shape(rel, json.dumps(older.sign(root, dict(kept_body)), indent=2) + '\n')
                if new_text != path.read_text(encoding='utf-8'):
                    filesafe.put(root, path, new_text)
                madeby.note_files(root, [(path, new_text)])  # what the kit wrote: a leftover of it is not the owner's

            with tempfile.TemporaryDirectory() as fresh:  # every file set-up writes on a new project, as it is here now
                own = {
                    os.path.relpath(str(f), fresh): new
                    for f, new, _ in file_changes(fresh, body, language, about, server)
                }
            own = {k: (root / k).read_text(encoding='utf-8') if (root / k).exists() else v for k, v in own.items()}
            try:
                if why := guard.records_problem(root):  # before the first call to GitHub
                    raise FactoryError(why)
                body, pr = publishing.publish(
                    body, extra, rel, runner_gh, builder_gh, cfg['main'], out, keep=keep, fmt=shape, own=own
                )
            except FactoryError as e:
                said = firstrun.refused(str(e), cfg['repo'])
                out('PROBLEM ' + said)
                bad.append(said)
                journal.undo()  # a publish that stopped leaves nothing here: the next run starts clean
                out(
                    '%s%s Run it again once the problem is gone.'
                    % (
                        guard.nothing_kept(
                            'Nothing in your project was kept: your files are as they were before set-up.'
                        ),
                        firstrun.stays(root, cfg),
                    )
                )
            else:
                keep(body)  # the file here carries the page issue's number too
        if not bad:
            out('\nWhat is left for you:')
            steps = publishing.closing_steps(body, kept, check_env, org, pr, cfg['tokens'])
            mine = 2 if pr else 1  # the last steps are the owner's own; the ones before need whoever administers GitHub
            for i, step in enumerate(steps[-mine:], 1):
                out('  %d. %s' % (i, step))
            asks = steps[:-mine] + asker.admin
            if asks:
                out('\nFor whoever administers GitHub for you (you can forward this as it is):')
                for i, item in enumerate(asks, 1):
                    out('  %d. %s' % (i, item))
                out('The same list is in %s, to attach to a message.' % admin_file(root, body, asks))
            if body.get('page_issue') and pr:  # the first page: what is done and what is left, in order
                try:
                    done = ['The settings are written and proposed in pull request #%d' % pr]
                    done += ['The gate was proved: it passes as it is and fails on a planted fault']
                    runner_gh.set_issue_body(body['page_issue'], publishing.first_page(done, steps))
                except FactoryError:
                    out('The first page could not be written now; the factory writes it on its first pass.')
        result, seen = len(bad), []
        if not bad and _yes(asker('doctor', 'Run doctor now (y/n)', 'y', YES_NO)):
            result = setup.doctor(cfg, lambda x: seen.append(x) or out(x), root=root, just_set_up=True)
        if pr and not bad:
            clean_working_copy(journal, out)
            out(endings.pull_line(root, [rel] + [r for r, _ in extra], run_command))  # what is true of the pull now
        if not bad:  # the note for tomorrow, at its one fixed name: kept whatever doctor said, it is the way back
            kind, step = (body.get('project') or 'new') + ' project', 'merge the settings pull request, then run doctor'
            if pr == 0:  # main already held the settings: there was no pull request
                step = 'main already holds the settings (nothing to merge): run doctor'
            for line in handoff.write(
                root, cfg, kind, step, (answers or {}).get('chat_family'), [x for x in seen if x[:7] == 'PROBLEM']
            ):
                out(line)
        if not bad and not send:  # the files stay, and a chat that drove this must not report "done"
            out(guard.kept_files(root))
        if result and not bad:
            out('Set-up finished; %d thing(s) remain, the PROBLEM lines above.' % result)
        return result
    except BaseException:  # an error, Ctrl-C, the terminate or hang-up signal (the guard makes them end it here)
        undone(journal, out, 'Set-up')
        raise
