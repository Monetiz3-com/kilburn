"""What the plan's trace says in plain words: the owner's lines about it (for the plan screen and the planner's brief).
The trace check itself, which decides what may land, is `sfk/trace.py`; this only words what it found."""

from sfk import leaks, trace


def summary(rtexts, retired, data):
    """The owner's lines about the trace, in plain words ([] when the plan holds no trace)."""
    from freshstart import planmeaning

    live, good = [r for r in rtexts if r not in retired], trace.sound(data, rtexts, retired)
    traced, new = ([r for r in live if k in good.get(r, {})] for k in ('touches', 'nothing_exists'))
    part, rest = [r for r in traced if 'missing' in good[r]], [r for r in live if r not in good]
    traced = [r for r in traced if r not in part]  # a requirement that is partly there is never counted as traced
    if not data:
        return planmeaning.drain()  # the note for acceptance lines in a language this check does not read
    out = [
        '%d of %d requirements are traced to code that exists, each with a line copied from it'
        % (len(traced), len(live))
    ]
    out += [
        '%s is partly there: %s exists and %s is missing'
        % (r, leaks.safe(good[r]['touches'][0]['path'], 60), leaks.safe(good[r]['missing'], 80))
        for r in part
    ]
    out += ['%d are new, and the plan says no code exists for them yet (%s)' % (len(new), ', '.join(new))] * bool(new)
    out += ['%d have no trace yet (%s)' % (len(rest), ', '.join(rest))] * bool(rest)
    left = [
        '%s leaves the area %s to no task: %s' % (r, a, leaks.safe(why, 80))
        for r in traced
        for a, why in good[r].get('unserved', {}).items()
    ]
    out += left[:2]
    for r in traced[: 2 - len(left[:2])]:
        t = good[r]['touches'][0]
        out.append('%s: %s: %s' % (r, leaks.safe(t['path'], 80), leaks.safe(t['quote'], 80)))
    bare = any(not t.get('symbol') for r in traced for t in good[r]['touches'])
    out += ['A quote with no "symbol" was not checked against the code map'] * bare
    return planmeaning.drain() + out + ['A copied line proves the file is real, not that it is the right one']


def screen_lines(root, head, wave_dir, prd):
    """The owner's lines about the trace in the plan pull request at `head` (none if there is no trace)."""
    from sfk.plan import requirement_lines, requirement_texts  # (the plan imports this module)

    _, data = trace.read(root, head, wave_dir)
    retired = {r for r, _, gone in requirement_lines(prd) if gone}
    return [] if isinstance(data, str) else summary(requirement_texts(prd), retired, data)
