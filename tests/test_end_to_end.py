"""The whole walk of a small project, step by step (tests/walk.py), and the same walk as `factory demo`."""

import json
import os
import re
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from _paths import slow

import fake  # noqa: F401  (puts scripts/ on the import path)
from sfk import queue

TESTS = Path(__file__).resolve().parent


class TheWalk(unittest.TestCase):
    """Both walks, through `factory demo` (every step done, exit 0), and a demo that fails when a step does."""

    def setUp(self):
        from helpers import need_openssl

        need_openssl()  # the walks sign the owner's approvals with the real openssl

    @slow
    def test_the_demo_prints_every_step_in_plain_words_and_ends_with_every_step_done(self):
        import io
        from contextlib import redirect_stdout

        import factory

        out = io.StringIO()
        with redirect_stdout(out):
            code = factory.main(['demo'])
        text = out.getvalue()
        from maintainers import demo

        shown = demo.walks()
        every = [step for _, walk in shown for step in walk.STEPS]
        self.assertEqual([w for _, w in every if w], [], 'a step still waits for something')
        self.assertEqual(code, 0, text)
        self.assertIn('step 1 of %d: set up answers write a usable config ... done' % len(every), text)
        self.assertIn('step %d of %d: ' % (len(every), len(every)), text)
        self.assertEqual(text.strip().splitlines()[-1], 'every step is done', text)
        first = text.splitlines()[
            0
        ]  # before any step finishes, it says what is coming and that steps print as they end
        self.assertIn('walks %d steps of three projects' % len(every), first)
        self.assertIn('each step prints as it finishes', first)
        # nothing else is said: a heading, a step line, the first and the last, never a line from inside a step
        titles = {title for title, _ in shown}
        for line in text.splitlines():
            self.assertTrue(
                line in titles
                or re.fullmatch(r'step \d+ of \d+: .+ \.\.\. .+', line)
                or line == first
                or line == 'every step is done',
                'the demo said something that is not a heading or a step: %r' % line,
            )

    def test_the_demo_exits_non_zero_when_a_step_fails(self):
        import io
        from contextlib import redirect_stdout

        import factory

        out = io.StringIO()
        with mock.patch.object(queue, 'run', lambda *a, **k: []), redirect_stdout(out):
            code = factory.main(['demo'])
        self.assertEqual(code, 1)
        self.assertIn('the queue opens the card for the first task ... FAILED', out.getvalue())
        self.assertIn('the spec writer writes the spec ... not reached', out.getvalue())


# Each case takes away the code of one piece: where it lives (a dotted path), its name, a little code to run first
# (it can use `orig`, the piece as it was), what stands in its place, which walk, and the step at which that walk must
# stop. A case is run in a process of its own, four at a time: each one is a whole walk.
STALE_PLAN = """
memo = []
def loose(rows):
    # an offer that is never withdrawn: a plan offered once stays offered after it has landed
    got = orig(rows)
    plans = [w for w in got if w['item'].startswith('plan/')]
    if plans:
        memo[:] = plans
    return got + [m for m in memo if m not in got]
"""
SKIP_URGENT_REVIEW = """
def skip(f, cfg, pr, acc):
    d = orig(f, cfg, pr, acc)
    if f.get('kind') == 'urgent' and d.get('run') == 'build_checker':
        return flow.merge_wait(pr, cfg, 'review', True)  # straight to the owner: the urgent fix is never reviewed
    return d
"""
NEVER_CLOSES = """
class Quiet:
    def __init__(self, gh):
        self.gh = gh
    def __getattr__(self, name):
        return getattr(self.gh, name)
    def close_issue(self, n):
        pass
def quiet(gh, cfg, root, issue, me, **kw):
    return orig(Quiet(gh), cfg, root, issue, me, **kw)
"""
TRUST_THE_COMMENT = """
def trusting(comments, runner_login):  # reads the counts from the comment and never from the history
    cid, state = None, {}
    for c in reversed(comments):
        if (c.get('user') or {}).get('login', '').lower() != runner_login.lower():
            continue
        m = flow.STATE_RE.search(c.get('body') or '')
        if m:
            cid, state = c['id'], json.loads(m.group(1))
            break
    return cid, state
"""
PAGE_COUNTS_NOTHING_LANDED = """
class Shim:
    def __getattr__(self, name):
        return getattr(orig, name)
    def landed(self, *a, **k):
        return {}
"""
LANDER_STEP_IGNORES_ADOPTION = """
import adoption.cutover as cut
old_lander = cut.lander_set
def no_adoption(gh, cfg, root):
    return old_lander(gh, dict(cfg, adoption='enforce'), root)
cut.WHO[no_adoption] = cut.WHO[old_lander]
cut.lander_set = no_adoption
"""
REMOVALS = (
    ('onboarding.wizard', 'run', '', 'lambda *a, **k: 1', 'Walk', 'set up answers write a usable config'),
    (
        'sfk.plan',
        'open_change',
        '',
        "mock.Mock(side_effect=FactoryError('no plan'))",
        'Walk',
        'the plan is opened as a pull request with its card',
    ),
    (
        'sfk.plan',
        'check',
        '',
        'lambda *a, **k: []',
        'Walk',
        'a plan with an open question is refused by the plan check',
    ),
    (
        'sfk.mergejob',
        'grade',
        '',
        "lambda w, m, rules, *a, **k: '' if rules['kind'] == 'behaviour' else orig(w, m, rules, *a, **k)",
        'Walk',
        'a build that fails its acceptance test is stopped by the gate',
    ),
    (
        'sfk.flow',
        'build_ready',
        '',
        "lambda f, cfg, acc: any(v == 'approved' for v in f['check_reviews'].values())",
        'Walk',
        'a risky card needs the planning sides review as well as the check',
    ),
    (
        'sfk.mergejob',
        'grade',
        '',
        'lambda w, m, rules, *a, **k: orig(w, m, dict(rules, manifest_only=True), *a, **k)',
        'Walk',
        'a spec without an acceptance test is refused and written again',
    ),
    (
        'lessons.propose',
        'evidence',
        '',
        'lambda *a, **k: []',
        'Walk',
        'a lesson is proposed from the miss two cards shared',
    ),
    (
        'sfk.hidden',
        'sync',
        '',
        'lambda *a, **k: None',
        'Walk',
        'a hidden check is copied to the machine and stays out of the repository',
    ),
    (
        'sfk.mergejob',
        'hidden_failures',
        '',
        "lambda *a, **k: ''",
        'Walk',
        'a planted fault is caught by the hidden check and the page says nothing',
    ),
    (
        'sfk.mergejob',
        'missing_approvals',
        '',
        'lambda labels, approved, cfg, *a, **k: orig(set(labels) - {"security"}, approved, cfg, *a, **k)',
        'Walk',
        'the risky card lands with the check the planning sides review and the owner',
    ),
    (
        'sfk.flow',
        'read_state',
        TRUST_THE_COMMENT,
        'trusting',
        'Walk',
        'editing the runners state comment to zero changes nothing',
    ),
    (
        'sfk.mergejob',
        'status_held',
        '',
        'lambda *a, **k: False',
        'Walk',
        'a change waiting for the owner does not keep the machine loop awake',
    ),
    ('sfk.approvals', 'signature_problem', '', "lambda *a, **k: ''", 'Walk', 'the owners record lands the card'),
    (
        'sfk.mergejob',
        'judge_problem',
        '',
        "lambda *a, **k: ''",
        'Walk',
        'a judging command that always passes is refused',
    ),
    (
        'sfk.flow',
        'removed_record',
        '',
        'lambda *a, **k: []',
        'Walk',
        'a card whose state comment was deleted is held in words and nothing runs on it',
    ),
    (
        'sfk.decisions',
        'chosen',
        '',
        "lambda *a, **k: ''",
        'Walk',
        'the owner clears the held card from the page',
    ),
    (
        'sfk.queue',
        'sort_out',
        '',
        'lambda *a, **k: ([], {}, [])',
        'Walk',
        'the queue opens the card for the first task',
    ),
    ('sfk.queue', 'run', '', 'lambda *a, **k: []', 'Walk', 'the queue opens the card for the first task'),
    (
        'sfk.runner',
        'tick',
        '',
        'lambda *a, **k: []',
        'Walk',
        'the plan checker reads the plan and the plan waits for the owner',
    ),
    (
        'sfk.mergejob',
        'missing_approvals',
        '',
        'lambda *a, **k: []',
        'Walk',
        'the plan checker reads the plan and the plan waits for the owner',
    ),
    (
        'sfk.mergejob',
        'owner_records',
        '',
        'lambda *a, **k: (set(), [], None)',
        'Walk',
        'the owners record approves the plan and it lands on main',
    ),
    (
        'sfk.page',
        'waiting_items',
        STALE_PLAN,
        'loose',
        'Walk',
        'the owners record approves the plan and it lands on main',
    ),
    (
        'sfk.flow',
        'build_review',
        '',
        "lambda f, cfg, pr, acc: flow.D('review', run='reviewer2', note='skipped')",
        'Walk',
        'the build is checked',
    ),
    (
        'sfk.flow',
        'build_review',
        SKIP_URGENT_REVIEW,
        'skip',
        'Walk',
        'an urgent fix nobody planned is sorted built first reviewed after and lands',
    ),
    ('sfk.runner', 'step', NEVER_CLOSES, 'quiet', 'Walk', 'the card is closed as done'),
    (
        'sfk.page',
        'post',
        '',
        'lambda *a, **k: None',
        'Walk',
        'the spec writer writes the spec',
    ),  # the page body is read here
    (
        'sfk.flow',
        'requirements_changed',
        '',
        'lambda f: []',
        'Walk',
        'changing one requirement sends back only the card that serves it',
    ),
    (
        'sfk.selfreport',
        'is_machine_card',
        '',
        'lambda *a, **k: False',
        'Walk',
        'an urgent fix nobody planned is sorted built first reviewed after and lands',
    ),
    ('sfk.release', 'staging', '', 'lambda *a, **k: None', 'Walk', 'staging verifies the landed version'),
    ('sfk.release', 'promote', '', "lambda *a, **k: 'nothing'", 'Walk', 'the owner promotes it to production'),
    (
        'lessons.propose',
        'propose',
        '',
        "mock.Mock(side_effect=FactoryError('no lessons'))",
        'Walk',
        'a lesson is proposed from the miss two cards shared',
    ),
    (
        'sfk.runner',
        'release',
        '',
        "lambda gh, cfg, n, choice=None, m=None: orig(gh, cfg, n, choice, m) if choice == 'retry' else 'nothing'",
        'Walk',
        'a card that cannot be built is parked and the owner drops it by the record the page offers',
    ),
    (
        'sfk.mergejob',
        'missing_approvals',
        '',
        "lambda labels, approved, cfg, *a, **k: orig(set(labels) - {'spec'}, approved, cfg, *a, **k)",
        'Walk',
        'the spec is checked and reviewed',
    ),
    (
        'sfk.tasks',
        'landed',
        '',
        "lambda root, ref: {k: v for k, v in orig(root, ref).items() if not k.endswith('.s')}",
        'Walk',
        'the spec lands on main',
    ),
    (
        'sfk.flow',
        'decide',
        '',
        "lambda f, cfg: (lambda d: dict(d, run=None) if d.get('run') == 'builder' else d)(orig(f, cfg))",
        'Walk',
        'the builder builds',
    ),
    (
        'sfk.flow',
        'checks_failed',
        '',
        "lambda f, cfg, stage, run, fails, head: flow.D('human', note='stop') if run == 'builder' "
        'else orig(f, cfg, stage, run, fails, head)',
        'Walk',
        'the gate passes on the rebuilt build',
    ),
    (
        'sfk.mergejob',
        'missing_approvals',
        '',
        'lambda labels, approved, cfg, every=False, waived=False: '
        'orig(labels, approved, cfg, every and bool({"plan", "lessons"} & set(labels)), waived)',
        'Walk',
        'the machine waits for the owners record',
    ),
    (
        'sfk.queue',
        'wave_order',
        '',
        'lambda paths: orig(paths)[:1]',
        'Walk',
        'a second plan adds the second requirement and the queue opens its card',
    ),
    (
        'sfk.mergejob',
        'owner_records',
        '',
        "lambda cfg, root, tid, head, n, kind, *a, **k: (set(), [], None) if kind == 'behaviour' "
        'else orig(cfg, root, tid, head, n, kind, *a, **k)',
        'Walk',
        'the owners record lands the card',
    ),
    ('sfk.page', 'adopt', PAGE_COUNTS_NOTHING_LANDED, 'Shim()', 'Walk', 'the page shows it done'),
    (
        'adoption.adopt',
        'run',
        '',
        "mock.Mock(side_effect=FactoryError('no facts'))",
        'HalfBuilt',
        'adopt writes the project facts and proposes what it measured through a pull request',
    ),
    (
        'sfk.mergejob',
        'observed',
        '',
        "lambda *a, **k: '#1 observed: nothing'",
        'HalfBuilt',
        'the spec is written checked and observed beside the old process',
    ),
    (  # the old queue lands it: a change of the factory that GitHub shows merged counts as landed
        'adoption.adopt',
        'counted_merges',
        '',
        'lambda *a, **k: []',
        'HalfBuilt',
        'the owner merges the spec through the old process',
    ),
    (  # ruling one: the owner is whoever signs in, never refused for a login among the accounts
        'onboarding.wizard',
        '_owners_problem',
        '',
        "lambda value, agents=(): 'that name is refused'",
        'HalfBuilt',
        'set up asks only what it cannot find and opens one settings pull request',
    ),
    (  # ruling two: the project's own ids stay its own, the kit's are card numbers
        'sfk.plan',
        'use_id_pattern',
        '',
        'lambda pattern: None',
        'HalfBuilt',
        'the owner writes the plan and the plan check is clean',
    ),
    (  # ruling three: while the old process lands work the factory says "ready; lands after the cut-over"
        'adoption.cutover',
        'held_notes',
        '',
        'lambda *a, **k: []',
        'HalfBuilt',
        'the page says the approved change lands after the cut over',
    ),
    (
        'sfk.mergejob',
        'post_once',
        '',
        "lambda *a: None if a[5].startswith('ready; lands') else orig(*a)",
        'HalfBuilt',
        'the page says the approved change lands after the cut over',
    ),
    (  # what the kit opens after the cut-over, the kit lands on the owner's approval
        'sfk.mergejob',
        'land_settings',
        '',
        "lambda gh, cfg, root, pr, *a, **k: '#%d settings change waits for the owner' % pr['number']",
        'HalfBuilt',
        'the owner approves the settings change the cut over opened and the factory lands it',
    ),
    (  # the cut-over does not end before main is protected the way the factory needs
        'adoption.cutover',
        'STEPS',
        '',
        "tuple((t, (lambda *a, **k: (True, '')) if c.__name__ == 'main_protected' else c) for t, c in orig)",
        'HalfBuilt',
        'the owner merges the settings change the cut over opened',
    ),
    (  # the hand-over to the old queue holds while the cut-over is under way and the old queue is frozen
        'adoption.cutover',
        'hold_reason',
        '',
        "lambda *a, **k: ''",
        'HalfBuilt',
        'with the hand over switched on nothing is handed over while the cut over is under way',
    ),
    (  # the lander step is not done while the factory still only observes
        'adoption.cutover',
        'STEPS',
        LANDER_STEP_IGNORES_ADOPTION,
        'tuple((t, no_adoption if c is old_lander else c) for t, c in orig)',
        'HalfBuilt',
        'a hand edit of the lander alone does not end the cut over',
    ),
    (  # ruling four: the factory's own plan in observe mode is judged by its own checks
        'sfk.flow',
        'gate_names',
        '',
        'lambda cfg, own=False: orig(cfg, False)',
        'HalfBuilt',
        'the plan checker reads it and the owner approves it on the page',
    ),
    (  # T32: what the plan pull request changes is read from its diff, so a document of the project can not slip in
        'sfk.plan',
        'changed_files',
        '',
        'lambda *a, **k: None',
        'HalfBuilt',
        'plan open makes one pull request and touches no document of the project',
    ),
    (  # T32: the build's review is what the machine reads before it says the build was checked
        'sfk.flow',
        'build_review',
        '',
        'lambda *a, **k: None',
        'HalfBuilt',
        'the build is built gated and checked',
    ),
    (  # T32: protecting main is the owner's command, and the cut over ends only when main is protected
        'onboarding.setup',
        'protect',
        '',
        'lambda *a, **k: None',
        'HalfBuilt',
        'the owner protects main with the command and the cut over ends',
    ),
    (  # T32: the parents a landing closes are decided by the factory's own lander
        'sfk.mergejob',
        'parent_closes',
        '',
        'lambda *a, **k: None',
        'HalfBuilt',
        'the factory lands the approved change and the projects checks stay green',
    ),
    (  # a gate is proved by a fault planted in what it guards
        'sfk.gates',
        'with_fault',
        '',
        'lambda *a, **k: None',
        'JvmWalk',
        'set up finds two gates and proves each by a planted fault',
    ),
    (  # a quoted line is looked for in the file on main
        'sfk.trace',
        'entry_problems',
        '',
        'lambda *a, **k: []',
        'JvmWalk',
        'a trace that quotes a line the file does not hold is refused',
    ),
    (  # the spec may land the smallest stub of the class its test names, and nothing else of the code
        'sfk.mergejob',
        'stubs_of',
        '',
        'lambda m: []',
        'JvmWalk',
        'a spec with no stub and a spec naming code that is not there are each refused',
    ),
    (  # a spec's Changes names code that is on main
        'sfk.codemap',
        'design_problems',
        '',
        'lambda *a, **k: []',
        'JvmWalk',
        'a spec with no stub and a spec naming code that is not there are each refused',
    ),
    (  # a change runs the gates its files touch
        'sfk.gateprofile',
        'touched_gates',
        'from sfk import gateprofile',
        'lambda cfg, root, changed, ref, deleted=False: gateprofile.gates_of(cfg)',
        'JvmWalk',
        'a scala change runs the sbt gate and not the web gate and the full run runs every gate',
    ),
    (  # everything runs on a schedule on main's tip
        'sfk.fullrun',
        'keep',
        '',
        'lambda *a, **k: False',
        'JvmWalk',
        'a scala change runs the sbt gate and not the web gate and the full run runs every gate',
    ),
    (  # a pack's server is started, waited for and stopped at the landing step, after the owner approved
        'sfk.mergejob',
        'pack_proof',
        '',
        "lambda *a, **k: ''",
        'JvmWalk',
        'the owner approves the pack and it lands on main',
    ),
    (  # a settings change is shown to the owner as each key changed, old and new
        'reporting.settingswords',
        'words',
        '',
        "lambda *a, **k: ''",
        'JvmWalk',
        'the owner gives the project a staging command by a settings change and the factory lands it',
    ),
    (  # a settings file that fails the rule check never lands, approved or not
        'sfk.settingschange',
        'check',
        '',
        'lambda *a, **k: []',
        'JvmWalk',
        'a settings file that fails the rule check is refused whatever the owner approves',
    ),
    (  # a release waits for the full run of every gate (the walk marks the step it is at, so the rest is unchanged)
        'sfk.fullrun',
        'passed_on',
        'import walk_jvm',
        'lambda *a, **k: walk_jvm.AT_RELEASE.exists() or orig(*a, **k)',
        'JvmWalk',
        'a release waits for the full run and a failing web gate stops it with its reason on the page',
    ),
)

WORKER = """
import json, pkgutil, sys
sys.path.insert(0, {tests!r})
import _paths  # noqa: F401
from unittest import mock
from sfk import flow
from sfk.common import FactoryError
import walk, walk_jvm
target = pkgutil.resolve_name({target!r})
orig = getattr(target, {attr!r})
{prelude}
with mock.patch.object(target, {attr!r}, {replacement}):
    print(json.dumps((walk_jvm if {walk!r} == 'JvmWalk' else walk).{walk}().run()))
"""


class TheHalfBuiltWalkInTheFastSet(unittest.TestCase):
    """The fast set's one whole walk: a half-built project adopted and taken through the cut-over (about half a minute).
    The demo and the new-project walk are in the full set."""

    def setUp(self):
        from helpers import need_openssl

        need_openssl()  # the walks sign the owner's approvals with the real openssl

    def test_every_step_of_the_half_built_walk_is_done(self):
        from walk_old import HalfBuilt

        results = HalfBuilt().run()
        self.assertEqual([r for r in results if r[1] != 'done' and not r[1].startswith('waits for')], [], results)


# A backstop, not an expectation: one removal case takes 31 s (median), 121 s (p90) and 210 s (the slowest) on 4 idle
# cores, one at a time (66 cases, 874 s in all with 4 at once). 2000 s is about ten times the slowest, so a computer
# that is ten times slower (the whole set on every core of a laptop at once) still ends the walk; a walk that waits
# for ever does not.
WALK_LIMIT = 2000


def removal_problem(case):
    target, attr, prelude, replacement, walk, name = case
    code = WORKER.format(
        tests=str(TESTS), target=target, attr=attr, prelude=prelude, replacement=replacement, walk=walk
    )
    try:
        r = subprocess.run(
            [sys.executable, '-c', code], capture_output=True, text=True, timeout=WALK_LIMIT, cwd=str(TESTS.parent)
        )
    except subprocess.TimeoutExpired as e:  # name the piece, with what the walk had said by then
        return '%s.%s: the walk did not end in %d seconds: %s' % (target, attr, WALK_LIMIT, (e.stdout or b'')[-300:])
    if r.returncode != 0:
        return '%s.%s: the walk did not run: %s' % (target, attr, r.stderr.strip()[-300:])
    results = json.loads(r.stdout.strip().splitlines()[-1])
    first = next((x for x in results if x[1].startswith('FAILED')), None)
    if first is None or first[0] != name:
        return '%s.%s: expected the walk to stop at %r, it stopped at %r' % (target, attr, name, first and first[0])
    later = [x for x in results[results.index(first) + 1 :] if x[1] != 'not reached']
    return '%s.%s: steps after the failure ran: %s' % (target, attr, later) if later else ''


MODULES = 6  # the removal rows are run by six modules (test_end_to_end_removals_1 to 6): one worker each, in parallel


def removals_slice(n):
    """The rows module `n` (1 to MODULES) runs: every MODULES-th row, so each module gets early steps and late ones."""
    return REMOVALS[n - 1 :: MODULES]


def pool_width(cores=None):
    """How many walks one removal module runs at once: the machine's cores (at most 16) shared among the modules that
    run together, rounded up, at least one. The whole set is then about as wide as the machine, and no walk is starved
    of its own time (WALK_LIMIT is for one walk)."""
    return max(1, -(-min(cores or os.cpu_count() or 1, 16) // MODULES))  # rounded up: never less than the cores


def run_removals(n):
    """The problems of module `n`'s rows: each a whole walk in a subprocess, `pool_width()` at a time."""
    with ThreadPoolExecutor(max_workers=pool_width()) as pool:
        return [p for p in pool.map(removal_problem, removals_slice(n)) if p]


class OneRemovalInTheFastSet(unittest.TestCase):
    """The piece that opens the walk's plan check is taken away and the walk must stop at the step that needs it
    (about ten seconds): the mechanism of the slow class below, seen before a push. A step added or moved in a walk
    that moves where a removal stops is seen here for the early steps, and by the slow class for the rest."""

    def setUp(self):
        from helpers import need_openssl

        need_openssl()

    def test_removing_the_plan_check_stops_the_walk_at_the_refusal_of_an_open_question(self):
        case = next(c for c in REMOVALS if (c[0], c[1]) == ('sfk.plan', 'check'))
        self.assertEqual(removal_problem(case), '')


class TheSixModulesHoldEveryRemovalOnce(unittest.TestCase):
    def test_together_the_slices_are_exactly_the_rows_of_removals_none_twice_none_missing(self):
        rows = [row for n in range(1, MODULES + 1) for row in removals_slice(n)]
        self.assertEqual(len(rows), len(REMOVALS))
        self.assertEqual(sorted(map(repr, rows)), sorted(map(repr, REMOVALS)))

    def test_there_is_a_module_for_each_slice_and_each_runs_its_own(self):
        names = sorted(p.name for p in TESTS.glob('test_end_to_end_removals_*.py'))
        self.assertEqual(names, ['test_end_to_end_removals_%d.py' % n for n in range(1, MODULES + 1)])
        for n in range(1, MODULES + 1):
            text = (TESTS / names[n - 1]).read_text()
            self.assertIn('run_removals(%d)' % n, text, names[n - 1])

    def test_the_pool_is_the_machines_cores_shared_among_the_modules_and_never_empty(self):
        self.assertEqual([pool_width(c) for c in (1, 4, 6, 12, 18, 64)], [1, 1, 1, 2, 3, 3])
        self.assertEqual(pool_width(), -(-min(os.cpu_count() or 1, 16) // MODULES))


def unresolved(rows):
    """What a removal row names that is not there: its module, its attribute, or the step of its walk. A row left behind
    by a rename would stop at "the walk did not run" in the slow set; this finds it in the fast one."""
    import pkgutil

    import walk
    import walk_jvm

    walks = {'Walk': walk.Walk, 'HalfBuilt': walk.HalfBuilt, 'JvmWalk': walk_jvm.JvmWalk}
    found = []
    for target, attr, _, _, walk_name, step in rows:
        try:
            target_obj = pkgutil.resolve_name(target)
            if not hasattr(target_obj, attr):
                found.append('%s.%s: %s has no %s (the row for %r)' % (target, attr, target, attr, step))
        except (ImportError, AttributeError) as e:
            found.append('%s.%s: %s (the row for %r)' % (target, attr, e, step))
        names = [f.__name__.replace('_', ' ') for f, _ in getattr(walks.get(walk_name), 'STEPS', [])]
        if step not in names:
            found.append('%s.%s: %r is not a step of %s' % (target, attr, step, walk_name))
    return found


class EveryRemovalRowNamesWhatIsThere(unittest.TestCase):
    def test_every_target_and_step_a_removal_row_names_exists(self):
        self.assertEqual(unresolved(REMOVALS), [])

    def test_a_row_naming_a_module_an_attribute_or_a_step_that_is_not_there_is_found(self):
        good = ('sfk.queue', 'run', '', 'None', 'Walk', 'set up answers write a usable config')
        self.assertEqual(unresolved([good]), [])
        for row in (
            ('adoption.settingschange', 'words') + good[2:],
            ('sfk.queue', 'no_such_function') + good[2:],
            good[:5] + ('a step that was renamed',),
        ):
            self.assertEqual(len(unresolved([row])), 1, row)


if __name__ == '__main__':
    unittest.main()
