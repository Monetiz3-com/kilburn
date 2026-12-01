"""The page's words about models, in the line the runner already leaves for the page: which level each job runs at, and
how many of the levels in use the tools confirmed. Words only: nothing that decides reads them."""

from pathlib import Path

from modelchoice import probe


def levels(cfg):
    """({level: [the jobs at it]}, {(tool, level)} in use) of the jobs that name a level and no model of their own."""
    groups, used = {}, set()
    for job, entry in sorted((cfg.get('jobs') or {}).items()):
        if isinstance(entry, dict) and entry.get('tier') and not entry.get('model'):
            groups.setdefault(entry['tier'], []).append(job.replace('_', ' '))
            model = (cfg.get('models') or {}).get(entry.get('side')) or {}
            used.add((Path(str((model.get('command') or [''])[0])).name, entry['tier']))
    return groups, used


def said(cfg, root, agents=''):
    """`agents` (the runner's own sentence) with the models first; unchanged when no job names a level."""
    groups, used = levels(cfg)
    if not groups:
        return agents
    sure = sum(1 for tool, level in used if level in probe.working(root, tool))
    line = '%s (%d of %d levels in use confirmed by the tools).' % (
        '; '.join('%s at %s' % (', '.join(jobs), level) for level, jobs in groups.items()),
        sure,
        len(used),
    )
    return ' '.join(x for x in (line, agents) if x)


def doctor(cfg, out):
    """What doctor says of the levels jobs run at: which, and that the choice of level is the kit's call and not
    measured (no real run has recorded how often a lower level passes first time); nothing when no job names one."""
    groups, _ = levels(cfg)
    if groups:
        out(
            "info    model levels: %s; the levels are the kit's call, not measured: a real run is what shows "
            'whether a lower level passes often enough to save work'
            % '; '.join('%s at %s' % (', '.join(jobs), level) for level, jobs in groups.items())
        )
