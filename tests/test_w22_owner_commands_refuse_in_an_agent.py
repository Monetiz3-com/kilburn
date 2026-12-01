"""One walk over the core's own list: every command the core names as the owner's is refused inside an agent's run by
the command line's entry, before any command (a package's or the core's) is asked; a form that only shows goes on.

The entry is `owner_only` in `factory.main`. The walk puts a stand-in where the commands are and fails if one is
reached, so a refusal made later by a command's own guard cannot stand in for the entry's: removing the entry's check
fails every row, and an owner-only command added to the list with no way to be asked here fails with what to add."""

import contextlib
import io
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from commandline import dispatch

from helpers import repo_with_origin
from sfk import hook

# the arguments a command needs to parse, where it needs any (each owner-only command is asked with these)
ARGS = {
    'approve-local': ['--item', 'x', '--version', '1', '--value', 'approved'],
    'resume': [],
    'release-card': ['1'],
    'cutover': [],
    'merge-job': ['--clear'],
    'choose': ['where', 'this-computer'],
    'setup': [],
    'takeover': [],
    'pause': [],
    'first': ['3'],
    'other': ['3'],
    'halt': [],
    'handover': ['write', 'x'],
    'comeback': ['--tasks', '3'],
    'drill': [],
    'adopt': [],
    'names': ['--yes', 'abc'],
}
SHOWING_FORMS = {
    'model': [[]],
    'pace': [[], ['show']],
    'map': [[], ['show'], ['find', 'x']],
    'oldplan': [['look']],
}  # what the core's table lets through, as typed


class Reached(AssertionError):
    pass


def main(root, argv, agent):
    out, err = io.StringIO(), io.StringIO()
    env = {'FACTORY_AGENT_RUN': '1'} if agent else {}
    old = os.getcwd()
    os.chdir(root)

    def reached(*a, **k):
        raise Reached('a command was asked: the entry did not refuse it')

    try:
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            with mock.patch.object(dispatch, 'early', reached), mock.patch.object(dispatch, 'run', reached):
                code = factory.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


class TheEntryRefusesTheOwnersCommands(unittest.TestCase):
    def setUp(self):
        _, self.root = repo_with_origin()

    def test_the_guards_list_is_the_owners_commands_and_no_name_may_be_taken_off_it_unseen(self):
        # written out here, not read from the list: a name removed from the list fails this, and the walk below
        # (which loops over the list itself) would drop it silently
        expected = {
            'approve-local', 'resume', 'release-card', 'cutover', 'merge-job', 'choose', 'setup', 'takeover',
            'handover', 'comeback', 'names', 'drill', 'adopt', 'pause', 'first', 'other', 'halt',
        }  # fmt: skip
        self.assertEqual(set(hook.OWNER_ONLY), expected)

    def test_every_owner_only_command_is_refused_inside_an_agent_before_any_command_is_asked(self):
        missing = [n for n in hook.OWNER_ONLY if n not in ARGS]
        self.assertEqual(missing, [], 'an owner-only command with no arguments to ask it with here: add it to ARGS')
        for name in hook.OWNER_ONLY:
            with self.subTest(command=name):
                code, out, err = main(self.root, [name] + ARGS[name], agent=True)
                self.assertEqual(code, 1, (name, out, err))
                self.assertIn("This is the owner's command (%s)" % name, err)

    def test_the_same_commands_are_not_refused_by_the_entry_outside_an_agent(self):
        for name in hook.OWNER_ONLY:
            with self.subTest(command=name), self.assertRaises(Reached):
                main(self.root, [name] + ARGS[name], agent=False)

    def test_a_command_that_is_the_owners_unless_it_only_shows_is_refused_by_its_other_words_and_passes_a_show(self):
        for name, shows in SHOWING_FORMS.items():
            for words in shows:
                with self.subTest(command=name, words=words), self.assertRaises(Reached):
                    main(self.root, [name] + words, agent=True)  # the entry lets a show through
        for argv in (
            ['model', 'probe'],
            ['model', 'set', 'builder', 'quick'],
            ['pace', 'faster'],
            ['pace', '5'],
            ['map', 'ask', 'x'],
        ):
            with self.subTest(argv=argv):
                code, out, err = main(self.root, argv, agent=True)
                self.assertEqual(code, 1, (argv, out, err))
                self.assertIn("This is the owner's command (%s)" % argv[0], err)

    def test_every_command_the_table_lets_show_is_in_the_walk(self):
        self.assertEqual(sorted(hook.SHOWING), sorted(SHOWING_FORMS))


if __name__ == '__main__':
    unittest.main()
