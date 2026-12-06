"""The typed yes that `origin` is the project's address is asked for every address, whatever the host, with the address
in full; a plain warning when it is not a GitHub address; the confirmed address is kept beside the owner's key."""

import json
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import chatside, older
from test_chat_words_in_setup import Setup, second_tools_guard_shown

from helpers import sh
from sfk.common import FactoryError

ADDRESSES = (
    'https://evil.example.com/acme/widgets.git',
    'https://github.com.evil.com/acme/widgets.git',
    'ssh://git.example.org:2222/acme/widgets.git',
    '/srv/git/widgets.git',
)


class TheRemoteIsAskedForEveryAddress(Setup):
    def setUp(self):
        second_tools_guard_shown(self)  # this test is about something else than the arrangement of tools
        super().setUp()
        real = _paths.real_same_repository()
        real.__enter__()
        self.addCleanup(real.__exit__, None, None, None)

    def remote(self, url):
        sh('git', 'remote', 'set-url', 'origin', url, cwd=self.root)

    def question(self):
        return [q for q in self.asked if 'the address you mean' in q or 'the repository you mean' in q]

    def test_every_address_that_is_not_github_is_asked_with_the_plain_warning_and_the_address_in_full(self):
        for url in ADDRESSES:
            self.setUp()
            _paths.real_same_repository().__enter__()
            self.remote(url)
            self.by_hand([('the address you mean', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
            asked = self.question()
            self.assertEqual(len(asked), 1, (url, self.asked))
            self.assertIn('This is not a GitHub address', asked[0], url)
            self.assertIn('on GitHub only', asked[0], url)
            self.assertIn(older.shown(url), asked[0], url)  # in full, as it is (a login before an @ is never printed)
            self.assertIn('wrote .factory/config.json', self.said(), url)

    def test_a_no_for_any_of_them_stops_and_writes_nothing(self):
        for url in ADDRESSES:
            self.setUp()
            _paths.real_same_repository().__enter__()
            self.remote(url)
            with self.assertRaises(FactoryError, msg=url):
                self.by_hand([('the address you mean', 'n'), ('Write it', 'y')])
            self.assertFalse((self.root / '.factory').exists(), url)

    def test_a_github_address_keeps_the_question_that_names_the_repository(self):
        self.remote('https://github.com/acme/widgets.git')
        self.by_hand([('the repository you mean', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(len(self.question()), 1)
        self.assertNotIn('not a GitHub address', self.question()[0])

    def test_the_owner_types_y_or_n_and_no_repository_name(self):
        self.remote(ADDRESSES[0])
        self.by_hand([('the address you mean', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertNotIn('type the name', ' '.join(self.question()).lower())

    def test_the_confirmed_address_is_kept_beside_the_owners_key(self):
        self.remote(ADDRESSES[0])
        with mock.patch('sys.stdin', mock.Mock(isatty=lambda: True)):
            self.by_hand([('the address you mean', 'y'), ('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        file, top, _ = older.anchor(self.root)
        self.assertEqual(Path(file).name, 'origins.json')
        self.assertIn(ADDRESSES[0], json.loads(Path(file).read_text())[top]['shown'])
        self.assertEqual(older.address_problem(self.root), '')

    def test_the_question_is_removed_and_a_test_notices(self):
        self.remote(ADDRESSES[0])
        with mock.patch.object(chatside, 'same_repository', lambda a, root, repo: None):
            self.by_hand([('When a change', 'no'), ('Write it', 'y'), ('Send the', 'n')])
        self.assertEqual(self.question(), [])  # without the question nobody is asked: the tests above fail then
