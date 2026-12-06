"""No page says Codex "has no" pre-tool hook: what the kit knows is that its hook for Codex is wired and tested with a
stand-in, and not yet run against a real Codex, so its guard rests on Codex's own sandbox and approval settings. A
page that says the tool has none claims more than is known."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROOTS = ['README.md', 'THREAT_MODEL.md', 'SECURITY.md', 'CONTRIBUTING.md']
PAGES = ROOTS + [
    str(p.relative_to(ROOT)) for d in ('skills', 'templates', 'profiles', 'packs') for p in (ROOT / d).rglob('*.md')
]
PAGES += [str(p.relative_to(ROOT)) for p in (ROOT / 'docs').glob('*.md')]  # docs/program is a dated record
NONE = r'\b(has|have|having|get|gets|with|there is) no (such |pre-tool |PreToolUse )*hook'
CLAIM = re.compile(r'codex[^.\n]{0,80}%s|%s[^.\n]{0,40}\(codex|no pre-tool hook \(codex' % (NONE, NONE), re.I)


class CodexHookWords(unittest.TestCase):
    def test_no_page_says_codex_has_no_hook(self):
        said = [p for p in PAGES if CLAIM.search((ROOT / p).read_text())]
        self.assertEqual(
            said,
            [],
            "say: the kit's hook for Codex is wired and tested with a stand-in, and not yet run against a real Codex",
        )

    def test_the_pages_that_speak_of_it_say_what_the_kit_knows(self):
        for p in ('README.md', 'THREAT_MODEL.md', 'SECURITY.md', 'docs/HOW-IT-WORKS.md', 'docs/CODEX.md'):
            text = ' '.join((ROOT / p).read_text().split())
            self.assertIn('tested with a stand-in, and not yet run against a real Codex', text, p)
            self.assertIn("Codex's own sandbox and approval settings", text, p)

    def test_the_old_phrasings_are_caught(self):
        for said in (
            'a model tool that has no pre-tool hook (Codex: see x)',
            'Codex has no such hook',
            'Codex and others get no pre-tool hook',
            'Codex, which has no hook of its own',
        ):
            self.assertTrue(CLAIM.search(said), said)
        self.assertFalse(CLAIM.search("the kit's pre-tool hook for Codex is wired and tested with a stand-in"))

    def test_a_sentence_after_a_semicolon_starts_small(self):
        self.assertNotIn('; The kit does not yet', (ROOT / 'README.md').read_text())

    def test_the_real_run_page_lists_the_hook_as_open(self):
        text = (ROOT / 'docs/REAL-RUN.md').read_text()
        self.assertIn('A pre-tool hook for Codex.', text)
        self.assertIn('Wired and tested with a stand-in, not yet run against a real Codex', ' '.join(text.split()))


if __name__ == '__main__':
    unittest.main()
