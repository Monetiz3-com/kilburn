"""H5: one lander, one lock, no timer.

Each test is an attack that got through (BUILD-W11), driven through the real entry; it fails without the code
that closes it."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from repo_helpers import Project
from sfk import mergejob, runner
from sfk.common import FactoryError

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'


def no_gate(gh, cfg, root, f):
    return False


class OneLander(unittest.TestCase):
    """H5: one lander, one lock, no timer."""

    def test_the_machine_pass_takes_the_same_lock(self):
        p = Project()
        with runner.Lock(p.root, mergejob.LANDER_LOCK):
            with self.assertRaises(FactoryError) as e:
                mergejob.machine_once(p.gh, p.cfg(), p.root)
        self.assertIn('another run', str(e.exception))

    def test_doctor_lists_a_scheduled_workflow_as_a_problem_with_its_monthly_minutes(self):
        import io
        from contextlib import redirect_stdout

        import factory

        root = Path(tempfile.mkdtemp())
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'tick.yml').write_text(
            "name: tick\non:\n  schedule:\n    - cron: '*/10 * * * *'\n  workflow_dispatch:\n"
        )
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{"repo": "acme/widgets"}')
        out, old = io.StringIO(), os.getcwd()
        os.chdir(tempfile.mkdtemp())  # not the project: the root is FACTORY_ROOT, as the command finds it
        try:
            with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stdout(out):
                factory.main(['doctor'])
        finally:
            os.chdir(old)
        hit = [x for x in out.getvalue().splitlines() if 'tick.yml' in x]
        self.assertEqual(len(hit), 1, out.getvalue())
        self.assertTrue(hit[0].startswith('PROBLEM'), hit)
        self.assertIn('4,320', hit[0])

    def test_init_writes_no_workflow_and_no_schedule_in_any_starting_state(self):
        from onboarding import setup

        def states():
            empty = Path(tempfile.mkdtemp())
            yield empty
            configured = Path(tempfile.mkdtemp())
            (configured / '.factory').mkdir()
            (configured / '.factory' / 'config.json').write_text('{}')
            yield configured
            old = Path(tempfile.mkdtemp())  # an existing project: a card template, an ignore file and a workflow
            (old / '.github' / 'ISSUE_TEMPLATE').mkdir(parents=True)
            (old / '.github' / 'ISSUE_TEMPLATE' / 'factory-card.md').write_text('x\n')
            (old / '.gitignore').write_text('build/\n')
            (old / '.github' / 'workflows').mkdir()
            (old / '.github' / 'workflows' / 'ci.yml').write_text('on: push\n')
            yield old

        for root in states():
            with self.subTest(root=root.name):
                steps = setup.plan_init(root)
                self.assertTrue(steps)
                for path, text in steps:
                    self.assertNotIn('workflows', Path(path).relative_to(root).parts, path)
                    self.assertIsNone(setup.CRON.search(text), path)
                before = {p.relative_to(root) for p in root.rglob('*') if 'workflows' in p.parts}
                setup.init(root, apply=True, out=lambda *_: None)
                after = {p.relative_to(root) for p in root.rglob('*') if 'workflows' in p.parts}
                self.assertEqual(after, before)  # init left the workflows folder exactly as it found it


if __name__ == '__main__':
    unittest.main()
