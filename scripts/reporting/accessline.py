"""The line `doctor` prints about how the model tools reach their models: on the subscription sign-ins on this
computer, or through the relay with API keys, and what an agent could reach of either. It reports; the sandbox's own
refusal at run time reads `sandbox.access` and not this."""

import os

from chatstart import precheck

from sfk import adapters, relay, words
from sfk.common import FactoryError
from sfk.sandbox import access, on_this_computer, runtime

OWN = 'info    model calls: your own tool sign-ins on this computer, no API key'


def access_line(cfg, environ=None):
    """(problem, line) for doctor, in one line: whether the model tools run on the subscription sign-ins or through the
    relay with API keys, and what an agent could reach of either."""
    environ = os.environ if environ is None else environ
    if access(cfg) == 'relay':
        keys = sorted({p['key_env'] for p in relay.providers(cfg).values() if p.get('key_env')})
        miss = [k for k in keys if not environ.get(k)]
        if miss:
            return True, 'model calls: through the relay with API keys, and %s is not set on the runner' % (miss[0],)
        return False, 'ok      model calls: through the relay with API keys (metered); no sign-in is in a container'
    if not (runtime(cfg) != 'none' or (cfg.get('mode') == 'real' and not on_this_computer(cfg))):  # no container
        said = precheck.cfg_says(cfg, environ)  # a Mac's Keychain gives an agent no sign-in: said here too
        return bool(
            said
        ), 'model calls: ' + said if said else 'info    model calls: your own tool sign-ins on this computer'
    lost, routes, hosts = [], [], []
    for side, m in sorted((cfg.get('models') or {}).items()):
        try:
            tool = type(adapters.for_model(m))
        except FactoryError:
            continue  # doctor says a tool that cannot be started on its own line
        src = tool.signin_source()
        if not tool.signin_file:
            continue
        if environ.get(tool.signin_token_env or ''):
            routes.append('%s: its long-lived token' % side)
        elif src and src.is_file():
            routes.append('%s: a copy of its sign-in file without the refresh token' % side)
        else:
            lost.append('%s (%s%s)' % (side, src, ('; ' + precheck.keychain_says(tool, environ)).rstrip('; ')))
        hosts.append('%s: %s' % (side, ', '.join(tool.signin_hosts)))
    if lost:
        return True, 'model calls: on the subscription, but no sign-in was found for %s' % ', '.join(lost)
    return False, (
        "ok      model calls: on the subscription sign-ins (%s; hosts: %s). An agent's container holds its own tool's "
        'sign-in (a tool signed in with an API key keeps that key in the same file, so it is copied too), so an agent '
        'that set out to could read it; nothing else of yours is there '
        '(model_access: relay keeps even that away)' % ('; '.join(routes), '; '.join(hosts))
    )


def doctor_lines(cfg, out):
    """What `doctor` says about it: the line, or the line as a problem in words; True when it is a problem."""
    problem, line = access_line(cfg)
    out(
        line
        if not problem
        else words.problem(
            line,
            "An agent in a container gets no sign-in of its model tool's"
            if runtime(cfg) != 'none' or (cfg.get('mode') == 'real' and not on_this_computer(cfg))
            else 'No agent can sign in to its model tool',
            'See what the line says, then run doctor again',
        )
    )
    return problem
