"""A3 (T31, audit): every module of the kit is reached by something that runs. A module no other module imports is
either a command of `factory.py`, or reached by its file: `relay_client.py` is mounted into the agent's container by
the sandbox. The test names that one and proves it is reached, and fails for a module that nothing reaches."""

import ast
import shutil
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from commandline.parser import PACKAGES
from test_ceilings import FOLDERS

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import relay, sandbox

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
BY_FILE = {'releasing/setversion'}  # reached by its file, not by an import: the release guide runs it by its name
_UNUSED = set()  # a module reached by its file and not by an import: none (the hook in a box imports the relay client)


def imports_of(path, folder):
    """The modules, as `folder/module`, that one file imports: from any counted folder, in any form (`from F import
    M`, `from F.M import x`, `import F.M`, `from . import M`, `from .M import x`), under any alias, at any depth."""
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.ImportFrom):
            base = (folder or '') if node.level else (node.module or '').split('.')[0]
            if node.level and node.module:
                out.add('%s/%s' % (base, node.module.split('.')[0]))
            elif '.' in (node.module or ''):
                out.add('%s/%s' % tuple(node.module.split('.')[:2]))
            else:
                out |= {'%s/%s' % (base, alias.name) for alias in node.names}
        elif isinstance(node, ast.Import):
            out |= {'%s/%s' % tuple(a.name.split('.')[:2]) for a in node.names if '.' in a.name}
    return out


def unreached(scripts=SCRIPTS, by_file=BY_FILE):
    """Every module of the core and of every package the ceilings count (`_paths.CODE_FOLDERS`) that the command line
    (`factory.py`) cannot reach by following imports, as `folder/module`."""
    folders = _paths.CODE_FOLDERS
    mods = {'%s/%s' % (d, p.stem): p for d in folders for p in (scripts / d).glob('*.py') if p.stem != '__init__'}
    edges = {k: imports_of(p, k.split('/')[0]) for k, p in mods.items()}
    named = {'%s/command' % package for package in PACKAGES}  # the command line imports these by the names it holds
    seen, todo = set(), set(imports_of(scripts / 'factory.py', None)) | set(by_file) | named
    while todo:
        m = todo.pop()
        if m not in seen and m in mods:
            seen.add(m)
            todo |= edges[m]
    return sorted(set(mods) - seen)


class EveryModuleIsReached(unittest.TestCase):
    def test_every_module_of_every_counted_folder_is_reached_from_the_command_line(self):
        self.assertEqual(unreached(), [], 'a module nothing imports or names: remove it')

    def test_the_one_that_is_reached_by_its_file_is_reached_only_that_way(self):
        self.assertEqual(unreached(by_file=()), sorted(BY_FILE))  # and no third one hides among them

    def test_the_folders_are_the_ones_the_ceilings_count_so_a_new_package_is_covered_the_day_it_is_counted(self):
        self.assertEqual(set(_paths.CODE_FOLDERS) - {'sfk'}, set(FOLDERS) - {'core'})

    def test_a_module_planted_in_any_counted_folder_is_found_and_so_is_a_pair_that_only_names_each_other(self):
        for folder in _paths.CODE_FOLDERS:
            with tempfile.TemporaryDirectory() as tmp:
                scripts = Path(tmp) / 'scripts'
                shutil.copytree(SCRIPTS, scripts, ignore=shutil.ignore_patterns('__pycache__'))
                (scripts / folder / 'orph.py').write_text('def _o():\n    pass\n')
                self.assertEqual(unreached(scripts), [folder + '/orph'], folder)
                (scripts / folder / 'orph.py').write_text('from . import orph2\n')
                (scripts / folder / 'orph2.py').write_text('from %s import orph\n' % folder)
                self.assertEqual(unreached(scripts), [folder + '/orph', folder + '/orph2'], folder)

    def test_an_import_counts_from_any_folder_in_any_form_and_under_any_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'x.py'
            src.write_text(
                'from planning import requirement_ids as ids\nfrom sfk import (\n    plan,\n    tasks as t,\n)\n'
                'import teampack.reader\nfrom adoption.adopt import run\n'
                'def f():\n    from . import local\n    from .sibling import y\n'
            )
            self.assertEqual(
                imports_of(src, 'readers'),
                {
                    'planning/requirement_ids',
                    'sfk/plan',
                    'sfk/tasks',
                    'teampack/reader',
                    'adoption/adopt',
                    'readers/local',
                    'readers/sibling',
                },
            )

    def test_the_sandbox_mounts_the_relay_client_into_the_agents_container(self):
        cfg = {'sandbox': {'runtime': 'docker', 'image': 'agent:1'}}
        argv = sandbox.container_argv(cfg, 'box', '/tmp/box', '/tmp/sock', {}, ['claude'])
        self.assertTrue(relay.CLIENT.is_file())
        self.assertIn('%s:%s:ro' % (relay.CLIENT, sandbox.CLIENT_IN), argv)
        self.assertEqual(relay.CLIENT.name, 'relay_client.py')


if __name__ == '__main__':
    unittest.main()
