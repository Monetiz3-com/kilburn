"""0.9.3, native Windows (KI-39), piece 7: the kit's text is UTF-8 with `\\n` line ends on every computer
(`hostos.textio`), and the scripts that were edited to say so."""

import ast
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from hostos import textio

SCRIPTS = Path(_paths.__file__).resolve().parent.parent / 'scripts'


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)


class TheText(Folder):
    def test_a_write_is_utf_8_with_line_feeds_and_a_read_gives_it_back(self):
        path = self.tmp / 'a.txt'
        self.assertEqual(textio.write_text(path, 'é\nb\n'), 4)
        self.assertEqual(path.read_bytes(), b'\xc3\xa9\nb\n')
        self.assertEqual(path.read_text(encoding='utf-8'), 'é\nb\n')

    def test_a_line_end_the_text_holds_is_kept_and_one_the_file_holds_is_read_as_a_line_feed(self):
        path = self.tmp / 'b.txt'
        textio.write_text(path, 'a\r\nb')
        self.assertEqual(path.read_bytes(), b'a\r\nb')  # what the caller wrote, nothing added
        self.assertEqual(path.read_text(encoding='utf-8'), 'a\nb')  # universal newlines: a CRLF checkout reads as `\n`

    def test_an_append_adds_to_the_file_and_the_errors_word_is_passed_on(self):
        path = self.tmp / 'c.txt'
        textio.write_text(path, 'a\n')
        textio.write_text(path, 'b\n', append=True)
        self.assertEqual(path.read_text(encoding='utf-8'), 'a\nb\n')
        textio.write_text(path, 'x\udcffy', errors='surrogateescape')
        self.assertEqual(path.read_bytes(), b'x\xffy')  # the word reaches the encoder
        with self.assertRaises(UnicodeEncodeError):
            textio.write_text(path, 'x\udcffy')

    def test_the_computers_own_encoding_and_line_ending_are_never_asked_for(self):
        seen = []
        real = open

        def spy(*a, **kw):
            seen.append(kw)
            return real(*a, **kw)

        with mock.patch.object(textio, 'open', spy, create=True):
            textio.write_text(self.tmp / 'd', 'x')
        self.assertEqual([k.get('encoding') for k in seen], ['utf-8'])
        self.assertEqual(seen[0].get('newline'), '\n')


class TheFirstUse(Folder):
    def test_what_a_runner_writes_down_of_an_agent_goes_through_textio(self):
        from sfk import leftovers

        calls = []
        real = textio.write_text

        def spy(path, text, **kw):
            calls.append(Path(path).name)
            return real(path, text, **kw)

        with mock.patch.object(leftovers, 'DIR', [self.tmp]), mock.patch.object(leftovers.textio, 'write_text', spy):
            leftovers.record('container', 'abc', runtime='docker')
        self.assertEqual(calls, ['container-abc.json'])
        self.assertIn('"runtime": "docker"', (self.tmp / 'container-abc.json').read_text(encoding='utf-8'))


class TheScriptsAfterTheEdit(unittest.TestCase):
    """The one-time edit is made (its tool is gone): every text call of the scripts names its encoding, and the files
    run by their file, which cannot import `hostos` before their own import path is set, still run."""

    def files(self):
        return [p for p in sorted(SCRIPTS.rglob('*.py')) if 'hostos' not in p.parts and '__pycache__' not in p.parts]

    def test_no_text_call_of_the_scripts_leaves_its_encoding_to_the_computer(self):
        bare = []
        for p in self.files():
            for n in ast.walk(ast.parse(p.read_text(encoding='utf-8'))):
                if (
                    isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ('read_text', 'write_text')
                    and not (isinstance(n.func.value, ast.Name) and n.func.value.id == 'textio')
                    and not any(k.arg == 'encoding' for k in n.keywords)
                ):
                    bare.append('%s:%d' % (p.relative_to(SCRIPTS), n.lineno))
        self.assertEqual(bare, [])

    def test_a_file_run_by_its_file_imports_nothing_of_the_kit_before_its_own_import_path(self):
        found = {}
        for p in self.files():
            tree = ast.parse(p.read_text(encoding='utf-8'))
            sets = [  # at the top level of the file: the line it runs when the file is run by its file
                n.lineno
                for n in tree.body
                if isinstance(n, ast.Expr)
                and isinstance(n.value, ast.Call)
                and ast.unparse(n.value.func) in ('sys.path.insert', 'sys.path.append')
            ]
            if not sets:
                continue
            early = [
                n.lineno
                for n in tree.body
                if isinstance(n, (ast.Import, ast.ImportFrom))
                and n.lineno < min(sets)
                and (getattr(n, 'module', None) or n.names[0].name).split('.')[0] in ('hostos', 'sfk')
            ]
            found[str(p.relative_to(SCRIPTS))] = early
        self.assertTrue(found)  # the census finds the files that set their own path
        self.assertEqual({k: v for k, v in found.items() if v}, {})

    def test_the_file_mounted_alone_in_a_container_imports_nothing_of_the_kit(self):
        tree = ast.parse((SCRIPTS / 'sfk' / 'relay_client.py').read_text(encoding='utf-8'))
        names = {
            (getattr(n, 'module', None) or a.name).split('.')[0]
            for n in ast.walk(tree)
            if isinstance(n, (ast.Import, ast.ImportFrom))
            for a in n.names
        }
        self.assertFalse(names & {'hostos', 'sfk', 'chatstart', 'freshstart', 'onboarding'}, names)

    def test_the_entries_run_by_their_file_run(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for argv, text, ok, where in (
            ([SCRIPTS / 'freshstart' / 'codexhook.py', tmp], '{}', (0, 2), tmp),
            ([SCRIPTS / 'hooks' / 'pretool'], '{}', (0, 2), tmp),
            ([SCRIPTS / 'hooks' / 'guarded.py', SCRIPTS / 'hooks' / 'pretool'], '{}', (0, 2), tmp),
            ([SCRIPTS / 'releasing' / 'setversion.py', 'not-a-version'], '', (1,), SCRIPTS.parent),  # writes nothing
            ([SCRIPTS / 'factory.py', '--version'], '', (0,), tmp),
        ):
            r = subprocess.run(
                [sys.executable, '-I', *map(str, argv)], input=text, capture_output=True, text=True, cwd=where
            )
            self.assertIn(r.returncode, ok, (argv[0], r.stderr))
            self.assertNotIn('Traceback', r.stderr, argv[0])
            self.assertNotIn('ModuleNotFoundError', r.stderr + r.stdout, argv[0])


if __name__ == '__main__':
    unittest.main()
