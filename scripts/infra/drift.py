"""The drift check: every `infra_drift_hours` the machine runs `infra_drift_cmd` on main's current version, in the plan
environment (read-only), and a difference opens one urgent card for the run of drift. It applies nothing.

The run is counted in the machine's own file `.factory/infra/drift.json` (when it last looked, whether the account
differed, the number of the run): drift belongs to the account, not to a version, and main may not move while someone
fixes the account by hand and breaks it again, so a version-based run could not tell the second drift from the first."""

import json
import shutil
import tempfile
from pathlib import Path

from hostos import textio

from sfk import release, selfreport, services
from sfk.common import FactoryError, now

from . import words
from .page import counts
from .run import BIN, ENVIRONMENT, read_back


def checked(root, cfg, sha):
    """(True when the account differs, the words of the difference). The command writes a plan where FACTORY_INFRA_PLAN
    says (binary), the show command reads it; a plan with anything made, changed, removed or replaced is a
    difference; a failing command is no answer."""
    from . import plan

    keep = Path(tempfile.mkdtemp(prefix='infra-drift-'))
    env = release.step_env(cfg, ENVIRONMENT, sha)
    env['FACTORY_INFRA_PLAN'] = str(keep / BIN)
    try:
        for key in ('infra_drift_cmd', 'infra_show_cmd'):
            done = release.run_at(root, cfg, sha, cfg[key], env)
            if done.returncode:
                secrets = [env[s['secret']] for s in services.listed(cfg) if s.get('environment') == ENVIRONMENT]
                raise FactoryError(services.scrub(done.stderr or done.stdout or 'it stopped', secrets))
        got = read_back(keep, done.stdout)
        return any(counts(got)), plan.words(got)
    finally:
        shutil.rmtree(keep, ignore_errors=True)


def pass_once(gh, cfg, root, out=print):
    if not cfg.get('infra_drift_cmd'):
        return
    mark = Path(root) / '.factory' / 'infra' / 'drift.json'
    try:
        last = json.loads(mark.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        last = {}
    t = now().timestamp()
    if t - last.get('at', t - 1e9) < cfg['infra_drift_hours'] * 3600:
        return
    try:
        differs, said = checked(root, cfg, release.main_versions(root, cfg, 1)[0])
    except (FactoryError, OSError, ValueError, IndexError) as e:
        out('infra drift: ' + words.DRIFT_FAILED % e)
        differs, said = last.get('drifting', False), ''
    run = last.get('run', 0) + (differs and not last.get('drifting'))
    mark.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(mark, json.dumps({'at': t, 'drifting': bool(differs), 'run': run}))
    if differs and said:
        files = [cfg['infra_dir'].strip('/') + '/**']
        selfreport.open_card(
            gh, cfg, 'drift-%d' % run, words.DRIFT_TITLE, words.DRIFT_WHY % said, words.DRIFT_ACCEPT, files
        )
