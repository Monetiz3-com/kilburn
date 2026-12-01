"""One fence round untrusted data, and one place that keeps a string from closing it: `agents.fenced`. No other file of
the kit writes a backtick as `\\u0060`, so a prompt that shows what a person or an agent wrote cannot be given a
fence that is easier to close."""

import re
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from sfk import agents

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
IDIOM = re.compile(r'\\u0060')  # a backtick written as \u0060, the way a fence is kept closed


def copies(files, base=SCRIPTS):
    """The files (as paths under `base`) that escape a backtick the way `agents.fenced` does, other than agents.py."""
    return [str(p.relative_to(base)) for p in files if p.name != 'agents.py' and IDIOM.search(p.read_text())]


class OneFence(unittest.TestCase):
    def test_no_file_but_the_one_core_function_escapes_a_backtick(self):
        self.assertEqual(copies(sorted(SCRIPTS.glob('**/*.py'))), [])

    def test_a_second_copy_of_the_escape_would_be_found(self):
        d = Path(tempfile.mkdtemp())
        (d / 'agents.py').write_text("x.replace('`', 'y')\n")
        (d / 'other.py').write_text("data = json.dumps(r).replace('`', '\\\\u0060')\n")
        (d / 'clean.py').write_text('data = fenced(r)\n')
        found = copies(sorted(d.glob('*.py')), d)
        self.assertEqual([Path(f).name for f in found], ['other.py'])

    def test_the_fence_is_one_and_every_backtick_in_the_data_is_written_out(self):
        got = agents.fenced({'a': 'x ``` y `'})
        self.assertTrue(
            got.startswith(agents.UNTRUSTED_FENCE + 'json\n') and got.endswith('\n' + agents.UNTRUSTED_FENCE)
        )
        self.assertEqual(
            got[len(agents.UNTRUSTED_FENCE) :].count('`'), len(agents.UNTRUSTED_FENCE)
        )  # only the closing fence


if __name__ == '__main__':
    unittest.main()
