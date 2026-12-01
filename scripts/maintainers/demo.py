"""`factory demo`: the walk of a new project, the walk of a half-built one and the walk of a mature project with a JVM
build, step by step in plain words, with no network and no model.

The walks are the ones `tests/test_end_to_end.py` runs (`tests/walk.py`): the demo only prints them. A step that belongs
to a task not built yet shows as waiting for that task. The demo exits non-zero until every step is done."""

import shutil
import sys
from pathlib import Path

from sfk.common import FactoryError


def walks():
    """[(title, walk class)]: the one list of walks the demo prints and its test counts (tests/ is on the path)."""
    from walk import HalfBuilt, Walk
    from walk_jvm import JvmWalk

    return [
        ('A new project, from the first answer to production', Walk),
        ('A half-built project', HalfBuilt),
        ('A mature project with a JVM build', JvmWalk),
    ]


def say_now(line):
    """A line out at once: with the output on a pipe or in a file `print` holds it back, and a demo that takes minutes
    looks as though it hung."""
    print(line, flush=True)


def run(out=say_now):
    tests = Path(__file__).resolve().parents[2] / 'tests'
    if not (tests / 'walk.py').is_file():
        raise FactoryError('the demo needs the tests folder of the kit (tests/walk.py), which is not here')
    if not shutil.which('openssl'):  # most steps sign the owner's approvals; one uses the owner's command: no terminal
        raise FactoryError(
            'the demo needs openssl, which is not installed here: it signs the approvals it walks through'
        )
    sys.path.insert(0, str(tests))  # the walks import the tests' stand-ins, so the folder stays on the path for the run
    try:
        shown = walks()
        total = sum(len(walk.STEPS) for _, walk in shown)
        count = []

        def say(name, result):
            count.append(1)
            out('step %d of %d: %s ... %s' % (len(count), total, name, result))

        out(
            'The demo walks %d steps of three projects with no network and no model. It takes a few minutes, and each '
            'step prints as it finishes.' % total
        )
        results = []
        for title, walk in shown:
            out(title)
            results += walk().run(say)
    finally:
        sys.path.remove(str(tests))
    waiting = sum(1 for _, r in results if r != 'done')
    out('every step is done' if not waiting else '%d step(s) not done' % waiting)
    return 1 if waiting else 0  # a step that waits for a task not built is not done
