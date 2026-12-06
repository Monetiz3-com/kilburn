"""Which account runs what: one table for doctor, read from the settings and the sign-in file in the folder an AGENT
of that side is given (never the owner's own home), never sent. A tool whose file names no account says so; its own
status command is not run (not yet seen on a real run). Also the environment doctor and the probe of levels run a model
tool in: the one an agent gets, so the account that answers is the account an agent would use."""

import json
import os
import re
import tempfile
from pathlib import Path

import secretshapes
from hostos import refusal

from sfk import adapters, agents, leaks, sandbox, words
from sfk.common import DEFAULTS, ROLES, FactoryError, clean_env, project_root, side_of

STOP = 'The table of accounts is not right: change the wrong login or token variable, then run set-up again.'
POOLED = {'reviewer', 'reviewer2', 'merger', 'runner'}  # the roles two accounts may share, never the builder
POOL = 'accounts_pool'  # the setting that allows two accounts for three roles (its row comes with that work)
NOT_SHOWN = 'this tool does not show its account'
SHOWN = ('email', 'accountEmail', 'account', 'login', 'user')  # plain names a sign-in file may hold; never a token


def route(cfg, side, tool, env=os.environ):
    """Where this side's tool sign-in is kept, in words: a variable, the folder the owner named, or the tool's own."""
    if tool.signin_token_env and env.get(tool.signin_token_env):
        return 'the variable %s' % tool.signin_token_env
    folder = sandbox.signin_dir(cfg, side)
    src = tool.signin_source(folder)
    if src is None:
        return 'no sign-in file is known for this tool'
    where = ('the folder you named, %s' if folder else "the tool's own folder, %s") % (folder or tool.signin_dir)
    return where if src.is_file() else where + ', which holds no sign-in file'


def plain(value):
    """A sign-in file's own word for the account, only when it looks like a name or an address: one short word with no
    spaces and nothing the kit knows as a token."""
    return (
        isinstance(value, str)
        and re.fullmatch(r'[A-Za-z0-9._-]+(@[A-Za-z0-9._-]+)?', value) is not None  # a name or an address
        and not re.search(r'[A-Za-z0-9_-]{32,}', value)  # not a long hex or base64 string
        and 0 < len(value) < 100
        and ' ' not in value
        and not secretshapes.spans(value)
        and not [k for k, _ in leaks.scan_text(value, [], 'builtin') if k == 'secret']
    )


def agent_env(cfg, side, tmp):
    """The environment an agent of `side` is given to run its model tool, made in the folder `tmp`: a home of its own,
    the variables its settings allow and its one tool's sign-in folder made as the launch makes it
    (`sandbox.own_signin`). Nothing of the owner's home or folders, and not the GitHub token. The names USER and LOGNAME
    pass as they do into an agent's run (the allowed base variables): they name the account on this computer, no key."""
    role = next(r for r, (s, _) in ROLES.items() if s == side)
    try:
        env = agents.role_env(cfg, role, agents.agent_home(tmp))
    except FactoryError:  # no token for its role here: the same variables without it
        env = dict(clean_env(), HOME=str(agents.agent_home(tmp)))
    env.pop('GH_TOKEN', None)
    env.update(sandbox.own_signin(cfg, role, Path(tmp)))
    return env


def shown(tool, folder):
    """The account a sign-in file names in plain words, or NOT_SHOWN."""
    src = tool.signin_source(folder) if folder else None
    try:
        data = json.loads(src.read_text(encoding='utf-8')) if src is not None and src.is_file() else {}
    except (OSError, ValueError):
        data = {}
    found = [data[k] for k in SHOWN if isinstance(data, dict) and plain(data.get(k))]
    return found[0] if found else NOT_SHOWN


def rows(cfg, env=os.environ):
    """[(role, tool, GitHub account, the tool's account, where its sign-in is kept)] for the five roles."""
    out, accounts, tokens = [], cfg.get('accounts') or {}, cfg.get('tokens') or {}
    for role in ('builder', 'reviewer', 'reviewer2', 'merger', 'runner'):
        github = accounts.get(role) or 'not set'
        if not isinstance(github, str):
            raise ValueError('an account is not a name')
        if role in ('merger', 'runner'):  # no model tool: the GitHub token is its sign-in
            out.append(
                (
                    role,
                    'none',
                    github,
                    '-',
                    ('the variable %s' % tokens[role]) if tokens.get(role) else 'no variable is set for it',
                )
            )
            continue
        side = side_of(cfg, role)
        tool = type(adapters.for_model(cfg['models'][side]))
        with tempfile.TemporaryDirectory() as tmp:  # the account an agent would use: read from the folder it is given
            try:
                folder = agent_env(cfg, side, tmp).get(tool.signin_dir_env or '')
            except FactoryError:
                folder = None
            out.append((role, tool.name, github, shown(tool, folder), route(cfg, side, tool, env)))
    return out


def shared(cfg, got):
    """One sentence when a login holds more than one role, naming the roles, or ''."""
    held = {}
    for role, _, login, *_ in got:
        held.setdefault(login.lower(), []).append(role)
    many = ['%s (%s)' % (', '.join(r), login) for login, r in held.items() if len(r) > 1 and login != 'not set']
    if not many:
        return ''
    pooled = POOL in DEFAULTS and cfg.get(POOL) == 'two'  # said only when the settings carry it, for these roles only
    ok = all(set(r) <= POOLED for login, r in held.items() if len(r) > 1 and login != 'not set')
    why = (
        "by your choice of two accounts (the runner acts as the reviewing account, so the check that a review's run "
        'was guarded rests on the guard alone)'
        if pooled and ok
        else 'your own login lands the work: practice mode accepts that, real work refuses it'
        if cfg.get('mode') != 'real'
        and all(set(r) == {'merger', 'runner'} for login, r in held.items() if len(r) > 1 and login != 'not set')
        else 'the settings will be refused: each role needs its own'
    )
    return 'One login holds more than one role: %s; %s.' % ('; '.join(many), why)


def lines(cfg, env=os.environ):
    """The table as doctor prints it: one header and one line a role."""
    head = 'who runs what: role | tool | GitHub account | the tool is signed in as | its sign-in is kept in'
    try:
        got = rows(cfg, env)
    except (AttributeError, KeyError, TypeError, ValueError, FactoryError):
        return ['info    who runs what could not be shown: the settings do not name the models yet']
    body = ['info    %s | %s | %s | %s | %s' % r for r in got]
    return ['info    ' + head] + body + ['info    ' + x for x in [shared(cfg, got)] if x]


SIGNED_OUT = (
    r'(?i)sign(ed)?[ -]?in|log(ged)?[ -]?in|authenticat|token expired'  # what a tool says when it has no sign-in
)


def signed_in(cfg, side, model, out):
    """Run the model tool once with a one-line prompt and a short time limit, in the environment an agent of this side
    gets (`agent_env`): installed is not signed in. True when it answered."""
    rt = adapters.for_model(model)
    limit = int(cfg.get('signin_timeout_seconds') or 60)
    if refusal.agents_refused():  # a Windows host starts no agent, so none is asked
        out('info    %s model sign-in is %s' % (side, refusal.NOT_TESTED))
        return True
    if cfg.get('mode') == 'real':  # real work starts no agent outside the sandbox, so doctor sends none either
        out('info    %s model sign-in is not tested here: in real work a model tool starts only in the sandbox' % side)
        return True
    try:
        with tempfile.TemporaryDirectory() as tmp:
            r = rt.run('Reply with the word ok.', str(project_root()), agent_env(cfg, side, tmp), cfg, timeout=limit)
    except (OSError, FactoryError) as e:
        r = None
        why = str(e)
    if r is not None and r.returncode == 0 and re.search(rt.answered, r.stdout or ''):
        out('ok      %s model is signed in and answered (doctor sent it one short test request)' % side)
        return True
    if r is not None:
        said = [x for x in (r.stderr or r.stdout or '').strip().splitlines() if x.strip()]
        if r.returncode == 124:
            why = 'it did not answer within %d seconds' % limit
        else:
            why = 'it said: %s' % (said[-1][:120] if said else 'nothing')
    request = 'doctor sent it one short test request: %s' % why
    if re.search(SIGNED_OUT, why):
        from chatstart import precheck  # at the call: that module is read before this one

        keep = precheck.keychain_says(
            type(rt)
        )  # the sign-in an agent is given is not there: the tool is asked, not assumed
        said = precheck.owner_in(type(rt)) if keep else None
        keep = (
            '' if said is False else keep
        )  # the tool says the owner is signed out: the plain advice, as before set-up
        mine = 'signed in for you' if said else 'maybe signed in for you'
        out(
            words.problem(
                'The %s model tool is %s (%s)'
                % (side, mine + ', and not for an agent' if keep else 'installed but not signed in', request),
                'No agent can work on that side',
                keep + '. Then run doctor again' if keep else 'Sign in to it on this computer, then run doctor again',
            )
        )
    else:  # it started and did not answer: a dead network, a hung request, an error it printed and exited 0 on
        out(
            words.problem(
                'The %s model tool started but did not answer (%s)' % (side, request),
                'No agent can work on that side until it answers, whatever its sign-in says',
                'Run the tool by hand once here, check the network and its sign-in, then run doctor again',
            )
        )
    return False
