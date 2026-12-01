"""The agent's guard refuses the owner's two flags before the command starts: `fresh uninstall --undo` removes a file
and `install --take-over` replaces a newer set of skills, so each is the owner's; the plain forms stay open."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_hook

from sfk import hook


class Guard(unittest.TestCase):
    def decide(self, command):
        return hook.decide(test_hook.bash(command), test_hook.Ctx().ctx)

    def test_the_two_flags_are_refused_in_every_spelling(self):
        for cmd in (
            'python3 scripts/factory.py fresh uninstall --undo 3:abc123',
            'python3 scripts/factory.py fresh uninstall --undo=3:abc123',
            'python3 /kit/scripts/factory.py install --tool codex --take-over',
            'factory install --take-over',
        ):
            d = self.decide(cmd)
            self.assertNotEqual(d['decision'], 'allow', cmd)
            self.assertIn("owner's command", d.get('reason', ''), cmd)

    def test_the_plain_forms_are_not_refused_for_that_reason(self):
        for cmd in ('python3 scripts/factory.py fresh uninstall', 'python3 scripts/factory.py install --tool codex'):
            self.assertNotIn("owner's command", self.decide(cmd).get('reason', ''), cmd)


if __name__ == '__main__':
    unittest.main()
