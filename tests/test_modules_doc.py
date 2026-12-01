"""docs/MODULES.md names every file of the core and of every package beside it once, and nothing that is not there."""

import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (finds the packages beside the core)

KIT = Path(__file__).resolve().parent.parent
CORE = ['scripts/factory.py'] + sorted('scripts/sfk/' + p.name for p in (KIT / 'scripts' / 'sfk').glob('*.py'))
BESIDE = sorted(  # every package beside the core: found, so a new one must be named too
    'scripts/%s/%s' % (d, p.name) for d in _paths.CODE_FOLDERS if d != 'sfk' for p in (KIT / 'scripts' / d).glob('*.py')
)


def named():
    """The file names the document puts in backticks at the start of a list line, as paths, in order."""
    out = []
    for ln in (KIT / 'docs' / 'MODULES.md').read_text().splitlines():
        if ln.startswith('- `'):
            for n in re.findall(r'`([\w/.]+\.py)`', ln.split(':', 1)[0]):
                out.append(n if '/' in n else 'scripts/sfk/' + n)
    return out


class Modules(unittest.TestCase):
    def test_every_file_of_the_core_is_named_exactly_once(self):
        got = named()
        for f in CORE + BESIDE:
            self.assertEqual(got.count(f), 1, '%s is named %d times in docs/MODULES.md' % (f, got.count(f)))

    def test_nothing_is_named_that_is_not_there(self):
        self.assertEqual(sorted(set(named()) - set(CORE) - set(BESIDE)), [])

    def test_no_line_count_is_written_in_it(self):
        text = (KIT / 'docs' / 'MODULES.md').read_text()
        self.assertEqual(re.findall(r'\b\d[\d,]*\s+lines\b', text), [])


if __name__ == '__main__':
    unittest.main()


class NothingSaysAnythingOfWhatWasRemoved(unittest.TestCase):
    """The merge train, hosted grading, the workflow templates, the stand-alone merge-job loop and ci_base are gone: the
    owner's documents, the skills and the templates name none of them (docs/history, the program documents and the
    lessons record are history and may)."""

    GONE = (
        r'\bmerge train\b',
        r'factory-train',
        r'\.factory/train\.py',
        r'--train\b',
        r'merge-job\s+--(?:hosted|once|dry-run|interval|grade-only)',
        r'--hosted\b',
        r'hosted grading',
        r'--grade-only',
        r'\bci_base\b',
        r'ci-base',
        r'lander_kind',
        r'hosted_check',
        r'templates/workflows',
    )

    def test_the_documents_skills_and_templates_do_not_name_what_was_removed(self):
        files = [KIT / 'README.md', KIT / 'CONTRIBUTING.md', KIT / 'SECURITY.md']
        files += [p for p in (KIT / 'docs').glob('*.md') if p.name != 'LEARNINGS.md']
        files += [p for d in ('skills', 'templates') for p in (KIT / d).rglob('*') if p.is_file()]
        for f in files:
            if not f.exists():
                continue
            text = f.read_text(errors='replace')
            for rx in self.GONE:
                self.assertFalse(re.search(rx, text), '%s still says %s' % (f.relative_to(KIT), rx))
