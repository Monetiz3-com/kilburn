"""Four sentences the pages carry for the owner: what a hand merge meets where the kit protects main, what the kit's
hook does to a project's own allow rules, and that the factory's own sessions are left alone."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def flat(path):
    return ' '.join((ROOT / path).read_text().split())


class WhatThePagesSay(unittest.TestCase):
    def test_a_hand_merge_is_not_promised_where_the_protection_refuses_it(self):
        for path in ('README.md', 'docs/POSITIONING.md'):
            text = flat(path)
            self.assertIn("Where the kit's protection for main is on, GitHub refuses a hand merge", text, path)
            self.assertNotIn('You can still merge by hand on GitHub', text, path)

    def test_the_hooks_allow_replaces_the_projects_saved_allow_rules(self):
        text = flat('docs/CODEX.md')
        self.assertIn('answers "allow" to every call it does not refuse', text)
        self.assertIn('stop deciding what that agent may do', text)

    def test_the_owner_is_told_to_leave_the_factorys_sessions_alone(self):
        text = flat('docs/RUNNER.md')
        self.assertIn("Leave the factory's own sessions alone", text)
        self.assertIn('`.factory/work/`', text)


if __name__ == '__main__':
    unittest.main()
