"""`doctor` warns when the account the checks run as can write the judge's interpreter or its site-packages: a change
run in the gate could alter the judge itself, and only a container per check, or an account that cannot write it,
closes that. Silent when nothing is writable, and when the project has no isolated judge. Through
`setup.check_setup`, which doctor prints."""

import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG


class JudgeWritable(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.cfg = copy.deepcopy(CFG)
        self.cfg['judge_cmd'] = '{python} -I -m pytest {test}'

    def test_a_writable_interpreter_folder_is_warned_about_with_both_remedies(self):
        with mock.patch.object(os, 'access', return_value=True):
            text = setup_sentence(self.cfg)
        self.assertIn("is writable by the checks' account", text)
        self.assertIn('container', text)

    def test_doctor_prints_the_sentence_as_a_warning(self):
        with mock.patch('sfk.gateprofile.judge_writable', return_value='the judge can be altered'):
            said = []
            setup.check_setup(self.cfg, said.append, Path(tempfile.mkdtemp()))
        self.assertIn('warn    the judge can be altered', said)

    def test_nothing_writable_and_no_judge_say_nothing(self):
        with mock.patch.object(os, 'access', return_value=False):
            self.assertEqual(setup_sentence(self.cfg), '')
        self.cfg['judge_cmd'] = ''
        with mock.patch.object(os, 'access', return_value=True):
            self.assertEqual(setup_sentence(self.cfg), '')

    def test_a_container_wrapper_says_nothing_because_the_interpreter_is_the_images(self):
        self.cfg['judge_cmd'] = '{python} -I -m pytest {test}'
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["docker", "run", "--rm"]'}):
            with mock.patch.object(os, 'access', return_value=True):
                self.assertEqual(setup_sentence(self.cfg), '')


class JudgeCannotImport(unittest.TestCase):
    """The judge runs the first `python3` on the checks' path with -I (a user's own site is not read, on purpose). One
    that cannot import the runner its command names makes every grade of a new acceptance test stop with "No module
    named ...": safe, and useless to a person who does not know why. Doctor says which interpreter and what to do."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.cfg = copy.deepcopy(CFG)
        self.cfg['judge_cmd'] = '{python} -I -m pytest -q {test}'

    def python3(self, body):
        folder = Path(tempfile.mkdtemp())
        (folder / 'python3').write_text('#!/bin/sh\n' + body)
        (folder / 'python3').chmod(0o755)
        mock.patch.dict(os.environ, {'PATH': '%s:%s' % (folder, os.environ['PATH'])}).start()
        return folder / 'python3'

    def sentence(self):
        from sfk import gateprofile

        return gateprofile.judge_cannot_import(self.cfg)

    def test_an_interpreter_that_cannot_import_the_runner_is_named_with_what_to_do(self):
        py = self.python3('exit 1\n')  # what `python3 -I` finds when pytest is in a user's own site only
        said = self.sentence()
        self.assertIn(str(py), said)
        self.assertIn('cannot import pytest', said)
        self.assertIn('No module named pytest', said)
        self.assertIn('/opt/factory-judge', said)  # a place only an administrator can write: not Apple's own python
        self.assertNotIn('pip install pytest`', said.replace('/opt/factory-judge/bin/pip install pytest`', ''))

    def test_an_interpreter_that_can_says_nothing(self):
        self.python3('exit 0\n')
        self.assertEqual(self.sentence(), '')

    def test_the_real_interpreter_is_asked_with_the_isolation_flag(self):
        import sys

        folder = Path(tempfile.mkdtemp())
        (folder / 'python3').symlink_to(sys.executable)
        mock.patch.dict(os.environ, {'PATH': '%s:%s' % (folder, os.environ['PATH'])}).start()
        self.cfg['judge_cmd'] = '{python} -I -m json {test}'
        self.assertEqual(self.sentence(), '')  # a module it has
        self.cfg['judge_cmd'] = '{python} -I -m no_such_runner_here {test}'
        self.assertIn('cannot import no_such_runner_here', self.sentence())

    def test_no_judge_a_command_with_no_module_and_a_wrapper_say_nothing(self):
        self.python3('exit 1\n')
        self.cfg['judge_cmd'] = ''
        self.assertEqual(self.sentence(), '')
        self.cfg['judge_cmd'] = '{python} {test}'
        self.assertEqual(self.sentence(), '')
        self.cfg['judge_cmd'] = '{python} -I -m pytest {test}'
        with mock.patch.dict(os.environ, {'FACTORY_GRADE_WRAPPER': '["docker", "run", "--rm"]'}):
            self.assertEqual(self.sentence(), '')  # the interpreter is the image's

    def test_doctor_prints_it_as_a_warning(self):
        self.python3('exit 1\n')
        said = []
        with mock.patch('sfk.gateprofile.judge_writable', return_value=''):
            setup.check_setup(self.cfg, said.append, Path(tempfile.mkdtemp()))
        self.assertTrue(any(x.startswith('warn    The judge runs') and 'cannot import pytest' in x for x in said), said)


def setup_sentence(cfg):
    from sfk import gateprofile

    return gateprofile.judge_writable(cfg)


if __name__ == '__main__':
    unittest.main()
