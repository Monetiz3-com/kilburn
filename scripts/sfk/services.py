"""Outside services (hosting, a database, a payment provider): how a secret reaches the one thing that needs it.

`services` in the config lists, for each, a `name`, what it is `for`, the `environment` it serves (staging or
production), the NAME of its `secret` and a `check` command that proves the connection. `secret_cmd` (read from main)
prints a secret's value for a name; it runs on the machine, with `{name}` replaced. A value is only ever handed to
that service's own check, or to the release step of its environment, and it is never printed: output is scrubbed of
the value and withheld whole when it looks like a secret. No agent run gets a service's secret name or value in its
environment, and the kit never asks for a secret: it prints the command the owner runs in their own terminal. A check
command is trusted operator config: one that prints part of a value in another form (a prefix, a URL-encoded copy)
is still shown. The secret names stay in the config an agent can read in its worktree; only the environment is clean.
"""

import re
import shlex

from infra import rolewords

from . import leaks, words
from .common import FactoryError, clean_env, run

SECRET_NAME = re.compile(r'^[A-Z_][A-Z0-9_]{0,63}$')  # capitals, digits and underscores: a phrase is never a name
WITHHELD = '[withheld]'
TIMEOUT = 30
SHOWN = 160


def name_problem(v):
    """Why `v` cannot be a secret's NAME, or None. A value pasted by mistake is refused, never kept."""
    import secretshapes

    v = str(v)
    if leaks.scan_text(v, [], 'builtin') or secretshapes.spans(v.lower()):  # a known shape, as typed or in capitals
        return 'that looks like a secret value; give the NAME the secret is stored under, never the value'
    if re.search(r'[A-Z0-9]{20,}|[A-F0-9]{16,}', v):  # one long run: a key, a hash, a token's body
        return (
            'that is too long to be a name (one run of letters or digits over twenty): if this is a value, it does not '
            'belong here. Give the NAME the secret is stored under, like AWS_PROD_KEY'
        )
    if not SECRET_NAME.match(str(v)):
        return (
            'give the NAME the secret is stored under: capital letters, digits and underscores only, '
            'like AWS_PROD_KEY. Never the value'
        )
    return None


def listed(cfg):
    return [s for s in cfg.get('services') or [] if isinstance(s, dict) and s.get('secret')]


def secret_names(cfg):
    """Every service secret name: none of them may reach an agent."""
    return {s['secret'] for s in listed(cfg)}


def argv_of(cmd, **fill):
    parts = shlex.split(cmd) if isinstance(cmd, str) else [str(x) for x in cmd]
    return [p.replace('{name}', fill.get('name', '{name}')) for p in parts]


def fetch(cfg, name):
    """The secret's value, or None when it cannot be read. Never the store's own error text."""
    if not cfg.get('secret_cmd'):
        raise FactoryError('no command to fetch secrets is named, so none can be read')
    if not SECRET_NAME.match(name):
        raise FactoryError('%r is not a secret name' % name)
    env = clean_env(cfg.get('secret_cmd_env') or [])
    r = run(argv_of(cfg['secret_cmd'], name=name), env=env, timeout=TIMEOUT)
    return r.stdout.strip() or None if r.returncode == 0 else None


def scrub(text, values):
    one = ' '.join(str(text or '').split())
    for v in values:
        if not v:
            continue
        # a value that spans lines is matched as the text is (whitespace collapsed), and each long line on its own
        for part in [' '.join(v.split())] + [x.strip() for x in v.splitlines() if len(x.strip()) >= 8]:
            if part:
                one = one.replace(part, WITHHELD)
    if leaks.scan_text(one, [], 'builtin'):
        return '(output withheld: it looks like a secret)'
    return one if len(one) <= SHOWN else one[: SHOWN - 1] + '…'


def release_env(cfg, environment):
    """The environment for the release step of `environment`: the allowlist plus the secrets of that environment's
    services only. A secret that cannot be read stops the step, named, never shown."""
    env = clean_env()
    for svc in listed(cfg):
        if svc.get('environment') != environment:
            continue
        value = fetch(cfg, svc['secret'])
        if value is None:
            raise FactoryError('secret %s of service %s cannot be read' % (svc['secret'], svc.get('name')))
        env[svc['secret']] = value
    return env


def doctor(cfg, out=print):
    """One line per service: connected or not. Returns the number of problems. The secret goes only into that
    service's check, and whatever the check prints is scrubbed before it is shown."""
    rows = listed(cfg)
    if not rows:
        return 0
    if not cfg.get('secret_cmd'):
        out(
            words.problem(
                'Outside services are named but no command to fetch their secrets is named',
                'No connection to them can be checked',
                'Answer the question about the secret command in set-up, then run doctor again',
            )
        )
        return 1
    bad = 0
    for svc in rows:
        label = 'service %s (%s)' % (svc.get('name'), svc.get('environment'))
        try:
            value = fetch(cfg, svc['secret'])
        except FactoryError:
            value = None
        if value is None:
            bad += 1
            out(
                words.problem(
                    'The secret for the %s is missing (%s)' % (label, svc['secret']),
                    'The factory cannot connect to it',
                    rolewords.store_fix(svc)
                    if svc.get('environment') in rolewords.ENVIRONMENTS
                    else 'Store it in your own terminal with your secret store, then run doctor again',
                )
            )
        elif not svc.get('check'):
            out('info    %s: secret found; no check command' % label)
        else:
            env = clean_env()
            env[svc['secret']] = value
            r = run(argv_of(svc['check']), env=env, timeout=TIMEOUT)
            if r.returncode == 0:
                out('ok      %s: connected' % label)
            else:
                bad += 1
                shown = scrub(r.stdout + ' ' + r.stderr, [value])
                out(
                    words.problem(
                        'The %s is not connected (its check exited with %d%s)'
                        % (label, r.returncode, ': ' + shown if shown else ''),
                        'The factory cannot use it',
                        'Check the secret and the service, then run doctor again',
                    )
                )
    return bad
