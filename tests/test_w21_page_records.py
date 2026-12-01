"""The page says what is true now: nothing is said to have never landed after something landed, a red gate recorded at
adoption is not said once main passes, and a page that is too long loses its card list and then rows of its lists, each
list keeping its heading and at least one whole row, instead of being cut off where the characters end. Through
`page.compute`, the page the owner reads."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from reporting import pagerender
from test_mergejob import FEATURE, Project
from test_page import land

from sfk import mergejob, page

FOUND = {'landed': [], 'gate': {'runs': [{'ok': False, 'seconds': 1.0, 'tail': 'boom'}] * 2, 'unstable': False}}


class Page(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()

    def project(self, found=None, **cfg):
        p = Project(
            dict({'page_issue': 7, 'test_cmd': 'true'}, **cfg),
            files=dict(FEATURE, **{adopt.AS_IS: json.dumps(found or FOUND)}),
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p

    def body(self, p, **kw):
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True}, **kw)[0]


class NothingHasLanded(Page):
    NOTHING = 'Nothing has landed through the factory yet'

    def test_the_line_is_said_before_the_first_landing_and_not_after_it(self):
        p = self.project()
        self.assertIn(self.NOTHING, self.body(p))
        land(p.root, '7')  # a card landed through the factory; the as-is file on main still says it had none
        self.assertNotIn(self.NOTHING, self.body(p))


class AGateRedAtAdoption(Page):
    RED = 'fail on main as it is'

    def test_it_is_said_while_main_has_no_newer_word_and_not_once_main_passes(self):
        p = self.project(test_cmd='false')  # main's own test fails: the machine records a failure
        self.assertIn(self.RED, self.body(p))
        p = self.project(test_cmd='true')  # the machine records that main passes
        self.assertNotIn(self.RED, self.body(p))


class ALongPage(Page):
    def notes(self, n):
        return [
            'Pull request #%d holds a thing that looks like a secret, in a file named %s' % (i, 'x' * 300)
            for i in range(n)
        ]

    def test_a_page_that_is_too_long_keeps_every_list_and_cuts_no_sentence_in_the_middle(self):
        body = self.body(self.project(found={'landed': ['1']}), notes=self.notes(12))
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertNotIn('(cut at', body)
        self.assertIn('## Roadblocks', body)
        self.assertRegex(body, r'- and \d+ more')
        self.assertIn('## Waiting for the owner', body)

    @mock.patch.object(pagerender, 'POST_LIMIT', 3500)
    def test_the_lists_give_way_evenly_and_each_keeps_a_row(self):
        body = pagerender.render(
            'a' * 12,
            [],
            1,
            2,
            'tasks',
            ['A roadblock %d. %s' % (i, 'y' * 380) for i in range(12)],
            [],
            0,
            [],
            first=['Look at item %d. %s' % (i, 'z' * 380) for i in range(12)],
            others=[],
        )
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertNotIn('(cut at', body)
        for head in ('## Look at this first', '## Roadblocks'):
            part = body.split(head)[1].split('\n## ')[0]
            self.assertGreaterEqual(part.count('\n- '), 1, head)

    @mock.patch.object(pagerender, 'POST_LIMIT', 3500)
    def test_the_owners_list_keeps_its_rows_while_the_roadblocks_and_the_look_first_list_give_way(self):
        items = [
            {'item': 'plan/%d' % i, 'title': 'Plan %d' % i, 'sentence': 'Approve it. ' + 'w' * 150} for i in range(12)
        ]
        body = pagerender.render(
            'a' * 12,
            [],
            1,
            2,
            'tasks',
            ['A roadblock %d. %s' % (i, 'y' * 380) for i in range(12)],
            [],
            0,
            [],
            first=['Look at item %d. %s' % (i, 'z' * 380) for i in range(12)],
            others=items,
        )
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertNotIn('(cut at', body)
        owner = body.split('## Waiting for the owner')[1].split('\n## ')[0]
        self.assertEqual(owner.count('Approve it.'), 12)  # every row, none given up and none left to "and 4 more"
        for head in ('## Look at this first', '## Roadblocks'):
            part = body.split(head)[1].split('\n## ')[0]
            self.assertLess(part.count('\n- ') - 1, 8, head)  # these gave way
            self.assertGreaterEqual(part.count('\n- '), 2, head)  # a row and the line that says how many are left


if __name__ == '__main__':
    unittest.main()
