"""Every Python the kit starts on its own, to guard, judge or decide where an agent or a change controls the home, the
working folder or the environment, starts isolated (`-I`: no user site, no PYTHON* variable, no startup file, no working
folder on the path). A new place that starts one without `-I` fails here until it is isolated or named below with the
reason it need not be."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

SCRIPTS = Path(_paths.SCRIPTS)
# an interpreter at the head of an argument list: `[sys.executable, ...]`, `['python3', ...]`, `[py, ...]`
HEAD = re.compile(r"\[\s*(sys\.executable|'python3'|py)\s*,(?!\s*'-I')")
STARTS = re.compile(
    r'run\(|Popen|argv|call\(|check_output|cmd = '
)  # on a line that starts a process, not one that compares
NOT_ISOLATED = {
    # the maintainers' own tool, run by hand on their computer, never where an agent or a change controls anything
    'kitkeeping/flowtable.py',
}


class EveryKitPythonIsIsolated(unittest.TestCase):
    def test_no_interpreter_is_started_without_isolation(self):
        found = []
        for path in sorted(SCRIPTS.rglob('*.py')):
            rel = path.relative_to(SCRIPTS).as_posix()
            if rel in NOT_ISOLATED:
                continue
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if HEAD.search(line) and STARTS.search(line):
                    found.append('%s:%d %s' % (rel, n, line.strip()[:90]))
        self.assertEqual(found, [])

    def test_the_hook_and_the_relay_client_are_among_what_this_looks_at(self):
        text = (SCRIPTS / 'sfk' / 'agents.py').read_text() + (SCRIPTS / 'sfk' / 'relay.py').read_text()
        self.assertIn("shell.guarded([sys.executable or 'python3', '-I', GUARDED, PRETOOL])", text)
        self.assertIn("[sys.executable, '-I', guard]", (SCRIPTS / 'hooks' / 'guarded.py').read_text())
        self.assertIn("[sys.executable, '-I', str(CLIENT)", text)
        self.assertIn("['python3', '-I', CLIENT_IN", (SCRIPTS / 'sfk' / 'sandbox.py').read_text())


if __name__ == '__main__':
    unittest.main()
