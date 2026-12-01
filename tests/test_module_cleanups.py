"""A module's cleanups are put back when the file's tests are done: pytest never runs unittest's `addModuleCleanup`
callbacks by itself, so a test file that registers one needs a `tearDownModule` that calls `doModuleCleanups`, or what
it patched stays patched for every file that runs after it in the same process (the leak the full set's second part
looks for, here found without running anything). A file that takes another file's `setUpModule` (it registers them
there) takes that file's `tearDownModule` with it: Python 3.9.6, the one a Mac ships, runs a module's cleanups only when
that module has a `tearDownModule` of its own, so without it the patches stay on for the files after."""

import ast
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def cleanups_without_teardown(source):
    """True when `source` calls `addModuleCleanup` (or imports a `setUpModule`, which does) and no `tearDownModule` of
    the file calls `doModuleCleanups` (or is imported from the file that has one)."""
    tree = ast.parse(source)
    imported = {a.asname or a.name for n in tree.body if isinstance(n, ast.ImportFrom) for a in n.names}  # as bound
    uses = 'setUpModule' in imported or any(
        isinstance(n, ast.Attribute) and n.attr == 'addModuleCleanup' for n in ast.walk(tree)
    )
    puts_back = 'tearDownModule' in imported or any(
        isinstance(f, ast.FunctionDef)
        and f.name == 'tearDownModule'
        and any(isinstance(n, ast.Attribute) and n.attr == 'doModuleCleanups' for n in ast.walk(f))
        for f in tree.body
    )
    return uses and not puts_back


class EveryModuleCleanupIsRun(unittest.TestCase):
    def test_a_file_that_adds_a_module_cleanup_runs_them_in_a_teardown_of_the_module(self):
        bad = [p.name for p in sorted(TESTS.glob('*.py')) if cleanups_without_teardown(p.read_text())]
        self.assertEqual(bad, [], 'these files add a module cleanup and never run it (tearDownModule)')

    def test_the_check_sees_the_shapes_it_is_about(self):
        add = 'import unittest\nunittest.addModuleCleanup(print)\n'
        self.assertTrue(cleanups_without_teardown(add))
        self.assertFalse(cleanups_without_teardown(add + 'def tearDownModule():\n    unittest.doModuleCleanups()\n'))
        self.assertTrue(
            cleanups_without_teardown(add + 'def tearDownModule():\n    pass\n')
        )  # a teardown that does not
        self.assertFalse(cleanups_without_teardown('x = 1\n'))
        self.assertTrue(cleanups_without_teardown('import unittest as u\nu.addModuleCleanup(print)\n'))
        took = 'from test_wizard import ANSWERS, setUpModule\n'  # the stand-ins of another file, never put back
        self.assertTrue(cleanups_without_teardown(took))
        self.assertFalse(cleanups_without_teardown('from test_wizard import ANSWERS, setUpModule, tearDownModule\n'))
        alias = 'from test_wizard import ANSWERS, setUpModule, tearDownModule as _td\n'  # unittest runs the bound name
        self.assertTrue(cleanups_without_teardown(alias))


if __name__ == '__main__':
    unittest.main()
