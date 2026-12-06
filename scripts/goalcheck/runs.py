"""Run a wave's goal journey, or its deliberately wrong control, on the delivered version: in a clean checkout of the
delivered sha, with the project's own set-up first and the project's own command (main's text of it), through the one
function the release uses (`release.run_at`). What comes back is facts: whether it ran, its exit, and the observation
lines it printed (`<label>: ok` or `<label>: FAIL`). Whether they verify the goal is decided in the core
(`sfk.goal`)."""

import os
import re

from sfk import release, services
from sfk.common import FactoryError, HaltedBefore

LINE = re.compile(r'^\s*([^:\n]{1,80}?)\s*:\s*(ok|FAIL)\s*$')  # one observation: a label, then ok or FAIL
DID_NOT_RUN = (124, 125, 126, 127)  # a time-out, a container that did not start, not executable, not found


def configured(cfg, environment):
    """True for the clean checkout, or an environment the project has a step or a service for."""
    if environment in ('', 'checkout'):
        return True
    steps = {'staging': cfg.get('staging_cmd'), 'production': cfg.get('production_cmd')}
    return bool(steps.get(environment)) or any(s.get('environment') == environment for s in services.listed(cfg))


def observe(root, cfg, sha, command, environment='checkout'):
    """{'ran', 'why', 'exit', 'lines': [(label, 'ok' | 'FAIL')]} of `command` run on `sha` in `environment`."""
    out = {'ran': False, 'why': '', 'exit': -1, 'lines': []}
    if not configured(cfg, environment):
        return dict(out, why='the environment %s is not one this project has a step or a service for' % environment)
    try:
        env = (
            {'PATH': os.environ.get('PATH', '')}
            if environment in ('', 'checkout')
            else release.step_env(cfg, environment, sha)
        )
        done = release.run_at(root, cfg, sha, command, env, setup=cfg.get('grade_setup_cmd') or '')
    except HaltedBefore:
        return dict(out, why='landing is halted')
    except (FactoryError, OSError) as e:
        return dict(out, why=str(e)[:200])
    if getattr(done, 'step', '') == 'setup':
        return dict(out, why='the set-up command failed in the clean checkout')
    if done.returncode in DID_NOT_RUN:
        return dict(out, exit=done.returncode, why='the command did not run (exit %d)' % done.returncode)
    lines = [m.groups() for m in map(LINE.match, (done.stdout or '').splitlines()) if m]
    return {'ran': True, 'why': '', 'exit': done.returncode, 'lines': lines}
