"""Set-up's questions about the project's own checks and the repository's shape, asked through the Asker with the
sentences `projectasks` gives. They read and word; what refuses is the core's."""

import os
import re
import shutil
from pathlib import Path

from sfk.common import FactoryError
from sfk.github import GitHub

from . import personal, projectchecks, proofnotice

DB = re.compile(r'(?i)postgres|mysql|maria|mongo|redis|sqlite|sql|database|\bdb\b')
COMPOSE = ('docker-compose.yml', 'docker-compose.yaml', 'compose.yml', 'compose.yaml')
WHO = (
    'Who set your checks up (a name or a team)? I print the name in the closing steps so that you know whom to ask '
    'when a check turns red; nothing else reads it. "-" if nobody knows'
)
SERVICES = (
    'Your files name services (%s). Which must run for the tests, separated by commas? I do not start them: the answer '
    'only tells me whether to look for Docker and whether to ask about a database. "-" for none'
)
DATABASE = (
    'Do your tests use a database? They must use one made for them, never your real one (y/n). The answer only decides '
    'whether the closing steps remind you to make one for the tests alone'
)
NO_DOCKER = (
    'Docker is not installed here, and these services (%s) are started with it: install it before the tests run. '
    'Set-up goes on; this is a note in the closing steps'
)
BY_NAME = (
    'Agents will run these package scripts by name (your checks, a pull request workflow and the plain lint, '
    'typecheck, format-check, test and build scripts run them, none with a release word in it): %s%s. '
    "Which do you not want them to run? Separated by ';' ('-' strikes none)"
)

TIME_ERROR = 'give a whole number of minutes from 1 to %d (digits 0 to 9 only)' % 1440
OWN_LOGIN_SAYS = (
    'When account two is your own login, a GitHub review from it never counts as your approval as the owner: you '
    'approve through the records (the press on the status page, or the typed command), never by a review.'
)
MODE_SAYS = (
    'In practice mode account two may be your own login: the reviewing agent and the account that lands work then act '
    'as you on GitHub, and an agent that set out to could act as you, so practice mode is a net for mistakes. Real '
    'work needs account two to be an account you do not sign in with yourself, because the machine holds its sign-in.'
)
POOL_SAYS = (
    "With two accounts the factory's reviews are posted under account two's name. The separation between reviewing and "
    "landing rests on the keys' powers, which Kilburn tests before it starts and again when a key changes. Three "
    'accounts is the stronger arrangement. An organisation may have to allow fine-grained tokens (not yet shown on a '
    'real run). ' + OWN_LOGIN_SAYS + ' ' + MODE_SAYS
)
NEED_NAMES = "Which checks of your %s branch must stay required, separated by commas ('-' for none)?"


def client(a, repo):
    """The runner's client as set-up has it, or one made from its token variable."""
    got = getattr(a, 'gh', None)
    return got[0] if got else GitHub(repo, os.environ.get('FACTORY_RUNNER_TOKEN', ''))


def block_services(text):
    """The service names under a `services:` block: the keys at the block's own first indentation, and nothing after
    a line that is back at or above the indentation of `services:` itself (a job's `steps:` is not a service)."""
    out, at, kid = [], None, None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        n = len(line) - len(line.lstrip())
        if at is not None and n <= at:
            at = kid = None
        if at is None:
            at = n if re.match(r'\s*services:\s*$', line) else None
            continue
        kid = n if kid is None else kid
        if n == kid and (m := re.match(r'\s*([A-Za-z][\w-]*):\s*$', line)):
            out.append(m.group(1))
    return out


def services(root):
    found = []
    for f in [Path(root) / n for n in COMPOSE] + sorted((Path(root) / '.github' / 'workflows').glob('*.y*ml')):
        try:
            found += block_services(f.read_text(errors='replace', encoding='utf-8'))
        except OSError:
            continue
    return list(dict.fromkeys(found))


def reading(call, default):
    """What GitHub says, or `default` when this client cannot say or GitHub does not answer: nothing is made up."""
    try:
        return call()
    except (FactoryError, AttributeError, OSError):
        return default


def shape(a, repo, cfg):
    """True when the repository is an organisation's: said as GitHub shows it, and kept as answered."""
    gh = client(a, repo)
    personal_now, said = reading(
        lambda: personal.shape_question(gh), (None, 'I could not read from GitHub who owns it.')
    )
    a.extra.add('first_commit')  # asked, never answered for the owner
    org = a('org', said + ' (y/n)', 'y' if personal_now is False else 'n')  # not read: not taken for an organisation
    if question := reading(lambda: personal.first_commit_question(gh, dict(cfg, repo=repo)), ''):
        a.first = str(a('first_commit', question, 'n')).lower().startswith('y')
    org = str(org).lower().startswith('y')
    a.personal = (
        personal_now is True and not org
    )  # GitHub says a person, and the owner agrees: nothing else is taken so
    return org


def checks(a, root, cfg, hooks=()):
    """{'project_checks': [...], 'project_required_checks': [...]}, as the owner answers them."""
    found, said = projectchecks.commands_question(root)
    have = list(dict.fromkeys(list(cfg.get('project_checks') or []) + found + list(hooks)))
    a.extra.add('project_checks')  # asked, with what was found
    raw = a('project_checks', said + " Separated by ';' ('-' for none)", '; '.join(have))
    got = {'project_checks': [x.strip() for x in str(raw).split(';') if x.strip()]}
    from freshstart import runsigns  # not at the top: that module reads the core

    named = sorted(runsigns.closure(root, dict(cfg, agent_scripts_no=[])))
    if named:  # the scripts an agent will run by name: one question, none struck unless the owner strikes
        a.extra.add('agent_scripts_no')
        now = list(cfg.get('agent_scripts_no') or [])
        raw = a('agent_scripts_no', runsigns.by_name_question(root, named, BY_NAME), '; '.join(now) or '-')
        got['agent_scripts_no'] = [x.strip() for x in str(raw).split(';') if x.strip(' -')]
    names, said = reading(
        lambda: projectchecks.required_question(client(a, cfg['repo']), cfg), (None, 'I could not read from GitHub.')
    )
    a.out(said)
    now = list(cfg.get('project_required_checks') or [])
    if (
        names is None or names
    ):  # asked: what it keeps requiring is the owner's to confirm (not read: what was kept stays)
        a.extra.add('project_required_checks')
        raw = a('project_required_checks', NEED_NAMES % cfg['main'], ', '.join(now if names is None else names))
        names = [x.strip() for x in str(raw).split(',') if x.strip(' -')] or (now if names is None else [])
    got['project_required_checks'] = names
    return got


def environment(a, root, cfg):
    """Asked only where the files show a need: who set the checks up, the services, the database, Docker."""
    named = services(root)
    if cfg.get('project_checks') or projectchecks.check_found(root)[0]:
        a.extra.add('checks_by')
        who = str(a('checks_by', WHO, '-')).strip()
        a.later('The checks were set up by %s: ask them when a check turns red.' % who) if who.strip('-') else None
    if named:
        a.extra.add('test_services')
        use = [x.strip() for x in str(a('test_services', SERVICES % ', '.join(named), '-')).split(',') if x.strip(' -')]
        if use and not shutil.which('docker'):
            a.later(NO_DOCKER % ', '.join(use))
        if (use or named) and any(DB.search(x) for x in use or named):
            a.extra.add('test_database')
            if str(a('test_database', DATABASE, 'n')).lower().startswith('y'):
                a.later('Make a database for the tests alone; the kit never gives them yours.')


def timeout(a, took, cfg):
    """The allowance in minutes, asked from the measured clean run, or None when nothing was measured."""
    if not took:
        return None
    now = cfg['test_timeout_minutes']
    allow, said = proofnotice.time_question(sum(took), now)
    a.extra.add('test_timeout_minutes')  # the owner is asked, with the measured time said
    raw = a(
        'test_timeout_minutes',
        said,
        str(
            min(max(allow, int(now)), 1440)
        ),  # a run that measures less never lowers what stands: same answers, no change
        lambda v: None if str(v).isascii() and str(v).isdigit() and 1 <= int(v) <= 1440 else TIME_ERROR,
    )
    if int(raw) != int(now):  # a changed value is said
        a.out('The time allowed for your tests changes from %s to %s minutes.' % (now, raw))
    return int(raw)


def owner_ask(login):
    """The question of the name the owner approves under: a GitHub login, why, and the one this computer reports."""
    return (
        'Which GitHub login will you approve under? Give the login you sign in with on GitHub%s: GitHub honors the '
        'owners file that protects .github/, .factory/ and the kit only for a login with write access to this '
        'repository, so a name GitHub does not know would leave you unable to land your own work. In real work it '
        'must differ from the accounts the AIs use; in practice your own login may land work and approve too. '
        'Comma separated if several people '
        'approve' % (' (this computer is signed in as %s)' % login if login else '')
    )


def container(a):
    """The container real work runs its agents in, asked of an owner at a terminal (or named by a file): the runtime
    and the image. {} when not asked, and the settings then say what is missing."""
    if a.answers is not None and 'sandbox_runtime' not in a.answers:
        return {}
    runtime = a('sandbox_runtime', 'Which container runtime holds the agents (docker or podman)', 'docker', _runtime)
    image = a(
        'sandbox_image',
        'The image the agents run in (it has python3, git and the model tools; you build it)',
        '',
        _image,
    )
    return {'runtime': str(runtime).lower(), 'image': str(image).strip()}


def _runtime(v):
    return None if str(v).lower() in ('docker', 'podman') else 'answer docker or podman'


def _image(v):
    return None if str(v).strip() else 'give the name of the image the agents run in'
