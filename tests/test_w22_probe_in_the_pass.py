"""the mount probe is read by the real machine pass. A wrapper that is wider than the work grades nothing and
says why on the card; a narrow one grades; the adoption path (which reaches the wrapper through `wrapped`) is held too.
The wrapper is the stand-in of tests/probe_standin.py: its reports are constructed, not recorded from a tool."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import probe_standin as stand
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob
from sfk.common import FactoryError

WIDE = stand.with_lines(stand.NARROW, **{'mountinfo 5': 'mountinfo 5 1 8:1 /srv/olive /work rw - ext4 /dev/sda1 rw'})


class ProbeInThePass(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mergejob.WRAPPER_ASKED.clear()
        self.p = Project({'test_cmd': 'true'}, files=FEATURE)

    def use(self, report):
        wrapper, folder = stand.make(report)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': wrapper}).start()
        return wrapper

    def test_a_wide_wrapper_grades_nothing_and_the_card_says_why(self):
        wrapper = self.use(WIDE)
        self.p.pr('T1', {'src/feature.txt': 'x'})
        lines, out = self.p.run(wrapper=wrapper)
        line = lines[0]
        self.assertIn('not graded', line)
        self.assertIn('/srv/olive', line)
        self.assertNotIn('merged', line)

    def test_a_narrow_wrapper_grades(self):
        wrapper = self.use(stand.NARROW)
        self.p.pr('T1', {'src/feature.txt': 'x'})
        self.assertIn('merged', self.p.run(wrapper=wrapper)[0][0])

    def test_the_adoption_path_reaches_the_wrapper_only_through_the_probe(self):
        self.use(WIDE)
        cfg = dict(self.p.cfg(), _wrapper=mergejob.wrapper_from_env(os.environ))
        with self.assertRaises(FactoryError):
            mergejob.wrapped('true', '/w', cfg)

    def test_each_look_alike_container_is_refused_by_wrapper_missing_and_by_wrapped(self):
        """The four wide containers a reviewer built: each passed the first version of the probe."""
        shapes = (
            ('a folder at a path that starts like /dev', 'mountinfo 6 1 8:1 /srv/data /devstuff rw - ext4 /d rw'),
            ('a tmpfs at a path that starts like /proc', 'mountinfo 6 1 0:5 / /procx rw - tmpfs tmpfs rw'),
            ('a folder under /sys', 'mountinfo 6 1 8:1 /srv/data /sys/x rw - ext4 /d rw'),
            (
                'a project file as /etc/hosts',
                'mountinfo 6 1 8:1 /srv/p/.factory/config.json /etc/hosts rw - ext4 /d rw',
            ),
            ("the computer's /run", 'mountinfo 6 1 0:5 / /r rw - tmpfs tmpfs rw'),
            ("the computer's overlay root", 'mountinfo 6 1 0:6 / /host rw - overlay overlay rw'),
        )
        for name, line in shapes:
            mergejob.WRAPPER_ASKED.clear()
            wrapper = json.loads(self.use(stand.NARROW + line + '\n'))
            cfg = dict(self.p.cfg(), _wrapper=wrapper)
            self.assertIn('wider than it should be', mergejob.wrapper_missing(cfg), name)
            with self.assertRaises(FactoryError, msg=name):
                mergejob.wrapped('true', '/w', cfg)

    def test_no_third_caller_of_the_wrapper_prefix(self):
        """Every use of the wrapper goes through `wrapped` (probed): another file calling `wrapper_prefix`
        would reach the container without the probe."""
        import re
        from pathlib import Path

        found = set()
        for path in Path(_paths.SCRIPTS).rglob('*.py'):
            if re.search(r'\bwrapper_prefix\(', path.read_text()):
                found.add(path.relative_to(_paths.SCRIPTS).as_posix())
        self.assertEqual(found, {'sfk/mergejob.py'})


if __name__ == '__main__':
    unittest.main()
