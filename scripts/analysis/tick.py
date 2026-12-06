"""What the runner does for the analysis on each of its passes: a little, within its bounds, through its own launch.
When the setting is on and main holds something described badly or not at all, ONE area is written and checked per
pass (a model run can last as long as `agent_timeout_minutes`, and a pass must not wait for dozens of them), within the
day's runs and the paragraphs this landing may rewrite. A failure is said and is never the pass's: the analysis only
orients."""

from codemap import MapError, builder, query

from analysis import checker, model, run, store
from sfk.common import FactoryError


def held(root, cfg, gh=None):
    """Plain words for why no model run may start now, else '': the team is paused, a role pause on the spec writer
    (the role these runs are made as) or a side pause stands, a halt stands, or another runner holds the project. The
    analysis asks for itself, whatever the runner asked before it: a model run is long, and the owner's stop is
    honoured by every kind of run."""
    from management import controls

    from sfk import controlled, halts

    why = halts.agents_held(cfg, root)
    force = controls.in_force(cfg, root)
    for side in ('primary', 'secondary'):  # which side the run is on is not known here: a pause of either holds it
        why = why or controlled.holds(force, '', 'spec_writer', side, controls.said)
    return why or (halts.hold(gh, cfg, root) if gh is not None else '')


def maybe(root, cfg, out=print, launch=None, gh=None):
    """One step of the refresh at main's head: nothing when the setting is off, a pause or halt stands or another
    runner holds the project, or the paragraphs of this landing are used; said when it could not run."""
    if cfg.get('analysis') != 'on':
        return None
    try:
        if held(root, cfg, gh):
            return None
        commit = builder.ensure(root, 'refs/remotes/origin/' + cfg['main'])
        areas = [a['id'] for a in (query.top(root, commit) or {}).get('areas', [])]
        state = run.load(root)
        used = state.get('kept', 0) if state.get('for') == commit else 0
        left = int(cfg.get('analysis_paragraphs_per_landing', 10)) - used
        if left <= 0 or not areas:
            return None
        launch = launch or model.launcher(cfg, root)
        folder = store.folder(root) / 'runs'
        other, same = checker.family(cfg, 'spec_writer')
        got = run.refresh(
            root,
            dict(cfg, analysis_paragraphs_per_landing=left),
            commit,
            areas,
            model.asker(launch, cfg, 'spec_writer', folder),
            model.asker(launch, other, 'spec_writer', folder),
            same,
            at_most=1,
        )
        run.keep(root, dict(run.load(root), **{'for': commit, 'kept': used + got['kept']}))
        return got
    except (FactoryError, MapError, OSError, ValueError) as e:  # MapError: no main to read yet, among others
        out('analysis not refreshed: %s' % e)
        return None
    except Exception as e:  # noqa: BLE001  any other fault of the analysis is said too: it only orients, never stops the runner
        out('analysis not refreshed: %s: %s' % (type(e).__name__, e))
        return None
