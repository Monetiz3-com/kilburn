"""The reviewer's evidence is laid out as text in one place (`prompting.layout.render`): the text a reviewer is given is
the same for a full set of evidence and for a bare one, byte for byte, and `agents.prompt` puts exactly that text in the
reviewer's prompt."""

import unittest

import _paths  # noqa: F401

from prompting import layout

FULL = {
    'spec': 'The spec text.',
    'files': ['src/a.py', 'src/b.py'],
    'tests': ['tests/test_a.py'],
    'unclear': ['src/test/route.ts'],
    'head': 'abc123',
    'checks': ['factory/test success'],
    'reach': 'src/a.py is used by src/c.py',
    'stale': 'src/a.py changed by 1234 (a subject)',
    'diff': 'diff --git a/x b/x\n+line\n',
}
BARE = {'spec': 'S', 'files': [], 'tests': [], 'head': 'h', 'checks': [], 'diff': 'D'}
EXPECTED_FULL = (
    '=== Spec\n'
    'The spec text.\n'
    '\n'
    '=== Changed files (2)\n'
    'src/a.py\n'
    'src/b.py\n'
    '\n'
    '=== Tests changed (1)\n'
    'tests/test_a.py\n'
    'In a test folder, but not named or set as tests, so it cannot be told whether they test anything: '
    'src/test/route.ts\n'
    '\n'
    '=== Checks on abc123\n'
    'factory/test success\n'
    '\n'
    "=== Who else uses the changed files (computed by the factory from the code on main; check the task's reach "
    'claim against it, not the other way round)\n'
    'src/a.py is used by src/c.py\n'
    '\n'
    '=== Changed on main since the spec (computed from git)\n'
    'src/a.py changed by 1234 (a subject)\n'
    '\n'
    '=== Diff (main...abc123)\n'
    'diff --git a/x b/x\n'
    '+line\n'
    '\n'
    '=== End of evidence\n'
)
EXPECTED_BARE = (
    '=== Spec\n'
    'S\n'
    '\n'
    '=== Changed files (0)\n'
    '(none)\n'
    '\n'
    '=== Tests changed (0)\n'
    '(none: say so if the Acceptance needs a test)\n'
    '\n'
    '=== Checks on h\n'
    '(none reported)\n'
    '\n'
    '=== Diff (main...h)\n'
    'D\n'
    '=== End of evidence\n'
)


class TheEvidenceLayout(unittest.TestCase):
    def test_a_full_set_of_evidence_is_laid_out_byte_for_byte_as_it_always_was(self):
        self.assertEqual(layout.render(FULL), EXPECTED_FULL)

    def test_a_bare_set_says_what_is_missing_and_ends_the_evidence(self):
        self.assertEqual(layout.render(BARE), EXPECTED_BARE)


if __name__ == '__main__':
    unittest.main()
