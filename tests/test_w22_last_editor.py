"""Who edited a comment last, read from GitHub's list of edits (the real reader, with GitHub's answers made up): from
both ends of the list, so that neither its order nor its length matters."""

import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import github


class LastEditor(unittest.TestCase):
    def answer(self, first, last, node='C_1'):
        gh = github.GitHub.__new__(github.GitHub)
        gh.r = lambda path: path
        reply = {'a': {'nodes': first}, 'b': {'nodes': last}}
        with mock.patch.object(gh, 'api', return_value={'node_id': node}):
            with mock.patch.object(gh, 'graphql', return_value={'node': reply}):
                return gh.comment_last_editor(5)

    def edit(self, who, at):
        return {'createdAt': at, 'editor': {'login': who}}

    def test_the_later_of_the_two_ends_wins_whichever_way_the_list_is_ordered(self):
        old, new = self.edit('the-machine', '2026-11-01T00:00:00Z'), self.edit('a-person', '2026-11-02T00:00:00Z')
        self.assertEqual(self.answer([new], [old]), 'a-person')  # newest first
        self.assertEqual(self.answer([old], [new]), 'a-person')  # oldest first

    def test_a_comment_nobody_edited_has_no_last_editor_and_an_edit_with_no_name_is_an_empty_one(self):
        self.assertIsNone(self.answer([], []))
        self.assertEqual(self.answer([{'createdAt': '2026-11-02T00:00:00Z', 'editor': None}], []), '')

    def test_a_comment_whose_node_cannot_be_read_has_an_editor_that_cannot_be_named(self):
        self.assertEqual(self.answer([], [], node=None), '')


if __name__ == '__main__':
    unittest.main()
