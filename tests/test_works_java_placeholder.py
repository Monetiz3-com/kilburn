"""A Mac has `/usr/bin/java` with no runtime behind it: it prints a message to install one and exits 1. A test (or the
kit) that decides "Java is installed" from the program's presence alone then runs a JVM case that cannot pass. `works`
(tests/helpers.py) decides from a run of `java -version`."""

import os
import stat
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from helpers import works

PLACEHOLDER = '#!/bin/sh\necho "The operation couldn\'t be completed. Unable to locate a Java Runtime." >&2\nexit 1\n'
REAL = '#!/bin/sh\necho \'openjdk version "17.0.1"\' >&2\nexit 0\n'


class JavaPlaceholder(unittest.TestCase):
    def folder(self, java):
        d = tempfile.mkdtemp()
        for name, body in (('java', java), ('javac', java), ('mvn', REAL), ('gradle', REAL)):
            f = Path(d) / name
            f.write_text(body)
            f.chmod(f.stat().st_mode | stat.S_IXUSR)
        return d

    def test_a_java_that_exits_one_with_a_message_is_not_installed_nor_what_needs_it(self):
        path = self.folder(PLACEHOLDER) + os.pathsep + '/usr/bin' + os.pathsep + '/bin'
        for name in ('java', 'javac', 'mvn', 'gradle'):
            self.assertFalse(works(name, path=path), name)

    def test_a_java_that_runs_is_installed_and_so_is_what_needs_it(self):
        path = self.folder(REAL) + os.pathsep + '/usr/bin' + os.pathsep + '/bin'
        for name in ('java', 'javac', 'mvn', 'gradle'):
            self.assertTrue(works(name, path=path), name)

    def test_a_program_that_is_not_there_is_not_installed(self):
        self.assertFalse(works('no-such-program-here', path=self.folder(REAL)))


if __name__ == '__main__':
    unittest.main()
