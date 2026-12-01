"""A pack's profile file whose JSON is not an object (a list, a string, a number) is named by the pack check, in words,
and nothing crashes: the listing of the commands a profile would have the kit run has nothing to list for it. Through
`pack.problems`, on a pack that holds such a file. Nothing here runs in a real account."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from teampack import profilecheck

from sfk import pack

PACK = {'.factory/packs/acme/pack.json': json.dumps({'name': 'acme', 'summary': 'x', 'applies_to': ['**']})}


def files(text):
    return dict(PACK, **{'.factory/packs/acme/profiles/acme-list.json': text})


class AProfileThatIsNotAnObject(unittest.TestCase):
    def test_the_owner_is_told_it_is_not_an_object_for_each_kind_of_json_and_nothing_crashes(self):
        for text in ('[]', '[1, 2]', '"gradle"', '7', 'null', 'true'):
            with self.subTest(text):
                said = ' | '.join(pack.problems(files(text)))
                self.assertIn('profile acme-list must be an object with its settings as an object', said)

    def test_the_listing_of_commands_has_nothing_for_it_and_still_lists_the_others(self):
        good = json.dumps({'settings': {'acceptance_test_cmd': 'mine {path}'}, 'all_cmd': 'mine all'})
        got = {
            'acme/profiles/acme-list.json': '[]',
            'acme/profiles/acme-ok.json': good,
        }
        listed = [what for what, _ in profilecheck.pack_commands(got)]
        self.assertEqual(listed, ['acme/acme-ok: one test', 'acme/acme-ok: all tests'])


if __name__ == '__main__':
    unittest.main()
