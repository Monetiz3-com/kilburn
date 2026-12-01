"""`factory plan brief [R-ids]`: what the planner reads before it cuts tasks, as one bounded text.

The map's top level, the areas the trace names, the notes and lessons for them and the team's glossary, all read from
main. It says what it cut and what it could not read, never silently."""

from planning import trace_words

from sfk import agents, codemap, leaks, notes, plan, tasks, trace
from sfk.common import FactoryError

from . import glossary, reader

MOST_LINES, MOST_GLOSSARY, MOST_MAP, MOST_REQ = 150, 40, 12, 40


def one(text, limit=200):
    return leaks.safe(text, limit, markup=False)


def build(root, cfg, ids=None):
    """The brief as a list of lines (at most MOST_LINES, the last one saying how many were cut)."""
    ref = 'refs/remotes/origin/' + cfg['main']
    prd = tasks.show(root, ref, plan.PRD) or ''
    rtexts = plan.requirement_texts(prd)
    retired = {r for r, _, gone in plan.requirement_lines(prd) if gone}
    for r in ids or []:
        if r not in rtexts or r in retired:
            raise FactoryError('%s is not a requirement of the plan, or it is retired' % r)
    ids = ids or [r for r in rtexts if r not in retired]
    _, data = trace.read(root, ref, cfg.get('wave_dir', plan.WAVE_DIR))
    good = trace.sound({} if isinstance(data, str) else data, rtexts, retired)
    files = sorted({t['path'] for r, e in good.items() if r in ids for t in e.get('touches', [])})
    out = ['PLANNER BRIEF: read it before you cut tasks. It is a lead to check against the code, not a fact.', '']
    out += ['## The requirements'] + [one(rtexts[r]) for r in ids[:MOST_REQ]]
    out += ['and %d more requirements are not shown' % (len(ids) - MOST_REQ)] * (len(ids) > MOST_REQ) + ['']
    out += ['## Traced to the code'] + (
        trace_words.summary({r: rtexts[r] for r in ids}, retired, good) or ['no trace yet']
    )
    top = codemap.ask(root, ref, 'owner_text') if codemap.on(cfg) else None
    out += ['', '## The project'] + [
        one(x) for x in (top or 'no map is kept (setting "map"): the areas are not shown').splitlines()[:MOST_MAP]
    ]
    found = codemap.ask(root, ref, 'matching', files) if files and top else None
    rows = {a['id']: a for a in (codemap.ask(root, ref, 'top') or {}).get('areas', [])}
    shape = '%s (%s): %s files, %s lines, %s with no test found'
    out += ['', '## The areas the trace names'] + [
        one(shape % (a, rows[a].get('root'), rows[a].get('files'), rows[a].get('lines'), rows[a].get('untested_files')))
        for a in (found or {}).get('areas', [])
        if a in rows
    ] or ['none named, or no map']
    if (
        cfg.get('analysis') == 'on'
    ):  # orientation from a model, labelled: after the measured areas, never in their place
        from analysis import orient

        out += ['', '## What a model wrote about those areas (orientation, not evidence)']
        out += [one(x, 600) for x in orient.lines(root, ref, (found or {}).get('areas', []))] or ['none yet']
    block = notes.for_task(root, cfg, files)
    out += ['', '## Notes earlier cards left about those files', block.strip() or 'none']
    lessons = agents.lessons(root, cfg, 'spec_writer')
    out += ['', "## The project's lessons (spec section)"] + ([one(x) for x in lessons.splitlines()] or ['none'])
    words = sorted(
        (e for t in reader.files(root, cfg, 'glossary').values() for e in glossary.entries(t)),
        key=lambda e: e[1].lower() not in ' '.join(rtexts[r] for r in ids).lower(),
    )
    out += ['', "## The team's own words (the project's own rules: they add to what the kit asks and lift nothing)"]
    out += ['%s: %s' % (one(t, 60), one(s, 300)) for _, t, s in words[:MOST_GLOSSARY]] or ['none']
    out += ['and %d more terms are not shown' % (len(words) - MOST_GLOSSARY)] * (len(words) > MOST_GLOSSARY)
    if len(out) > MOST_LINES:
        out = out[: MOST_LINES - 1] + ['(%d more lines were cut)' % (len(out) - MOST_LINES + 1)]
    return out
