"""The doctor's probe of the rerun's own command: each runner's isolated command is tried on a stub project of each
layout (a flat one, whose test imports `src.feature`; a src layout whose `pytest.ini` holds `pythonpath = src`; the same
in a `pyproject.toml`), and the report must read as all passed. A flag set that fails an honest project is found here,
at set-up, and not on a card."""

import os
import subprocess
import tempfile
from functools import cache
from pathlib import Path

from hostos import textio

from . import commands, report

FLAT = {
    'src/__init__.py': '',
    'src/feature.py': 'def value():\n    return 2\n',
    'tests/test_f.py': (
        'import unittest\nimport src.feature as f\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n'
        '        self.assertEqual(f.value(), 2)\n'
    ),
}
SRC = {
    'pytest.ini': '[pytest]\npythonpath = src\ntestpaths = tests\n',
    'src/feature.py': 'def value():\n    return 2\n',
    'tests/test_f.py': (
        'import unittest\nimport feature as f\n\n\nclass A(unittest.TestCase):\n    def test_a(self):\n'
        '        self.assertEqual(f.value(), 2)\n'
    ),
}
PYPROJECT = {
    'pyproject.toml': '[tool.pytest.ini_options]\npythonpath = ["src"]\n',
    'src/feature.py': SRC['src/feature.py'],
    'tests/test_f.py': SRC['tests/test_f.py'],
}
FAILED = (
    "the kit's own rerun of the tests did not pass an honest %s project with %s (%s): it would refuse changes for no "
    'fault of theirs. Leave the rerun in report mode and ask an engineer'
)


def has_pytest(python):
    """Whether the interpreter has pytest, asked from an empty folder (one with a `pytest.py` is not the answer)."""
    with tempfile.TemporaryDirectory() as here:
        return subprocess.run([python, '-m', 'pytest', '--version'], capture_output=True, cwd=here).returncode == 0


def tried(python, layout, runner):
    """'' when the isolated command passes the stub, else what the report showed."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in layout.items():
            path = Path(tmp, 'work', name)
            path.parent.mkdir(parents=True, exist_ok=True)
            textio.write_text(path, text)
        rep = str(Path(tmp, 'report'))
        files = ['tests/test_f.py']
        if runner == 'pytest':
            argv, env = commands.pytest(python, files, rep, Path(tmp, 'work'), layout)
        else:
            argv, env = commands.unittest(python, files, rep, Path(tmp, 'work'))
        done = subprocess.run(argv, cwd=Path(tmp, 'work'), env=dict(os.environ, **env), capture_output=True)
        got = report.read(rep, 'junit' if runner == 'pytest' else 'json')
        if got and not report.failed(got):
            return ''
        return 'no report' if not got else 'a case failed' if done.returncode else 'a case did not pass'


@cache
def problems(python=None):
    """The sentences for each runner and layout whose stub did not pass; nothing when all pass (or the runner is not
    installed, which is another line's business). Tried once per process."""
    python = python or commands.python()
    out = []
    for runner, layouts in (
        ('pytest', (('flat-layout', FLAT), ('src-layout', SRC), ('pyproject-layout', PYPROJECT))),
        ('unittest', (('flat-layout', FLAT),)),
    ):
        if runner == 'pytest' and not has_pytest(python):
            continue
        for name, layout in layouts:
            if why := tried(python, layout, runner):
                out.append(FAILED % (name, runner, why))
    return tuple(out)
