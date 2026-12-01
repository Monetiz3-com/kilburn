"""A Python warning raised from the kit's own code or tests fails the run (the standard library's own do not), in
the fast set and the full set. Each case plants a warning in a fresh process and requires the failure."""

import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

from helpers import needs_sockets

TESTS = Path(__file__).resolve().parent


PRELUDE = """import sys; sys.path.insert(0, %r); import _paths
import io, unittest

def run(case):
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream).run(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    print(stream.getvalue())
    return result
"""


def child(code):
    """(exit code, output) of `code` run in a fresh process after _paths is imported, from the tests folder."""
    program = PRELUDE % str(TESTS) + textwrap.dedent(code)
    r = subprocess.run([sys.executable, '-c', program], cwd=str(TESTS), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


PLANT = """
    import warnings
    g = {'__name__': %r}
    exec("import warnings\\ndef f():\\n    warnings.warn('planted', DeprecationWarning)", g)
    g['f']()
    print('no error')
"""


class Planted(unittest.TestCase):
    def test_a_deprecation_raised_from_the_kits_code_or_a_test_is_an_error(self):
        for name in ('sfk.plant', 'adoption.plant', 'codemap.plant', 'test_plant', 'walk'):
            code, out = child(PLANT % name)
            self.assertNotEqual(code, 0, name)
            self.assertIn('DeprecationWarning: planted', out, name)

    def test_the_standard_librarys_own_is_not(self):
        code, out = child(PLANT % 'json.plant')
        self.assertEqual((code, 'no error' in out), (0, True), out)

    @unittest.skipIf(sys.version_info < (3, 11), 'Python before 3.11 does not warn of a test that returns a value')
    def test_a_test_that_returns_a_value_is_an_error(self):
        code, out = child("""
            class T(unittest.TestCase):
                def test_returns(self):
                    return [1]

            result = run(T)
            sys.exit(0 if result.wasSuccessful() else 3)
        """)
        self.assertEqual(code, 3, out)

    @needs_sockets
    def test_a_socket_left_open_fails_the_run_and_says_where(self):
        code, out = child("""
            import socket

            class T(unittest.TestCase):
                def test_leaks(self):
                    socket.socket()  # never closed

            result = run(T)
            sys.exit(0 if result.wasSuccessful() else 3)
        """)
        self.assertEqual(code, 3, out)
        self.assertIn('left a resource open', out)

    def test_a_clean_run_stays_clean(self):
        code, out = child("""
            class T(unittest.TestCase):
                def test_fine(self):
                    with open('/dev/null') as f:
                        f.read()

            result = run(T)
            sys.exit(0 if result.wasSuccessful() else 3)
        """)
        self.assertEqual(code, 0, out)


if __name__ == '__main__':
    unittest.main()
