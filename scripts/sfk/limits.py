"""A wave's own limits: the principles it must respect, as numbers the gate can check (H12).

A wave file may carry `"limits": {"new_files": N, "new_packages": M}` and `"measure": {"name", "command", "target"}`.
The limits are the most new files and new outside packages one change of that wave may add; the gate refuses a change
that passes either. The measure is the number the wave is meant to move: a command that prints it, run before the wave's
first landing and now, and shown by the wave report. The wave of a change is read from the card's `Wave task:` line, and
only a card the queue itself opened is believed; the limits come from the wave file on main, never from the change.

New outside packages are the names a change adds to `requirements*.txt`, to the dependencies of `package.json`
and to the dependencies of `pyproject.toml` (`[project]`, dependency groups, build requirements, uv, PDM and Poetry);
and, for a JVM build, the `group:artifact` names a change adds to `build.sbt` (and the sbt files under `project/`),
`pom.xml` (dependencies, plugins, the parent), `build.gradle`, `build.gradle.kts` and `settings.gradle(.kts)`, and the
libraries and plugins of a Gradle version catalog (`libs.versions.toml`); a build plugin is named `plugin:<id>`.
"""

import json
import re

from depspecs.pyproject import CannotRead, pyproject_specs
from readers import buildfiles

from . import tasks
from .common import git

KEYS = ('new_files', 'new_packages')
PACKAGE_FILES = re.compile(
    r'(^|/)(requirements[^/]*\.txt|package\.json|pyproject\.toml|build\.sbt|pom\.xml|(build|settings)\.gradle(\.kts)?'
    r'|libs\.versions\.toml|project/[^/]+\.(sbt|scala))$'
)


def wave_of(gh, cfg, tid):
    """The wave a task's card belongs to ('' when the card is not one the queue opened)."""
    from . import queue

    head = str(tid).split('.')[0]
    if not head.isdigit():
        return ''
    try:
        issue = gh.issue(int(head))
    except Exception:  # noqa: BLE001  no such card: no wave
        return ''
    ours = {gh.login().lower(), (cfg['accounts'].get('merger') or '').lower()} - {''}
    m = queue.MARK.search(issue.get('body') or '')
    if not m or ((issue.get('user') or {}).get('login') or '').lower() not in ours:
        return ''
    return m.group(1).partition('/')[0]


def wave_file(root, cfg, ref, wave):
    raw = tasks.show(root, ref, '%s/%s.json' % (cfg['wave_dir'].rstrip('/'), wave)) if wave else None
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def limits_of(gh, cfg, root, ref, tid):
    """The limits of the wave this task belongs to, from the wave file on `ref` (main)."""
    limits = wave_file(root, cfg, ref, wave_of(gh, cfg, tid)).get('limits')
    return (
        {k: v for k, v in limits.items() if k in KEYS and isinstance(v, int) and v >= 0}
        if isinstance(limits, dict)
        else {}
    )


def names_in(path, text):
    """The outside packages a dependency file names."""
    if PACKAGE_FILES.search(path) and not path.endswith(('.txt', 'package.json', 'pyproject.toml')):
        try:
            return set(buildfiles.jvm_names(path, text))
        except ValueError as e:  # a pom that is not XML
            raise CannotRead('%s, so the package limit cannot be checked' % e) from None
    if path.endswith('package.json'):
        try:
            data = json.loads(text or '{}')
        except ValueError:
            raise CannotRead('%s is not valid JSON, so the package limit cannot be checked' % path) from None
        return {k for part in ('dependencies', 'devDependencies') for k in (data.get(part) or {})}
    if path.endswith('pyproject.toml'):
        lines = pyproject_specs(path, text)
    else:
        lines = [x for x in (text or '').splitlines() if not x.lstrip().startswith(('#', '-'))]
    return {m.group(1).lower() for x in lines for m in [re.match(r'\s*([A-Za-z0-9][A-Za-z0-9_.\-]*)', x)] if m}


def new_packages(root, base, head, files):
    out = set()
    for path in files:
        if PACKAGE_FILES.search(path):
            before = git(root, 'show', '%s:%s' % (base, path), check=False)
            after = git(root, 'show', '%s:%s' % (head, path), check=False)
            try:
                was = names_in(path, before.stdout if before.returncode == 0 else '')
            except CannotRead:
                was = set()  # an unreadable old file makes every name new, which is the stricter reading
            out |= names_in(path, after.stdout if after.returncode == 0 else '') - was
    return sorted(out)


def problems(limits, added, root, base, head, changed, cfg):
    """What a change adds beyond its wave's limits: [] when it is within them. `added` are the new files that count (not
    the task's own manifest and tests), `changed` every file it touches."""
    out = []
    if 'new_files' in limits and len(added) > limits['new_files']:
        out.append('adds %d new files, and its wave allows %d' % (len(added), limits['new_files']))
    if 'new_packages' in limits:
        try:
            pk = new_packages(root, base, head, changed)
        except CannotRead as e:  # fail closed: a limit that cannot be checked is not passed
            out.append(str(e))
            return out
        if len(pk) > limits['new_packages']:
            out.append(
                'adds %d new outside packages (%s), and its wave allows %d'
                % (len(pk), ', '.join(pk[:5]), limits['new_packages'])
            )
    return out
