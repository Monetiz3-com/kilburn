"""A pack change that adds a server lands only if the server starts, is ready and stops, through the merge job
and the real owner of the `servers` part (`reader.OWNERS`); the pack reader's check comes from it too."""

import unittest

import _paths  # noqa: F401

from test_pack import CHECK, TEAM, project

from sfk import pack


def recipe(start, ready='true'):
    return '{"start": "%s", "ready": "%s", "stop": "true", "limit_seconds": 3}' % (start, ready)


class AServerLandsOnlyWithItsProof(unittest.TestCase):
    def land(self, text):
        p = project()
        pr = p.pr('2.l', dict(TEAM, **{'.factory/packs/team/servers/db.json': text}))
        first = p.run()[0][0]
        if 'waiting for approvals' not in first:
            return first
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        p.gh.review(pr, 'the-owner', 'APPROVED', '')
        return p.run()[0][0]

    def test_a_server_that_does_not_start_is_refused_with_its_name_and_what_it_said(self):
        out = self.land(recipe('echo no port >&2; exit 3', 'false'))
        self.assertIn('pack proof: ', out)
        self.assertIn('The server db did not start (exit 3: no port)', out)
        self.assertNotIn('merged', out)

    def test_a_server_that_starts_lands(self):
        self.assertIn('merged: Task: 2.l', self.land(recipe('exec sleep 30')))

    def test_a_garbled_recipe_is_a_problem_of_the_pack_check(self):
        got = dict(TEAM, **{'.factory/packs/team/servers/db.json': '{"start": "true"}'})
        self.assertTrue(any('it needs a ready command' in x for x in pack.problems(got)))


if __name__ == '__main__':
    unittest.main()
