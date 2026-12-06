"""Which model levels this computer's signed-in tool can use, found by asking and never by guessing from a name.
Per tier, one tiny request per candidate (the tool's own short names, in levels/<tool>.json: a starting guess until the
probe answers) with whatever the tool is signed in with; no key of the kit's is read, asked for or passed. The answer
is one of four plain statements, kept with the day in .factory/state/model-probe.json. A level that was not probed, or
did not answer `works`, is not used. Only this file reads the levels data."""

import json
import re
import tempfile
from datetime import date
from pathlib import Path

from freshstart import account
from hostos import refusal, textio

from sfk import adapters, agents
from sfk.common import LEVELS, clean_env

TIERS = LEVELS  # lowest first; which level is one up is decided in the core (agents.level_for)
WORKS, NOT_ON_PLAN, NO_TOOL, NO_ANSWER = (
    'works',
    'not on this plan',
    'tool not installed or not signed in',
    'no answer in time',
)
TIMEOUT = 60  # seconds a tool has to answer one tiny request
STALE_DAYS = 30  # an answer older than this is read as "not asked yet": a plan can change
ASK = 'Reply with the single word ok.'
SIGNED_OUT = re.compile(r'(?i)not (logged|signed) in|please (log|sign) ?in|/login|unauthori[sz]ed|authenticat|api key')
NOT_PLAN = re.compile(r'(?i)model|plan|subscription|upgrade|not (available|supported|allowed)|access|unknown')
FILE = '.factory/state/model-probe.json'


def _spec(tool):
    """The levels data of a tool: beside this package, read nowhere else."""
    return json.loads((Path(__file__).parent / 'levels' / (tool + '.json')).read_text(encoding='utf-8'))


def cost_sentence(tool, spec=None):
    n = sum(len(v) for v in (spec or _spec(tool))['tiers'].values())
    if not n:
        return 'This makes no requests: no level names are known for this tool, so its own default is used.'
    return (
        'This makes up to %d tiny requests on each sign-in, one per level, and uses what the tool is signed in with, '
        'not a key of ours.' % n
    )


def answer(r):
    """The four-way answer to one finished request `r` (None: the tool was not found)."""
    if r is None or r.returncode == 127:
        return NO_TOOL
    if r.returncode == 124:
        return NO_ANSWER
    text = '%s\n%s' % (r.stdout or '', r.stderr or '')
    if r.returncode == 0 and re.sub(r'[\W_]+', '', r.stdout or '').lower() == 'ok':
        return WORKS
    if SIGNED_OUT.search(text):
        return NO_TOOL
    return NOT_ON_PLAN if r.returncode != 0 and NOT_PLAN.search(text) else NO_ANSWER  # a sentence in reply: fail closed


def _env(cfg, tool, tmp):
    """What a tool is given: what an agent of the side that runs it is given (`account.agent_env`), not the owner's own
    home and not the project's `agent_env` secrets: the levels found are those of the sign-in an agent would use."""
    kind = type(adapters.for_model({'command': [tool]}))
    side = next((s for s, m in (cfg.get('models') or {}).items() if type(adapters.for_model(m)) is kind), '')
    return account.agent_env(cfg, side, tmp) if side else clean_env()


def probe(cfg, root, tool, tiers=None, spec=None, today=None):
    """Ask once per candidate of `tiers` (default: all) and write the answers; the first `works` settles a tier."""
    if refusal.agents_refused():  # a Windows host starts no agent: nothing is asked and nothing is written
        return {}
    spec, today = spec or _spec(tool), (today or date.today()).isoformat()
    if not any(spec['tiers'].values()):
        return {}  # no selectors: the tool's default is used, nothing is asked and nothing is written
    path = Path(root) / FILE
    saved = _load(path)
    got = saved.setdefault('tools', {}).setdefault(tool, {})
    saved['day'] = today
    with tempfile.TemporaryDirectory() as tmp:  # the sign-in folder an agent would be given, made once
        env, empty = None, Path(tmp, 'empty')  # the tool reads the instruction files of the folder it runs in
        empty.mkdir()
        gone = False  # a tool that is not there or not signed in answers the same for every level: ask no more
        for tier in tiers or [t for t in TIERS if t in spec['tiers']]:
            got[tier] = {'answer': NO_TOOL if gone else NO_ANSWER, 'day': today}
            for row in () if gone else spec['tiers'].get(tier, ()):
                model = {'command': spec['command'], 'model': row['name']}
                if spec.get('model_flag'):
                    model['model_flag'] = spec['model_flag']
                rt = adapters.for_model(model)
                env = env or _env(cfg, tool, tmp)  # made when the first request is made
                r = rt.run(ASK, str(empty), env, cfg, timeout=TIMEOUT)  # the project's own folder is not the tool's
                got[tier] = {'answer': answer(r), 'model': row['name'], 'day': today}
                if got[tier]['answer'] == WORKS or got[tier]['answer'] == NO_TOOL:
                    break  # a tool that is not there answers the same for every name
            gone = gone or got[tier]['answer'] == NO_TOOL
    path.parent.mkdir(parents=True, exist_ok=True)
    textio.write_text(path, json.dumps(saved, indent=2, sort_keys=True) + '\n')
    return got


def _load(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def recent(day, today):
    """Whether an answer given on `day` is at most STALE_DAYS old on `today`; an unreadable day is not recent."""
    try:
        return 0 <= (today - date.fromisoformat(str(day))).days <= STALE_DAYS
    except ValueError:
        return False


def working(root, tool, today=None):
    """{tier: selector} for the tiers the last probe answered `works` within STALE_DAYS, lowest first; empty when never
    probed (an older answer is read as not asked yet, and no request is made here)."""
    got = (_load(Path(root) / FILE).get('tools') or {}).get(tool)
    got, today = got if isinstance(got, dict) else {}, today or date.today()
    return {
        t: got[t]['model']
        for t in TIERS
        if isinstance(got.get(t), dict)
        and got[t].get('answer') == WORKS
        and got[t].get('model')
        and recent(got[t].get('day'), today)
    }


def due(root, in_use, today=None):
    """Of `in_use` ((tool, tier) pairs), those with no answer from today: only levels in use are probed again."""
    today = (today or date.today()).isoformat()
    tools = _load(Path(root) / FILE).get('tools') or {}
    return [
        (tool, tier)
        for tool, tier in in_use
        if not (
            isinstance(tools.get(tool), dict)
            and isinstance((tools[tool]).get(tier), dict)
            and tools[tool][tier].get('day') == today
        )
    ]


def levels_of(root, cfg):
    """{tool: {level: name}} the last probe found working, per tool the models run (a read, no request)."""
    tools = {Path(str((m.get('command') or [''])[0])).name for m in cfg['models'].values() if isinstance(m, dict)}
    return {t: working(root, t) for t in tools}


def level_of_run(cfg, role, cwd):
    """The level a run of `role` in `cwd` is given (for the run's record), '' when none: asks as `launch` does."""
    return agents.level_for(cfg, role, bool(agents.task_scope(cfg, role, cwd, agents.project_of(cwd)).get('risky')))


def answered(root, tool):
    """{level: the last plain answer} of the last probe of this tool, for the levels it asked."""
    got = (_load(Path(root) / FILE).get('tools') or {}).get(tool)
    return {t: v.get('answer', '') for t, v in (got if isinstance(got, dict) else {}).items() if isinstance(v, dict)}
