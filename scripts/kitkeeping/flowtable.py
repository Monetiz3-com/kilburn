"""`factory flow-table`: the flow's steps, each with the tests that prove it, and one "Built today" status per step
computed from those tests, never typed. `docs/flow-proof.json` names the tests; this fills the last column of the
step table in the Master PRD and the table in `docs/FLOW.md`, and `--check` fails when either file disagrees with what
the tests say. A step with no test is "Not built"; one with tests and a stated gap is "Partly"."""

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from hostos import textio

from sfk.common import FactoryError

PROOF = 'docs/flow-proof.json'
PRD = 'docs/program/PRD.md'
FLOW = 'docs/FLOW.md'
BEGIN, END = '<!-- flow-table -->', '<!-- /flow-table -->'


def load(root):
    try:
        return json.loads((Path(root) / PROOF).read_text(encoding='utf-8'))['steps']
    except (OSError, ValueError, KeyError) as e:
        raise FactoryError('%s cannot be read: %s' % (PROOF, e)) from None


def exists(root, test_id):
    """True when `tests/<file>::<Class>::<test>` names a test method that is in that file."""
    try:
        file, cls, name = test_id.split('::')
        tree = ast.parse((Path(root) / 'tests' / file).read_text(encoding='utf-8'))
    except (ValueError, OSError, SyntaxError):
        return False
    return any(
        isinstance(c, ast.ClassDef)
        and c.name == cls
        and any(isinstance(m, ast.FunctionDef) and m.name == name for m in c.body)
        for c in tree.body
    )


def problems(root, steps=None):
    """Each test a step names that is not in the tests, and each step whose id is used twice."""
    steps = load(root) if steps is None else steps
    out, seen = [], set()
    for s in steps:
        if s['id'] in seen:
            out.append('step %s is listed twice' % s['id'])
        seen.add(s['id'])
        out += [
            'step %s names %s, which is not a test in tests/' % (s['id'], t) for t in s['tests'] if not exists(root, t)
        ]
    return out


def dotted(test_id):
    file, cls, name = test_id.split('::')
    return '%s.%s.%s' % (file[: -len('.py')] if file.endswith('.py') else file, cls, name)


def run_tests(root, steps=None):
    """The ids of the named tests that did not pass, from running them all once (unittest, from the tests folder).
    A module that cannot be imported fails every test it holds."""
    steps = load(root) if steps is None else steps
    ids = sorted({t for s in steps for t in s['tests'] if exists(root, t)})
    if not ids:
        return set()
    env = dict(os.environ, FACTORY_SCAN_NO_LOCAL='1')
    r = subprocess.run(
        [sys.executable, '-m', 'unittest', '-v'] + [dotted(t) for t in ids],
        cwd=str(Path(root) / 'tests'),
        env=env,
        capture_output=True,
        text=True,
    )
    seen = re.findall(r'^(?:FAIL|ERROR): (\w+) \(([\w.]+)\)', r.stderr + r.stdout, re.M)  # 3.9 names the class only
    bad = {c if c.endswith('.' + n) else '%s.%s' % (c, n) for n, c in seen}
    broken = {m for m in bad if m.startswith('unittest.loader')}
    modules = {x.split('.')[-1] for x in re.findall(r'No module named \'(\w+)\'', r.stderr)} | {
        x for x in re.findall(r'Failed to import test module: (\w+)', r.stderr)
    }
    return {t for t in ids if dotted(t) in bad or any(dotted(t).startswith(m + '.') for m in modules)} | (
        set(ids) if broken and not modules and r.returncode else set()
    )


def status(root, step, failed=()):
    """'Built: N tests', 'Partly: N tests; not built: <gaps>' or 'Not built', from the step's tests that exist and did
    not fail: a test that is red counts for nothing."""
    n = sum(1 for t in step['tests'] if exists(root, t) and t not in failed)
    if not n:
        return 'Not built'
    tests = '%d test%s' % (n, '' if n == 1 else 's')
    if step.get('gaps'):
        return 'Partly: %s; not built: %s' % (tests, '; '.join(step['gaps']))
    return 'Built: %s' % tests


def prd_text(root, text, failed=()):
    """The PRD with the last cell of each step row set to the computed status."""
    steps = {s['id']: s for s in load(root)}
    out = []
    for line in text.split('\n'):
        cells = line.split(' | ')
        key = cells[0].lstrip('| ').strip() if line.startswith('| ') else None
        if key in steps and len(cells) >= 6:
            head = line.rpartition(' | ')[0]
            line = '%s | %s |' % (head, status(root, steps[key], failed))
        out.append(line)
    return '\n'.join(out)


def flow_table(root, failed=()):
    rows = ['| # | Step | Who | Does | Built today | Proven by |', '|---|---|---|---|---|---|']
    for s in load(root):
        proof = ', '.join('`tests/%s` %s' % (t.split('::')[0], t.split('::')[2]) for t in s['tests']) or 'no test yet'
        rows.append(
            '| %s | %s | %s | %s | %s | %s |'
            % (s['id'], s['name'], s['who'], s['does'], status(root, s, failed), proof)
        )
    return '\n'.join(rows)


def flow_text(root, text, failed=()):
    if BEGIN not in text or END not in text:
        raise FactoryError('%s has no %s ... %s block' % (FLOW, BEGIN, END))
    head, rest = text.split(BEGIN, 1)
    return head + BEGIN + '\n' + flow_table(root, failed) + '\n' + END + rest.split(END, 1)[1]


def column_problems(root, prd, failed=()):
    """One problem per step whose PRD cell is not what the tests say."""
    want = prd_text(root, prd, failed).split('\n')
    return [
        'step %s: the PRD says "%s" and the tests say "%s"'
        % (a.lstrip('| ').split(' |')[0], a.rpartition(' | ')[2].rstrip(' |'), b.rpartition(' | ')[2].rstrip(' |'))
        for a, b in zip(prd.split('\n'), want)
        if a != b
    ]


def check(root, out=print, run=False):
    """Prints each way the PRD column, FLOW.md or the proof file disagrees with the tests; returns how many. With `run`
    the named tests are run, and a step is built only by the ones that passed: a named test that is red is a problem."""
    root = Path(root)
    found = problems(root)
    failed = run_tests(root) if run else set()
    found += ['a test the flow table names is red: %s' % t for t in sorted(failed)]
    prd = (root / PRD).read_text(encoding='utf-8')
    found += column_problems(root, prd, failed)
    flow = (root / FLOW).read_text(encoding='utf-8')
    if flow_text(root, flow, failed) != flow:
        found.append('%s is not what the tests say (run `factory flow-table --write`)' % FLOW)
    for f in found:
        out('PROBLEM ' + f)
    out('flow-table: %s' % ('%d problem(s)' % len(found) if found else 'the PRD column and %s match the tests' % FLOW))
    return len(found)


def write(root, run=False):
    """Bring the PRD column and FLOW.md up to date. Refuses while a named test does not exist; with `run` the named
    tests are run first and a red one does not count for its step."""
    root = Path(root)
    bad = problems(root)
    if bad:
        raise FactoryError('; '.join(bad))
    failed = run_tests(root) if run else set()
    for rel, fn in ((PRD, prd_text), (FLOW, flow_text)):
        p = root / rel
        new = fn(root, p.read_text(encoding='utf-8'), failed)
        if new != p.read_text(encoding='utf-8'):
            textio.write_text(p, new)
