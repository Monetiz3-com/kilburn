"""A package that owns a command carries it in its own `command.py`; the command line only names the package and asks
it. Who may run a command stays in the core: a package's command named owner-only is refused inside an agent exactly as
one of the command line's own, and its `run` is never reached. A package that is named and cannot be imported stops
the kit, one cannot take a name that is already a command's, and a `command.py` imports nothing of the kit at import."""

import argparse
import ast
import contextlib
import io
import os
import subprocess
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from commandline import dispatch, parser

from helpers import repo_with_origin
from sfk import hook

SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/scripts'


def standin(name='standin', calls=None, taken=()):
    """A package whose command.py has one command (and, for the test, perhaps names already taken)."""
    module = types.ModuleType('standinpkg.command')

    def add(sub):
        for each in (name, *taken):
            sub.add_parser(each, help='a stand-in')

    def run(a, root, cfg, ready, runner_gh, merge_gh):
        if a.cmd == name:
            (calls if calls is not None else []).append(a.cmd)
            print('the stand-in ran')
            return 7
        return None

    module.add, module.run = add, run
    return module


class APackageCarriesItsCommand(unittest.TestCase):
    def package(self, module, owner_only=False):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(
            mock.patch.dict(sys.modules, {'standinpkg': types.ModuleType('standinpkg'), 'standinpkg.command': module})
        )
        stack.enter_context(mock.patch.object(parser, 'PACKAGES', ('standinpkg',)))
        stack.enter_context(mock.patch.object(dispatch, 'PACKAGES', ('standinpkg',)))
        if owner_only:
            stack.enter_context(mock.patch.object(hook, 'OWNER_ONLY', hook.OWNER_ONLY + ('standin',)))

    def main(self, *argv, agent=False):
        _, root = repo_with_origin()
        out, err = io.StringIO(), io.StringIO()
        env = {'FACTORY_AGENT_RUN': '1'} if agent else {}
        old = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, old)
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = factory.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_a_package_command_runs_through_the_command_line_and_its_code_is_the_exit_code(self):
        calls = []
        self.package(standin(calls=calls))
        code, out, _ = self.main('standin')
        self.assertEqual((code, out, calls), (7, 'the stand-in ran\n', ['standin']))

    def test_a_package_command_that_is_owner_only_is_refused_inside_an_agent_and_never_reached(self):
        calls = []
        self.package(standin(calls=calls), owner_only=True)
        code, _, err = self.main('standin', agent=True)
        self.assertEqual(code, 1)
        self.assertIn("This is the owner's command (standin), and it was started inside an agent's run", err)
        self.assertEqual(calls, [])

    def test_the_same_command_outside_an_agent_runs(self):
        calls = []
        self.package(standin(calls=calls), owner_only=True)
        self.assertEqual(self.main('standin')[0], 7)
        self.assertEqual(calls, ['standin'])

    def test_a_package_named_but_missing_stops_the_kit_it_is_not_skipped(self):
        with mock.patch.object(parser, 'PACKAGES', ('nosuchpackage',)):
            with self.assertRaises(ModuleNotFoundError):
                parser.build_parser('x', '0')

    def test_a_package_cannot_take_the_name_of_a_command_that_exists(self):
        self.package(standin(taken=('status',)))
        with self.assertRaises((RuntimeError, argparse.ArgumentError)) as caught:  # the second: argparse of 3.11 and on
            parser.build_parser('x', '0')
        self.assertRegex(str(caught.exception), 'redefines a command|conflicting subparser')

    def test_a_command_py_imports_nothing_of_the_kit_when_it_is_imported(self):
        for package in parser.PACKAGES:
            code = (
                'import sys; sys.path.insert(0, %r); import %s.command as c; '
                'print(sorted(m for m, v in sys.modules.items() '
                "if getattr(v, '__file__', None) and v.__file__.startswith(%r) and m not in ('%s', '%s.command')))"
            ) % (SCRIPTS, package, SCRIPTS, package, package)
            done = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True)
            self.assertEqual((done.returncode, done.stdout.strip()), (0, '[]'), '%s: %s' % (package, done.stderr))

    def test_a_command_py_holds_only_imports_definitions_and_plain_values_so_nothing_runs_before_the_refusal(self):
        for package in parser.PACKAGES:
            tree = ast.parse(Path('%s/%s/command.py' % (SCRIPTS, package)).read_text())
            for node in tree.body:
                plain = isinstance(node, (ast.Assign, ast.AnnAssign)) and not any(
                    isinstance(part, ast.Call) for part in ast.walk(node)
                )
                docstring = isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
                self.assertTrue(
                    docstring or plain or isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)),
                    '%s/command.py line %d runs code at import: a command.py only defines' % (package, node.lineno),
                )


if __name__ == '__main__':
    unittest.main()
