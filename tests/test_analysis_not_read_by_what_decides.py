"""Nothing that decides reads the analysis: the grade, the gates, risk and scope, the trace, the evidence, the page's
checks and the approvals never import it (a model's description of the code may be wrong, and what lands must not stand
on it). A static test over the source, and the same test over a copy with one import planted, which it refuses."""

import ast
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
DECIDING = (  # the files that decide what may land, be released or be approved
    'sfk/mergejob.py',
    'sfk/gates.py',
    'sfk/gateprofile.py',
    'sfk/classifier.py',
    'sfk/scope.py',
    'sfk/trace.py',
    'sfk/evidence.py',
    'sfk/page.py',
    'sfk/approvals.py',
    'sfk/decisions.py',
    'sfk/halts.py',
    'sfk/release.py',
    'monitoring/review.py',
    'sfk/records.py',
    'sfk/limits.py',
    'sfk/plan.py',
    'sfk/flow.py',
    'mapquery/reach.py',
    'planning/staleness.py',
)


ALLOWED = {  # who may reach the analysis at all, and what of it: each is advice to a model or to the owner
    'sfk/runner.py': ['analysis.tick'],  # the runner's own pass, within its halts and pauses
    'prompting/mapslice.py': ['analysis.orient'],  # orientation after the measured slice
    'teampack/brief.py': ['analysis.orient'],  # orientation in a brief
    'freshstart/existing.py': ['analysis.setup'],  # the question set-up asks
}


def edges(path):
    """What of `analysis` a file reaches, anywhere in it (a lazy import inside a function counts): `analysis.store` for
    `import analysis.store` and for `from analysis import store`, the same by `import_module('analysis.store')` or
    `__import__`, and the folder the store keeps its records in (`state/analysis`) named in a string: reading the store
    by its path is reading it."""
    out = []
    for node in ast.walk(ast.parse(Path(path).read_text())):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names if a.name.split('.')[0] == 'analysis']
        elif isinstance(node, ast.ImportFrom) and not node.level and (node.module or '').split('.')[0] == 'analysis':
            out += ['%s.%s' % (node.module, a.name) if node.module == 'analysis' else node.module for a in node.names]
        elif isinstance(node, ast.Call) and node.args:
            name = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
            first = node.args[0]
            if name in ('import_module', '__import__') and isinstance(first, ast.Constant):
                if str(first.value).split('.')[0] == 'analysis':
                    out.append(str(first.value))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and 'state/analysis' in node.value:
            out.append('the folder of the store')
    return out


def reachers():
    """{file under scripts/ outside analysis/: what of the analysis it reaches}, for every file that reaches any."""
    found = {}
    for p in sorted(SCRIPTS.rglob('*.py')):
        rel = p.relative_to(SCRIPTS).as_posix()
        if not rel.startswith('analysis/') and (got := edges(p)):
            found[rel] = sorted(got)
    return found


class NothingThatDecidesImportsTheAnalysis(unittest.TestCase):
    def test_no_file_of_the_deciding_set_imports_it(self):
        found = {f: edges(SCRIPTS / f) for f in DECIDING if edges(SCRIPTS / f)}
        self.assertEqual(found, {}, 'a file that decides must not read the analysis')

    def test_no_file_of_the_kit_reaches_it_but_the_four_that_give_advice(self):
        """Not only the files that decide: a helper of another folder that a deciding file calls would carry the
        analysis to it, so every file of scripts/ is held to the list, and a new one fails until it is named."""
        self.assertEqual(reachers(), ALLOWED)

    def test_every_file_of_the_deciding_set_exists(self):
        self.assertEqual([f for f in DECIDING if not (SCRIPTS / f).is_file()], [])

    def test_a_planted_import_into_a_copy_of_the_grade_is_refused(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        copy = tmp / 'mergejob.py'
        shutil.copy(SCRIPTS / 'sfk/mergejob.py', copy)
        self.assertEqual(edges(copy), [])
        copy.write_text(copy.read_text() + '\n\ndef _planted():\n    from analysis import store\n    return store\n')
        self.assertEqual(edges(copy), ['analysis.store'])  # a lazy import inside a function is seen too
        copy.write_text(copy.read_text() + '\nimport analysis.store\n')
        self.assertEqual(sorted(edges(copy)), ['analysis.store', 'analysis.store'])

    def test_a_helper_outside_the_core_an_import_by_name_and_a_path_are_each_found(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        by_helper = tmp / 'x.py'
        by_helper.write_text('from analysis import store\n')
        self.assertEqual(edges(by_helper), ['analysis.store'])  # a helper in reporting/, called by a deciding file
        by_name = tmp / 'y.py'
        by_name.write_text(
            "import importlib\nimportlib.import_module('analysis.store')\n__import__('analysis.words')\n"
        )
        self.assertEqual(sorted(edges(by_name)), ['analysis.store', 'analysis.words'])
        by_path = tmp / 'z.py'
        by_path.write_text("FOLDER = '.factory/state/analysis'\n")
        self.assertEqual(edges(by_path), ['the folder of the store'])
        with_other = tmp / 'w.py'
        with_other.write_text("import importlib\nimportlib.import_module('codemap.query')\n")
        self.assertEqual(edges(with_other), [])  # another package is not the analysis


if __name__ == '__main__':
    unittest.main()
