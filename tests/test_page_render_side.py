"""The page as drawn decides nothing: no module that decides (the queue, the owner's records and their reader, the
release steps, the marks, the runner, the merge job and adoption) imports it, and what it defines is not named by
them. The page as computed (`sfk/page.py`) is where they read from."""

import ast
import unittest
from pathlib import Path

import _paths  # noqa: F401

KIT = Path(__file__).resolve().parent.parent
SCRIPTS = KIT / 'scripts'
DECIDING = (
    'sfk/queue.py',
    'sfk/decisions.py',
    'sfk/approvals.py',
    'sfk/release.py',
    'sfk/marks.py',
    'sfk/runner.py',
    'sfk/mergejob.py',
    'sfk/flow.py',
)
DRAWN = SCRIPTS / 'reporting' / 'pagerender.py'


def defined():
    tree = ast.parse(DRAWN.read_text())
    out = set()
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            out.add(n.name)
        elif isinstance(n, ast.Assign):
            out |= {t.id for t in n.targets if isinstance(t, ast.Name)}
    return out


class PageAsDrawn(unittest.TestCase):
    def files(self):
        return [SCRIPTS / f for f in DECIDING] + sorted((SCRIPTS / 'adoption').glob('*.py'))

    def test_no_deciding_module_imports_the_drawn_page(self):
        for path in self.files():
            with self.subTest(module=path.name):
                self.assertNotIn('pagerender', path.read_text(), '%s names the page as drawn' % path.name)

    def test_no_deciding_module_reads_a_name_the_drawn_page_defines_from_the_page(self):
        drawn = defined() - {'MARK'}
        for path in self.files():
            with self.subTest(module=path.name):
                tree = ast.parse(path.read_text())
                used = {
                    n.attr
                    for n in ast.walk(tree)
                    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == 'page'
                }
                self.assertEqual(sorted(used & drawn), [], '%s reads the drawing of the page' % path.name)

    def test_the_drawn_page_reads_the_computed_page_and_not_the_other_way_at_import_time(self):
        tree = ast.parse((SCRIPTS / 'sfk' / 'page.py').read_text())
        top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        text = '\n'.join(ast.unparse(n) for n in top)
        self.assertNotIn('pagerender', text, 'the page imports its drawing only when it draws')
        self.assertIn('from sfk import', ast.unparse(ast.parse(DRAWN.read_text())))


if __name__ == '__main__':
    unittest.main()
