"""Every module of every counted folder of the code imports, and so loads, the same alone as in the command line's own
order: each is imported in a fresh process on its own, so a circular import that only works because another module was
loaded first fails here by name (the command line imports everything in one order and hides it)."""

import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

import _paths

SCRIPTS = _paths.SCRIPTS


def modules():
    return sorted(
        '%s.%s' % (folder, p.stem)
        for folder in _paths.CODE_FOLDERS
        for p in (SCRIPTS / folder).glob('*.py')
        if p.stem != '__init__'
    )


def imports_alone(name):
    code = 'import sys; sys.path.insert(0, %r); import %s' % (str(SCRIPTS), name)
    r = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, cwd=str(SCRIPTS.parent))
    return '' if r.returncode == 0 else '%s: %s' % (name, (r.stderr.strip().splitlines() or ['?'])[-1])


class CodeImportsAlone(unittest.TestCase):
    def test_every_module_of_every_counted_folder_imports_in_a_fresh_process(self):
        self.assertIn('sfk.mergejob', modules())
        with ThreadPoolExecutor(max_workers=4) as pool:
            bad = [x for x in pool.map(imports_alone, modules()) if x]
        self.assertEqual(bad, [], 'modules that need another one loaded first')


if __name__ == '__main__':
    unittest.main()
