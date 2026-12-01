"""The command line is defined in `scripts/commandline/` and run from `scripts/factory.py`: every command still has its
help, a bad option still exits `2` with a usage line, and the version is still printed. Through `factory.main`.
Nothing here runs in a real account."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from commandline.parser import build_parser


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = factory.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


def commands():
    sub = next(a for a in build_parser('x', '0')._actions if hasattr(a, 'choices') and a.choices)
    return sorted(sub.choices)


class TheCommandLine(unittest.TestCase):
    def test_every_command_has_a_help_that_exits_zero_and_a_bad_option_that_exits_two(self):
        found = commands()
        self.assertGreater(len(found), 30)
        for name in found:
            with self.subTest(command=name):
                code, out, _ = run(name, '--help')
                self.assertEqual((code, out.startswith('usage: factory.py %s' % name)), (0, True), out[:80])
                code, _, err = run(name, '--no-such-option-x')
                self.assertEqual(code, 2, name)
                self.assertIn('usage: factory.py', err)

    def test_the_top_help_names_every_command_the_version_is_printed_and_no_command_is_refused(self):
        code, out, _ = run('--help')
        self.assertEqual(code, 0)
        for name in commands():
            self.assertIn(name, out)
        code, out, _ = run('--version')
        self.assertEqual((code, bool(out.strip())), (0, True))
        self.assertEqual(run()[0], 2)  # no command
        self.assertEqual(run('nosuchcommand')[0], 2)

    def test_the_description_and_the_version_are_the_callers(self):
        parser = build_parser('the description', '9.9')
        self.assertEqual(parser.description, 'the description')
        with redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit):
                parser.parse_args(['--version'])
        self.assertEqual(out.getvalue().strip(), '9.9')


if __name__ == '__main__':
    unittest.main()
