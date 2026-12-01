"""The release note says what came into the inbox since the last release: through the real offer of a release to
production (the version that passed staging, ahead of production), with the in-memory GitHub."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from _paths import slow

import test_release
from inbox import store

from repo_helpers import git_
from sfk import release


def stamp(when):
    return when.strftime('%Y-%m-%dT%H:%M:%SZ')


@slow
class TheReleaseOfferSaysWhatCameIn(unittest.TestCase):
    setUp = test_release.Release.setUp
    main = test_release.Release.main
    land = test_release.Release.land
    prod = test_release.Release.prod
    stage = test_release.Release.stage
    verified = test_release.Release.verified
    promote = test_release.Release.promote

    def offered(self, second):
        return [i for i in release.offers(self.gh, self.cfg, self.root) if i['version'] == second]

    def test_the_offer_lists_what_came_in_since_production_was_made_and_says_where_each_went(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        released = datetime.fromtimestamp(int(git_(self.root, 'log', '-1', '--format=%ct', first)), timezone.utc)
        after, before = (
            store.write(self.gh, self.cfg, 'Add a CSV export.', 'a person'),
            store.write(self.gh, self.cfg, 'An older idea.', 'a person'),
        )
        self.gh.issues_[after]['created_at'] = stamp(released + timedelta(hours=5))  # came in after the release
        self.gh.issues_[before]['created_at'] = stamp(released - timedelta(hours=3))  # before it
        later = released + timedelta(hours=10)
        with mock.patch.object(store, 'now', lambda: later), mock.patch('sfk.common.now', lambda: later):
            sentence = self.offered(second)[0]['sentence']
        self.assertTrue(sentence.startswith('Promoting moves production to this version'), sentence)
        self.assertTrue(
            sentence.endswith(' Since the last release 1 thing came in: 1 is still waiting.'),
            sentence,
        )
        self.assertNotIn('An older idea', sentence)
        self.assertNotIn('CSV', sentence)  # what anyone wrote is never in the offer's sentence

    def test_a_release_with_nothing_new_in_the_inbox_says_nothing_of_it(self):
        self.promote(self.verified('1'))
        second = self.verified('2')
        self.assertNotIn('Since the last release', self.offered(second)[0]['sentence'])


if __name__ == '__main__':
    unittest.main()
