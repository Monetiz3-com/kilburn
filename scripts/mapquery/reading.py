"""How the map is read for a task: the paths a task covers, and the order in which the files of an area are read. The
slice an agent is told (`prompting.mapslice`) and the analysis both take their order and their paths from here, so
there is one ranking and one reading of a task's paths."""

import json
import re

from sfk import tasks
from sfk.codemap import PATHS_LINE


def task_paths(root, cfg, tid, body):
    """The paths a task covers: its manifest on main, else (before one exists) the card's `Paths it may change` line."""
    ref = 'refs/remotes/origin/' + cfg['main']
    try:
        paths = json.loads(tasks.show(root, ref, 'docs/tasks/%s/task.json' % tid) or '{}').get('paths')
    except ValueError:
        paths = None
    line = PATHS_LINE.search(body or '')
    return [p for p in paths or re.findall(r'`([^`]+)`', line.group(1) if line else '') if isinstance(p, str)]


def read_first_key(f):
    """Where a file stands in reading order: the most names first (the files the task most likely changes or calls
    into), the larger first among equals, then by path so the same map gives the same slice."""
    return (-len(f.get('symbols') or []), -(f.get('lines') or 0), f.get('path') or '')
