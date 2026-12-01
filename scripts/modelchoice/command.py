"""`factory model`: what level each job runs at and what the signed-in tools offer, in plain words. `probe` asks each
tool (a few tiny requests, said first, with whatever the tool is signed in with); `set JOB LEVEL` prepares the settings
change and changes nothing: `jobs` is read from main, so it takes effect only when the owner's approved change lands
there. The module imports nothing of the kit until it runs."""

import os

USAGE = 'factory model: no word shows each job; `probe` asks each tool for its levels; `set JOB LEVEL` prepares one'


def add(sub):
    s = sub.add_parser(
        'model', help='show the level each job runs at; `probe` asks the tools, `set JOB LEVEL` prepares'
    )
    s.add_argument('words', nargs='*', help='probe, or set JOB LEVEL')


def run(a, root, cfg, ready, runner_gh, merge_gh):
    return show(a.words, root, cfg) if a.cmd == 'model' else None


def tool_of(cfg, entry):
    model = cfg['models'].get(entry.get('side'))
    return os.path.basename(str(((model or {}).get('command') or [''])[0]))


def line(root, cfg, job, entry):
    from modelchoice import probe

    tool, level = tool_of(cfg, entry), entry.get('tier') or ''
    head = 'job %s: %s (%s)' % (job, entry.get('side'), tool)
    if entry.get('model'):
        return '%s, the model the settings name, %s (a level, if set, is not used)' % (head, entry['model'])
    if not level:
        return "%s, no level set: the tool's own model" % head
    name = probe.working(root, tool).get(level)
    if name:
        return '%s, level %s = %s, one level up on a second attempt if one is available' % (head, level, name)
    said = probe.answered(root, tool).get(level)
    why = "asked: '%s'" % said if said else 'not asked yet: run `factory model probe`'
    return "%s, level %s is not available (%s), so the tool's own model is used" % (head, level, why)


def show(words, root, cfg, out=print):
    """The words after `model`; returns the exit code."""
    from modelchoice import probe
    from sfk.common import FactoryError

    if not words:
        for job, entry in sorted(cfg['jobs'].items()):
            out(line(root, cfg, job, entry))
        return 0
    if words == ['probe']:
        try:
            for tool in sorted({tool_of(cfg, e) for e in cfg['jobs'].values()}):
                out('%s: %s' % (tool, probe.cost_sentence(tool)))
                for level, answer in probe.probe(cfg, root, tool).items():
                    out('  %s: %s' % (level, answer['answer']))
        except FactoryError as e:  # a tool that cannot start here: its words; an earlier tool's answers stay written
            out(str(e))
            return 1
        return 0
    if len(words) == 3 and words[0] == 'set' and words[1] in cfg['jobs'] and words[2] in probe.TIERS:
        out('The owner can approve this change to run job %s at level %s:' % tuple(words[1:]))
        out('  "jobs": {"%s": {"tier": "%s"}}' % tuple(words[1:]))
        out('Nothing has changed: `jobs` is read from main, so it takes effect when that change lands there.')
        return 0
    out(USAGE)
    return 2
