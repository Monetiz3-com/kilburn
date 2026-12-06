"""Can this arrangement do a day's work? The core answers each job (`agents.no_tool`: the guard for the tool, the
project's reach, the mode, and the two families); this lists the jobs, finds the ways out by asking the core (and the
other stops of set-up) again on the changed settings, and says them. It reads the settings and this computer, makes no
model call and decides nothing: every refusal stays where it is."""

import itertools
import re
import shutil

from freshstart import signscan

from sfk import agents, answers, sandbox, setupstops, words
from sfk.common import FactoryError, config_problems, side_of

from . import arrangementwords as say
from . import family

JOBS = (  # what a day needs, with the role of the core that runs each (the plan is written in the chat itself)
    ('write the plan', None),
    ('criticise the plan and check it', 'plan_checker'),
    ('write the spec', 'spec_writer'),
    ('review the spec', 'spec_reviewer'),
    ('build', 'builder'),
    ('check the build', 'build_checker'),
    ('review the change', 'reviewer'),
)
NOT_KEPT = say.NOT_KEPT
RUNTIMES = ('docker', 'podman')
ORDER = ('box', 'real', 'claude', 'codex', 'typed')  # the ways that give up least first, a typed record last
LIVE = (
    'mode is practice',
    'deploy_goes_live is no',
)  # the stops a typed "nothing goes live" lifts (freshstart/repo.py)


def rows(cfg, root):
    """Each job of the day: (the job, its role, the tool that would run it, installed, why no tool may run it or '')."""
    out = []
    for job, role in JOBS:
        if not role:
            out.append((job, role, family.name_of(cfg.get('chat_family') or 'the tool of this chat'), True, ''))
            continue
        model = cfg['models'][side_of(cfg, role)]
        model = model if isinstance(model, dict) else {}  # a settings problem of its own, said by the settings check
        cmd = str((model.get('command') or [''])[0])
        try:
            tool, why = agents.adapters.for_model(model).name, agents.no_tool(cfg, root, role)
        except FactoryError as e:
            tool, why = cmd, str(e)
        out.append((job, role, tool, bool(shutil.which(cmd)), why))
    return out


def stops(cfg, root, typed=False):
    """[(job, role, tool, why)]: the jobs no tool may run here (a tool not installed is doctor's own line). With
    `typed`, as the owner's typed record that nothing here reaches a cloud would leave them: no guard's refusal."""
    from freshstart import hookless

    chat = cfg.get('chat_family') in family.NAMES  # a tool not said, or not known, has its own line (family.missing)
    return [
        (j, r, t, why)
        for j, r, t, _, why in rows(cfg, root)
        if why and (chat or r != 'plan_checker') and not (typed and hookless.is_refusal(why))
    ]


def _blocked(c, root, bad, typed):
    """What still stops set-up on settings `c`: a job with no tool, a problem the settings did not have (or the stop for
    a merge that may go live, which they did), and real work without a container; a typed record lifts two of them."""
    from freshstart import hookless

    jobs = [s for s in stops(c, root) if not (typed and hookless.is_refusal(s[3]))]
    probs = [
        p
        for p in config_problems(c, root)
        if (p not in bad or p.startswith(LIVE)) and not (typed and p.startswith(LIVE))
    ]
    return jobs or probs or sandbox.real_work_problem(c)


@signscan.once
def choices(cfg, root, bad=None, setup=False, typed_first=False):
    """The smallest sets of changes after which nothing stops, as tuples of keys: box (a container), typed (the owner's
    record), or claude or codex (that one tool builds and reviews, with one family allowed: set-up asks for the same
    model on both sides, and only then whether one family may do both). Each set is found by asking the core and the
    settings check again, so it is named only if it works. [] when none does. In set-up no container is named: it
    does not write the settings of one, so a set-up that chose real work would stop on that. With `typed_first` the
    owner's typed record alone comes before the others (a practice project that shows no sign of a deploy)."""
    base, bad = stops(cfg, root), config_problems(cfg, root) if bad is None else bad
    if not base and not _blocked(cfg, root, bad, False):
        return []
    box = next((r for r in RUNTIMES if shutil.which(r)), '')
    sb = dict(cfg.get('sandbox') or {}, runtime=box, image=(cfg.get('sandbox') or {}).get('image') or 'x')
    options = {  # each changes settings the core then reads again; 'typed' changes none (its record is filtered)
        'box': {'mode': 'real', 'sandbox': sb}
        if box and not setup and not sandbox.tool_problem(dict(cfg, sandbox=sb))[0]
        else None,
        'real': {'mode': 'real', 'sandbox': dict(cfg.get('sandbox') or {}, where='this-computer')}
        if not sandbox.on_this_computer(cfg)
        else None,
        'typed': {},
    }
    entries = {family.tool_of_family(m): m for m in cfg['models'].values() if isinstance(m, dict)}
    for tool in ('claude', 'codex'):
        if tool in entries:
            options[tool] = {
                'models': {'primary': entries[tool], 'secondary': entries[tool]},
                'require_two_families': False,
            }
    found = []
    for size in (1, 2, 3):
        for names in itertools.combinations([k for k in options if options[k] is not None], size):
            if 'claude' in names and 'codex' in names:
                continue
            c = dict(cfg, **{x: v for k in names for x, v in options[k].items()})
            if not any(set(f) <= set(names) for f in found) and not _blocked(c, root, bad, 'typed' in names):
                found.append(names)
    mine = cfg.get('chat_family')  # of two ways that differ only in the tool, the chat's own tool is the first
    return sorted(
        found,
        key=lambda n: (
            not (typed_first and n == ('typed',)),
            'typed' in n,
            len(n),
            [k != mine for k in n if k in family.NAMES],
            [ORDER.index(k) for k in n],
        ),
    )


@signscan.once
def ways(cfg, root, bad=None, setup=False, chat=False):
    """The ways out as lines of text (`arrangementwords.way`), for the sets `choices` finds."""
    from freshstart import deploysigns

    bad = config_problems(cfg, root) if bad is None else bad
    ctx = dict(
        box=next((r for r in RUNTIMES if shutil.which(r)), ''),
        ready=bool((cfg.get('sandbox') or {}).get('image') and (cfg.get('sandbox') or {}).get('runtime') in RUNTIMES),
        files=deploysigns.digest(root, cfg).split(':')[1],
        live=any(p.startswith(LIVE) for p in bad),
        reach=answers.REACH_TYPED,
        chat=family.NAMES.get(cfg.get('chat_family'), ''),
        file=say.FILE_NO if chat else '',  # where the answers came from a file, the way says that file is no record
    )
    first = cfg.get('mode') == 'practice' and ctx['files'] == '0' and not deploysigns.signs(root, cfg)
    return [say.way(names, dict(ctx, first=first)) for names in choices(cfg, root, bad, setup, first)]


def voided(cfg, root):
    """'' or the sentence that says which files made the owner's typed answer stop standing (added or changed)."""
    if cfg.get('destructive_reach') != 'no':
        return ''
    ok, changed = setupstops.stands(cfg, root, answers.REACH_ITEM)
    from freshstart import repo as repo_words

    return '' if ok or not changed else say.VOIDED % repo_words.which_changed(changed)


@signscan.once
def says(cfg, root, setup=False, typed=False, chat=False):
    """('', []) when every job has a tool; else (what stops, in short, and the ways out as lines of text)."""
    if not (base := stops(cfg, root, typed)):
        return '', []
    group = {}
    for j, _, t, why in base:
        group.setdefault((t, re.split(r'\. |: use ', why)[0]), []).append(j)
    what = '; '.join('%s (%s): %s' % (' and '.join(js), t, why) for (t, why), js in group.items())
    live = [p for p in config_problems(cfg, root) if p.startswith(LIVE)]  # the stop for practice mode comes with it
    head = voided(cfg, root) + say.HEAD + what + ''.join('. Also: ' + p for p in live)
    return head, ways(cfg, root, None, setup, chat)


@signscan.once
def problem(cfg, root):
    """The doctor's line: the problem and each way out, or ''."""
    head, out = says(cfg, root)
    todo = 'Choose one of these ways:\n' + '\n'.join(say.numbered(out)) if out else say.NONE
    return words.problem(head, say.MEANS, todo) if head else ''


@signscan.once
def stop(cfg, root, chat=False, typed=False):
    """The text set-up stops with, or '': what stops, that nothing was written, and the ways out; for a chat it ends
    with the choices as a question to read to the owner."""
    head, out = says(cfg, root, True, typed, chat)
    ask = say.ASK if chat else say.CHOOSE
    box = next((r for r in RUNTIMES if shutil.which(r)), '')  # installed: it is asked to answer when it is set up
    tail = '\n\n' + say.CONTAINER % box if box and not typed and any(hookless_in(x) for x in stops(cfg, root)) else ''
    return (
        '%s%s\n%s\n%s%s' % (say.STOPPED, head, ask, '\n'.join(say.numbered(out) if out else [say.NONE]), tail)
        if head
        else ''
    )


@signscan.once
def also(cfg, root, chat=False):
    """What a stop of set-up that comes first adds, so that the owner meets both at once: '' or this stop."""
    return '\n\n' + stop(cfg, root, chat) if stops(cfg, root) else ''


def hookless_in(stop_row):
    """True when a stopped job's reason is the guard's refusal, the one a typed record that nothing reaches lifts."""
    from freshstart import hookless

    return hookless.is_refusal(stop_row[3])


def asks_reach(cfg, root):
    """True when the guard of a tool is among what stops, and so the owner's typed record that nothing here reaches a
    cloud would lift part of it (what else stops is said when it is typed)."""
    return any(hookless_in(x) for x in stops(cfg, root))


@signscan.once
def ask_reach(ask, cfg, root, body):
    """Where set-up would stop for the guard and the owner's typed no would lift it, ask the question right here, in
    plain words, with what was found. A "no" is put in `body` as the answer the typed words are then recorded for (at
    the owner's yes to write, as for the question set-up asks elsewhere); anything else leaves the stop. A "no" in an
    answers file is never this: the question is a typed one."""
    from freshstart import deploysigns, hookless

    if not asks_reach(cfg, root):
        return False
    tools = [t for t in hookless.TOOLS if shutil.which(t)]
    seen = deploysigns.signs(root, cfg)
    signs = [x for x in seen if not x.startswith('not read')][:3]
    files = deploysigns.digest(root, cfg).split(':')[1]
    found = say.found(tools, signs, files, len(signs) < len(seen))
    ok = lambda v: None if str(v).strip().lower() in ('', 'no', 'yes') else say.REACH_BAD  # noqa: E731
    sentence = say.REACH % (
        found,
        say.FILE_NO if getattr(ask, 'answers', None) is not None else '',
        # 'type no' only where nothing looks like a deploy, as for the way set first (`ways`)
        say.PRACTICE_HINT if cfg.get('mode') == 'practice' and files == '0' and not seen else '',
    )
    if str(ask('reach_here', sentence, '', ok)).strip().lower() == 'no':
        body['destructive_reach'] = 'no'  # the typed words are asked for, and recorded, at the owner's yes to write
        return True
    return False
