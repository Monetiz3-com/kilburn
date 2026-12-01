"""The kit's own workflow files: started by hand only, and every script they run exists."""

import re
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
FILES = sorted((KIT / '.github' / 'workflows').glob('*.y*ml'))
SCRIPT = re.compile(r'(?:python3?(?: -I)?|sh|bash)\s+(?:"\$GITHUB_WORKSPACE/)?((?:scripts|tests)/[\w./-]+)')


def triggers(text):
    """The top-level keys under `on:` of a workflow file."""
    block = re.search(r'^on:\n((?:[ \t]+.*\n|#.*\n|\n)*)', text, re.M)  # a comment at the margin does not end it
    inline = re.search(r'^on:[ \t]*(\S.*)$', text, re.M)
    if inline:
        return set(re.findall(r'[\w_]+', inline.group(1)))
    return set(re.findall(r'^  ([\w_]+):', block.group(1), re.M)) if block else set()


class TheKitsOwnWorkflows(unittest.TestCase):
    def test_there_is_a_workflow_to_judge(self):
        self.assertTrue(FILES)

    def test_every_workflow_starts_by_hand_only(self):
        for f in FILES:
            with self.subTest(f.name):
                self.assertEqual(triggers(f.read_text()), {'workflow_dispatch'})

    def test_the_trigger_reader_sees_a_schedule_and_a_push(self):
        self.assertEqual(triggers('on:\n  schedule:\n    - cron: "0 * * * *"\n  push:\njobs:\n'), {'schedule', 'push'})
        self.assertEqual(triggers('on: [push, pull_request]\n'), {'push', 'pull_request'})
        hidden = 'on:\n  workflow_dispatch:\n# note\n  push:\njobs:\n'
        self.assertEqual(triggers(hidden), {'workflow_dispatch', 'push'})

    def test_every_script_a_workflow_runs_exists(self):
        for f in FILES:
            named = SCRIPT.findall(f.read_text())
            self.assertTrue(named, f.name)
            for rel in named:
                with self.subTest(workflow=f.name, script=rel):
                    self.assertTrue((KIT / rel).exists(), rel)

    def test_the_script_reader_finds_a_script_that_is_gone(self):
        self.assertEqual(SCRIPT.findall('run: python3 -I scripts/sfk/ci_base.py\n'), ['scripts/sfk/ci_base.py'])


if __name__ == '__main__':
    unittest.main()
