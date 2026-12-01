"""A test file imports nothing from `scripts/` before it has put `scripts/` on the import path, so that every file runs
alone as it does in the full run (`test_imports_alone` proves it by importing each file in a fresh process, which is
slow; this reads the files instead and is in the fast set). The import sorter keeps `_paths` first: pyproject.toml gives
it a section of its own, after the standard library and before everything else."""

import ast
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

TESTS = Path(__file__).resolve().parent
SCRIPTS = {p.stem if p.is_file() else p.name for p in (TESTS.parent / 'scripts').iterdir() if p.name[0] != '_'}


def statements(path):
    """The top-level statements of a file in order: ('import', module) or ('path', '') for a `sys.path.insert`."""
    out = []
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Import):
            out += [('import', a.name.split('.')[0]) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            out.append(('import', (node.module or '').split('.')[0]))
        elif isinstance(node, ast.Expr) and 'sys.path.insert' in ast.unparse(node):
            out.append(('path', ''))
    return out


def violations(files, folder=TESTS):
    """[(file, the module it imports from scripts/ first)] for each file that does so before anything sets the path:
    `_paths`, a `sys.path.insert`, or another test module that itself sets it first."""
    safe = {}

    def sets_path(module):
        if module == '_paths':
            return True
        if module not in safe:
            safe[module] = False  # a cycle is not a setter
            target = folder / (module + '.py')
            safe[module] = target.is_file() and first_is_safe(target) == 'sets'  # a neutral helper sets nothing
        return safe[module]

    def first_is_safe(path):
        """'sets' when the file puts scripts/ on the path before it imports from there, the name of the kit module it
        imports first when it does not, '' when it imports nothing from scripts/ (a neutral helper: it sets nothing)."""
        for kind, name in statements(path):
            if kind == 'path' or sets_path(name):
                return 'sets'
            if name in SCRIPTS:
                return name
        return ''

    return [
        (f.name, bad) for f in files if f.name != '_paths.py' for bad in [first_is_safe(f)] if bad and bad != 'sets'
    ]


class NoTestImportsTheKitBeforeThePath(unittest.TestCase):
    def test_every_test_file_puts_scripts_on_the_path_first(self):
        self.assertEqual(violations(sorted(TESTS.glob('*.py'))), [])

    def test_a_file_that_imports_the_kit_first_is_caught_and_the_right_order_is_not(self):
        folder = Path(tempfile.mkdtemp())
        (folder / 'wrong.py').write_text('import os\nfrom adoption import adopt\nimport _paths\n')
        (folder / 'right.py').write_text('import os\nimport _paths\nfrom adoption import adopt\n')
        (folder / 'by_hand.py').write_text('import sys\nsys.path.insert(0, "x")\nfrom sfk import common\n')
        (folder / 'through_a_helper.py').write_text('import helper\nfrom sfk import common\n')
        (folder / 'helper.py').write_text('import _paths\n')
        (folder / 'bad_helper.py').write_text('from codemap import build\nimport _paths\n')
        (folder / 'neutral.py').write_text('import os\n')  # imports nothing from scripts/: it sets no path either
        (folder / 'uses_neutral.py').write_text('import neutral\nfrom sfk import common\n')
        files = sorted(folder.glob('*.py'))
        self.assertEqual(
            violations(files, folder),
            [('bad_helper.py', 'codemap'), ('uses_neutral.py', 'sfk'), ('wrong.py', 'adoption')],
        )


if __name__ == '__main__':
    unittest.main()
