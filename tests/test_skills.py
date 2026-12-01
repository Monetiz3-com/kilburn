"""The helpers the skill tests share (`commands`, `parse`): a `factory ...` command parses with the real CLI."""

import argparse
import re
import shlex
import sys
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))

import factory  # noqa: E402


class Parsed(Exception):
    pass


def commands(text):
    """Every `factory ...` command: lines of fenced blocks, and inline code spans."""
    out = []
    fenced = False
    for line in text.splitlines():
        if line.strip().startswith('```'):
            fenced = not fenced
            continue
        if fenced and line.strip().startswith('factory '):
            out.append(line.strip())
    return out + re.findall(r'`(factory [^`]+)`', text)


def parse(cmd):
    """Parse with factory.py's own parser and stop before anything runs. Returns the namespace or raises."""
    real = argparse.ArgumentParser.parse_args

    def stop(self, args=None, namespace=None):
        raise Parsed(real(self, args, namespace))

    with mock.patch.object(argparse.ArgumentParser, 'parse_args', stop), redirect_stderr(StringIO()) as err:
        try:
            factory.main(shlex.split(cmd)[1:])
        except Parsed as p:
            return p.args[0]
        except SystemExit:
            raise AssertionError('%r is not a factory command: %s' % (cmd, err.getvalue().strip())) from None
    raise AssertionError('%r ran without parsing' % cmd)


class Skills(unittest.TestCase):
    def test_a_made_up_command_or_flag_fails(self):
        for bad in ('factory take 12', 'factory park 12 "x" --give-up', 'factory answer four "x"'):
            with self.assertRaisesRegex(AssertionError, 'is not a factory command'):
                parse(bad)


if __name__ == '__main__':
    unittest.main()
