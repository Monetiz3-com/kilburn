"""The command for the kit's own run of the tests in a fresh copy, per runner. It keeps the working folder on the path
(`-E -s`, never `-I`: a flat layout imports its code from the folder it runs in), leaves out the project's own settings
file and every plug-in the runner finds by itself, and asks for a report at a path the kit chose. A settings file is not
dropped whole: its safe key (`pythonpath`), read from main's copy and checked to name only paths inside the copy, is
carried on the command line as absolute paths under the copy (with `-c` naming no file, pytest reads a relative one from
the wrong folder), so a project that finds its code through it still runs. `testpaths` is not carried: the kit always
names the test files itself."""

import ast
import configparser
import os
import re
import shlex
import sys
from pathlib import Path

from . import unittest_report

RUNNER = unittest_report.__file__  # the kit's own unittest runner, run as a file
FILES = (  # in the order pytest reads them, with the section of each
    ('pytest.ini', 'pytest'),
    ('pyproject.toml', ''),
    ('tox.ini', 'pytest'),
    ('setup.cfg', 'tool:pytest'),
)
ENV = {'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1', 'PYTEST_ADDOPTS': '', 'PYTEST_PLUGINS': ''}  # nothing found by itself


def inside(path):
    """True for a relative path that stays inside the copy: no root, no `..`, no home, no variable."""
    p = Path(path)
    return bool(path) and not p.is_absolute() and '..' not in p.parts and not any(c in path for c in '~$%`')


def pyproject_pythonpath(text):
    """The `pythonpath` of `[tool.pytest.ini_options]` in a pyproject.toml, read by hand (the interpreter may be older
    than the one that has a TOML reader): a string or a list of strings, on one line or several. [] when there is none
    or it is not that."""
    m = re.search(r'^\[tool\.pytest\.ini_options\]\s*$(.*?)(?=^\[|\Z)', text, re.S | re.M)
    v = re.search(r'^pythonpath\s*=\s*(.*?)(?=^\w[\w.-]*\s*=|^\[|\Z)', m.group(1), re.S | re.M) if m else None
    try:
        got = ast.literal_eval(re.sub(r'#.*', '', v.group(1)).strip()) if v else []
    except (ValueError, SyntaxError):
        return []
    got = [got] if isinstance(got, str) else got
    return [x for x in got if isinstance(x, str)] if isinstance(got, (list, tuple)) else []


def carried(main_files, root):
    """The `-o pythonpath=...` words for the safe key of main's pytest settings: `main_files` is `{name: text}` of the
    files of main that could hold it. The first file with a pytest section wins, as pytest reads one; a value with a
    path outside the copy is dropped."""
    for name, section in FILES:
        text = main_files.get(name)
        if text is None:
            continue
        if name == 'pyproject.toml':  # pytest reads it only when its table is there
            values = pyproject_pythonpath(text)
            if not values and not re.search(r'^\[tool\.pytest\.ini_options\]', text, re.M):
                continue
            return (
                ['-o', 'pythonpath=' + ' '.join(str(Path(root, v)) for v in values)]
                if values and all(map(inside, values))
                else []
            )
        ini = configparser.ConfigParser(interpolation=None)
        try:
            ini.read_string(text)
        except configparser.Error:
            continue
        if not ini.has_section(section):
            continue
        values = ini.get(section, 'pythonpath', fallback='').split()
        if values and all(map(inside, values)):
            return ['-o', 'pythonpath=' + ' '.join(str(Path(root, v)) for v in values)]
        return []
    return []


def pytest(python, files, report, root, main_files=None, plugins=()):
    """`(argv, env)` of the isolated pytest run of `files` in `root`, its junit report written to `report`."""
    argv = [python, '-E', '-s', '-m', 'pytest', '-q', '-c', os.devnull, '-p', 'no:cacheprovider']
    argv += ['--rootdir', str(root), '--confcutdir', str(root), '--junitxml', str(report)]
    named = [x for p in plugins for x in ('-p', p)]  # the plug-ins the project names itself (its `rerun_plugins`)
    return argv + named + carried(main_files or {}, root) + list(files), dict(ENV)


def unittest(python, files, report, root):
    """`(argv, env)` of the kit's own unittest runner over `files` in `root`, its JSON report written to `report` at the
    end of the run."""
    return [python, '-E', '-s', RUNNER, str(report), str(root)] + list(files), {}


def line(argv, env):
    """The command as one shell line (`env NAME=value ... argv`), the form the grade's own runner takes."""
    return ' '.join(['env'] + [shlex.quote('%s=%s' % kv) for kv in env.items()] + [shlex.quote(a) for a in argv])


def python():
    """The interpreter the doctor probes with."""
    return sys.executable
