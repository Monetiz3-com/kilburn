"""Every command of `factory.py` and every option and argument says in one sentence what it is for."""

import argparse
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory


class EveryCommandAndOptionExplainsItself(unittest.TestCase):
    def walk(self):
        """[(where, help)] for every command, option and argument, from the parser the command line uses."""
        got = []

        def grab(self_, args=None, namespace=None):
            got.append(self_)
            raise SystemExit(0)

        with mock.patch.object(argparse.ArgumentParser, 'parse_args', grab), self.assertRaises(SystemExit):
            factory.main(['doctor'])
        out = []

        def visit(parser, path):
            for act in parser._actions:
                if isinstance(act, argparse._HelpAction) or isinstance(act, argparse._VersionAction):
                    continue
                if isinstance(act, argparse._SubParsersAction):
                    said = {
                        sub.dest: sub.help for sub in act._choices_actions
                    }  # a command added with no help is not here
                    for name, sp in act.choices.items():
                        out.append((path + [name], said.get(name)))
                        visit(sp, path + [name])
                else:
                    out.append((path + [act.dest], act.help))

        visit(got[0], [])
        return out

    def test_no_command_option_or_argument_is_without_a_sentence(self):
        rows = self.walk()
        self.assertGreater(len(rows), 80)  # it really walked the whole parser
        bare = [' '.join(p) for p, h in rows if not (h or '').strip()]
        self.assertEqual(bare, [])

    def test_the_top_description_no_longer_says_the_runner_ends_at_a_persons_merge(self):
        import io
        from contextlib import redirect_stdout

        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            factory.main(['--help'])
        text = ' '.join(out.getvalue().split())
        self.assertIn("owner's approval", text)
        self.assertNotIn("person's merge", text)

    def test_the_map_help_names_every_map_command(self):
        import io
        from contextlib import redirect_stdout

        from codemap import cli

        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit):
            factory.main(['map', '--help'])
        text = ' '.join(out.getvalue().split())
        for name in cli.COMMANDS:
            self.assertIn(name, text)

    def test_no_help_names_a_setting_or_uses_a_word_the_owner_would_have_to_look_up(self):
        import re

        words = ('JSON', 'hash chain', 'halt', 'guard', 'monitor', 'tree mismatch', 'user-level', 'trailers')
        for path, text in self.walk():
            where = ' '.join(path)
            self.assertIsNone(re.search(r'\b[a-z]+_[a-z_]+\b', text or ''), where)  # a setting's own name
            for w in words:
                self.assertNotIn(w, text or '', where)
