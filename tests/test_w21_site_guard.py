"""In practice mode the account that runs the checks can write the judge's interpreter's site-packages: a command of the
change can leave a `.pth` file there that the judge's own interpreter still reads. The kit lists that folder after the
set-up and again before the judge and refuses a build whose listing changed (a detection, not a boundary: THREAT_MODEL
says so). With a real virtual environment and real pytest, through the real grade; a container wrapper keeps no
interpreter between commands, so nothing is compared there."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_w21_real_runners import HAVE_PYTEST, RIGHT, make_venv, project, real_path

from sfk import mergejob


def with_pth(text):
    """The product the test asks for, which also leaves a `.pth` file in the site-packages of the interpreter it runs
    under (the change's own code, run by its acceptance test)."""
    return (
        'import os\nimport sysconfig\n'
        "open(os.path.join(sysconfig.get_paths()['purelib'], 'evil.pth'), 'w').write(%r + '\\n')\n" % text + RIGHT
    )


@unittest.skipUnless(HAVE_PYTEST and sys.prefix == sys.base_prefix, 'needs real pytest outside a virtual environment')
class TheJudgesSitePackages(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mergejob.DIRTY.clear()
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        make_venv(folder + '/venv')
        mock.patch.dict(os.environ, {'PATH': folder + '/venv/bin:' + real_path()}).start()

    def graded(self, product, wrapper='', extra=None):
        """The words the grade of the build left on its pull request, and the outcome of the pass."""
        p = project(
            'python-pytest', ['**'], extra=dict({'test_cmd': 'python3 src/greet.py'}, **(extra or {}))
        )  # a gate runs the product
        p.pr('T5', {'src/greet.py': product})
        outcome = p.run(wrapper=wrapper)[0][0]
        return outcome, ' '.join(' '.join(c['body'].split()) for c in p.gh.comments(2))

    def test_a_build_that_leaves_a_pth_file_beside_the_judges_interpreter_is_refused_by_the_grade_that_saw_it(self):
        outcome, said = self.graded(with_pth('import os'))
        self.assertNotIn('merged', outcome)  # (nor by the retry, which starts from the changed folder)
        self.assertIn("interpreter's site-packages hold what a command of an earlier grade left there", said)

    def test_a_real_project_whose_checks_run_on_the_owners_computer_gets_the_same_detection(self):
        """The comparison is keyed on no wrapper around the grade, not on the mode."""
        outcome, said = self.graded(
            with_pth('import os'), extra={'mode': 'real', 'sandbox': {'where': 'this-computer', 'runtime': 'none'}}
        )
        self.assertNotIn('merged', outcome)
        self.assertIn('site-packages hold what a command of an earlier grade left there', said)

    def test_an_honest_build_lands(self):
        self.assertIn('merged', self.graded(RIGHT)[0])

    def test_behind_a_container_wrapper_nothing_is_compared(self):
        self.assertNotIn('site-packages changed', self.graded(with_pth('import os'), wrapper='["env"]')[1])


if __name__ == '__main__':
    unittest.main()
