"""The mount probe against the shapes in tests/fixtures/probe: the one recording of a wide container (this
sandbox's own kernel, scrubbed) and the constructed ones (the narrow shape, the Mac shape and each wide shape, each
marked on its first line as constructed from the runtime's documentation, not recorded). The stand-in is
tests/probe_wrapper_standin.py. Each is read through `wrapper_missing` and refused (or not) by `wrapped` alike."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import probe_wrapper_standin as stand
from test_mergejob import FEATURE

from repo_helpers import Project
from sfk import mergejob
from sfk.common import FactoryError

PASSES = ('narrow-constructed', 'mac-constructed', 'no-attr-file-constructed')
REFUSED = {
    'wide-recorded': ('runs as root', 'capabilities'),
    'host-mount-constructed': ('mounts',),
    'privileged-constructed': ('capabilities',),
    'uid-0-constructed': ('runs as root',),
    'extra-capability-constructed': ('capabilities',),
    'confinement-off-constructed': ('confinement',),
    'read-mount-two-levels-into-a-system-folder-constructed': ('mounts',),
}


class TheShapes(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mergejob.WRAPPER_ASKED.clear()
        self.p = Project({'test_cmd': 'true'}, files=FEATURE)

    def cfg(self, shape, with_home=False):
        folder = tempfile.mkdtemp(prefix='shape-')
        wrapper = stand.write(folder, shape, with_home)
        mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': wrapper}).start()
        mergejob.WRAPPER_ASKED.clear()
        return dict(self.p.cfg(), _wrapper=mergejob.wrapper_from_env(os.environ), _home='/h'), folder

    def test_the_narrow_the_mac_and_the_no_attr_shapes_are_graded_with_and_without_a_home_folder(self):
        for shape in PASSES:
            for with_home in (False, True):
                cfg, _ = self.cfg(shape, with_home)
                self.assertEqual(mergejob.wrapper_missing(cfg), '', shape)
                self.assertEqual(mergejob.wrapped('true', '/w', cfg)[-3:], ['sh', '-c', 'true'], shape)

    def test_the_recording_and_each_wide_shape_are_refused_with_their_own_words_by_both_entries(self):
        for shape, words in REFUSED.items():
            cfg, _ = self.cfg(shape)
            said = mergejob.wrapper_missing(cfg)
            self.assertIn('nothing is graded', said, shape)
            self.assertTrue(any(w in said for w in words), (shape, said))
            with self.assertRaises(FactoryError, msg=shape):
                mergejob.wrapped('true', '/w', cfg)

    def test_a_wrapper_that_does_not_start_or_answers_with_the_wrong_token_or_none_is_refused(self):
        for name, content, words in (
            ('exit', '127', 'does not start'),
            ('nonce', 'wrong', 'could not be checked'),
            ('nonce', 'none', 'could not be checked'),
        ):
            cfg, folder = self.cfg('narrow-constructed')
            (Path(folder) / name).write_text(content)
            self.assertIn(words, mergejob.wrapper_missing(cfg), (name, content))

    def test_the_fixtures_say_which_is_recorded_and_which_is_constructed(self):
        for path in sorted(stand.REPORTS.glob('*.txt')):
            first = path.read_text().splitlines()[0]
            if path.stem == 'wide-recorded':
                self.assertTrue(first.startswith('# recorded from'), path.name)
            else:
                self.assertTrue(first.startswith('# not recorded here: constructed'), path.name)


if __name__ == '__main__':
    unittest.main()
