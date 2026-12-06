"""KI-43: a task said to be there by a quoted line is shown with the lines around the quote, and a line inside a block
comment or a docstring is marked as a comment, as a line that starts with a comment mark, a test file and a vendored
copy already were. The owner reads the context before saying which tasks are not done."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_42 as old
from test_w22_fs_42 import evidence_project


class AQuoteIsShownInItsPlace(unittest.TestCase):
    write = old.Evidence.write  # the verdicts through the command, as that suite makes them

    def commit(self, p, name, text):
        Path(p, name).parent.mkdir(parents=True, exist_ok=True)
        Path(p, name).write_text(text)
        git = ['git', '-C', str(p), '-c', 'user.name=t', '-c', 'user.email=t' + chr(64) + 'example.org']
        subprocess.run(git + ['add', name], check=True)
        subprocess.run(git + ['commit', '-q', '-m', name], check=True)

    def verdict(self, name, quote):
        return {'tasks': [{'task': 'Export', 'verdict': 'exists', 'file': name, 'quote': quote}], 'left_out': []}

    def test_the_two_lines_before_and_after_the_quote_are_shown_with_their_numbers(self):
        with tempfile.TemporaryDirectory() as t:
            p = evidence_project(t)
            self.commit(
                p, 'src/e.py', 'import os\n\n\ndef export_all(rows, path):\n    write(rows)\n    return path\n\nlast\n'
            )
            code, out = self.write(p, self.verdict('src/e.py', 'def export_all(rows, path):'))
            self.assertEqual(code, 0, out)
            self.assertIn('>    4  def export_all(rows, path):', out)
            self.assertIn('|    2  ', out)  # the blank line two lines up is shown too
            self.assertIn('|    5  write(rows)', out)
            self.assertIn('|    6  return path', out)
            self.assertNotIn('last', out)  # only two lines after
            self.assertNotIn(' (a comment)', out)

    def test_a_quote_inside_a_block_comment_is_marked_as_a_comment(self):
        with tempfile.TemporaryDirectory() as t:
            p = evidence_project(t)
            self.commit(p, 'src/e.js', 'x = 1;\n/*\n the export of every row is finished here\n*/\nfn();\n')
            _, out = self.write(p, self.verdict('src/e.js', 'the export of every row is finished here'))
            self.assertIn('"the export of every row is finished here" (a comment)', out)

    def test_a_quote_inside_a_docstring_is_marked_as_a_comment_and_code_after_it_is_not(self):
        with tempfile.TemporaryDirectory() as t:
            p = evidence_project(t)
            doc = '    ' + '"' * 3 + '\n'
            text = (
                'def f():\n'
                + doc
                + '    the export of every row is finished here\n'
                + doc
                + '    return export_every_row(rows)\n'
            )
            self.commit(p, 'src/f.py', text)
            _, out = self.write(p, self.verdict('src/f.py', 'the export of every row is finished here'))
            self.assertIn('(a comment)', out)
            _, out = self.write(p, self.verdict('src/f.py', 'return export_every_row(rows)'))
            self.assertNotIn('(a comment)', out)

    def test_a_line_with_control_characters_in_the_context_is_shown_without_them(self):
        with tempfile.TemporaryDirectory() as t:
            p = evidence_project(t)
            self.commit(p, 'src/g.py', 'a = 1\nb = "\x1b[31mred"\ndef export_all(rows, path): pass\n')
            _, out = self.write(p, self.verdict('src/g.py', 'def export_all(rows, path): pass'))
            self.assertNotIn('\x1b', out)
            self.assertIn('b = "?[31mred"', out)


if __name__ == '__main__':
    unittest.main()
