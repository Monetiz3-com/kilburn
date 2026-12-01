"""W14 AD6, audit note: the project's id pattern applies to the ids in the plan only. The command line must not put
it on the kit's own task ids, which stay card numbers."""

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import plan, tasks


class TheCommandLineKeepsTheKitsIdsCardNumbers(unittest.TestCase):
    def test_a_project_id_pattern_reaches_the_plan_and_not_the_task_ids(self):
        import factory

        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{"repo": "acme/widgets", "id_pattern": "PRJ-\\\\d+"}')
        old, seen, before = os.getcwd(), {}, plan.REQ_LINE
        os.chdir(tempfile.mkdtemp())
        self.addCleanup(plan.use_id_pattern, '')

        def doctor(cfg, root=None):  # what the command is doing when it reads the plan
            seen['plan'] = bool(plan.REQ_LINE.match('- PRJ-12: the export'))
            seen['task'] = tasks.ID_RE.match('PRJ 12 x')
            return 0

        try:
            with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(io.StringIO()):
                with mock.patch('onboarding.setup.doctor', doctor), mock.patch('onboarding.setup.require_main_branch'):
                    factory.main(['doctor'])
        finally:
            os.chdir(old)
        self.assertTrue(seen['plan'])  # the plan reads the project's own ids while the command runs
        self.assertIsNone(seen['task'])  # not the project's pattern: the default still stands
        # and the command leaves it as it found it. Run after a command that set a project's pattern, a test of the
        # next command read that pattern: tests/test_end_to_end.py::TheHalfBuiltWalkInTheFastSet, then
        # tests/test_adopt.py::Facts::test_two_documents_naming_one_id_are_two_records_and_each_keeps_its_own_state
        self.assertIs(plan.REQ_LINE, before)

    def test_reading_the_lander_from_main_leaves_the_id_pattern_as_it_was(self):
        from repo_helpers import Project
        from sfk import mergejob

        p = Project({'id_pattern': r'PRJ-\d+'})
        self.addCleanup(plan.use_id_pattern, '')
        cfg = p.cfg()  # reading the rules sets the pattern too: put it back, so the read under test has to set it
        plan.use_id_pattern('')
        before = plan.REQ_LINE
        mergejob.lander_on_main(cfg, p.root)
        self.assertIs(plan.REQ_LINE, before)


if __name__ == '__main__':
    unittest.main()
