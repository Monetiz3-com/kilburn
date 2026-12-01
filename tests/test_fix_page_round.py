"""The page after a first week on a real project: what the owner must act on comes first and is never cut, a line to
type holds no invisible character, the page is true to the mode and to a plan that waits, and what stops every agent
from starting is the first thing on it (asked of the start rule itself)."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from reporting import health, pagerender, pagesays
from test_mergejob import FEATURE, Project

from sfk import approvals, flow, leaks, mergejob, page, runner, sandbox, surfacerules

FOUND = {'landed': [], 'gate': {'runs': [{'ok': False, 'seconds': 1.0, 'tail': 'boom'}] * 2, 'unstable': False}}
LINE = 'Run `factory approve-local --item finding/main@abc123def --version found:main@abc123def --value handled`.'


def render(**kw):
    base = dict(roadblocks=[], fresh=[], product=0, asks=[])
    return pagerender.render(kw.pop('main', 'a' * 12), kw.pop('rows', []), 1, 2, 'tasks', **dict(base, **kw))


class ThePageIsLongAndNothingTheOwnerActsOnIsCut(unittest.TestCase):
    ITEMS = [
        {'item': 'plan/%d' % i, 'title': 'Plan %d' % i, 'sentence': 'Approve it with `factory approve-local %d`.' % i}
        for i in range(30)
    ]

    def test_every_row_that_waits_for_the_owner_is_there_with_its_line_to_type_beside_five_standing_notes(self):
        standing = [
            {'item': 'settings/deploy-answer', 'who': 'olive', 'at': '2030-01-0%dT09:00:00Z' % (i + 1)}
            for i in range(5)
        ]
        body = render(others=self.ITEMS, standing=standing)
        for i in range(30):
            self.assertIn('factory approve-local %d' % i, body)
        self.assertNotIn('- and', body.split('## Waiting for the owner')[1].split('\n## ')[0])
        self.assertNotIn('(cut at', body)

    def test_the_limit_is_what_github_holds_and_not_a_screen(self):
        self.assertGreater(pagerender.POST_LIMIT, 20000)
        self.assertLess(pagerender.POST_LIMIT, 65536)

    def test_a_page_that_is_cut_says_where_the_rest_is(self):
        with mock.patch.object(pagerender, 'POST_LIMIT', 800):
            body = render(others=self.ITEMS)
        self.assertIn('`factory status` lists every card that waits for you', body)


class Real(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()

    def project(self, **cfg):
        p = Project(
            dict({'page_issue': 7, 'test_cmd': 'true'}, **cfg),
            files=dict(FEATURE, **{adopt.AS_IS: json.dumps(FOUND)}),
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        return p

    def body(self, p, **kw):
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        return page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True}, **kw)[0]


class ALineToTypeIsPlainText(unittest.TestCase):
    def test_a_finding_item_keeps_its_at_sign_plain_and_a_mention_is_still_broken(self):
        said = leaks.safe('finding/main@abc123 and @bob', 200)
        self.assertIn('finding/main@abc123', said)
        self.assertNotIn('@bob', said)  # a mention names no one
        self.assertIn('@​bob', said)

    def test_every_command_line_on_the_page_is_plain_ascii_and_is_the_name_the_store_waits_for(self):
        items = [{'item': 'finding/main@abc123def', 'title': 'A secret', 'sentence': LINE}]
        body = render(others=items)
        typed = [x for x in body.splitlines() if 'approve-local' in x]
        self.assertTrue(typed)
        for line in typed:
            self.assertTrue(line.isascii(), repr(line))
        got = LINE.split('--item ')[1].split(' ')[0]
        self.assertIn('--item %s ' % got, body.replace('\\', ''))  # what is pasted back names the very item
        self.assertEqual(approvals.item('finding', 'main@abc123def'), got)


class TheModeAndThePlanAreTrue(Real):
    def test_a_project_set_for_real_work_on_this_computer_is_not_called_practice_mode(self):
        body = self.body(self.project(mode='real'))
        self.assertNotIn('Practice mode', body)
        self.assertIn('by your own recorded choice they run on this computer', body)
        self.assertIn('Practice mode', self.body(self.project(mode='practice')))  # and a practice project still is

    def test_the_plan_is_not_called_unwritten_while_its_change_waits_for_the_owner(self):
        blank = 'The plan is not written yet: it is still the blank form'
        row = {'n': 5, 'title': 'The plan', 'stage': 'human', 'owner': True, 'blocker': 'waits', 'risky': False}
        waiting_plan = dict(row, screen=[('What changes', ['a thing'])], plan_items=[{'sentence': 'Approve it.'}])
        self.assertIn(blank, render(unwritten=blank))
        self.assertNotIn(blank, render(rows=[waiting_plan], unwritten=blank))


class WhatStopsEveryAgentIsFirst(Real):
    def first_line(self, body):
        return body.split('## Look at this first\n- ')[1].split('\n')[0]

    def test_an_unchosen_instruction_file_is_the_first_thing_on_the_page_and_the_tick_says_the_same(self):
        p = self.project()
        said = 'Old instruction files on main are not chosen over. Choose with `factory choose files`.'
        with mock.patch.object(surfacerules, 'stop', lambda *a, **k: said):
            body = self.body(p)
            tick = runner.tick(p.gh, p.cfg(), p.root, launch=lambda *a: (True, None))
        self.assertEqual(self.first_line(body).replace('\\', ''), 'No agent starts: ' + said)
        self.assertEqual(tick, ['no agent starts: ' + said])  # one rule, asked by both

    def test_a_missing_container_tool_is_the_first_thing_on_the_page(self):
        p = self.project(mode='real', sandbox={'runtime': 'docker'})
        with (
            mock.patch.object(sandbox, 'real_work_problem', lambda cfg: ''),
            mock.patch.object(sandbox, 'tool_problem', lambda cfg: ('is not running', '')),
            mock.patch.object(sandbox, 'on_this_computer', lambda cfg: False),
        ):
            body = self.body(p)
        self.assertTrue(self.first_line(body).startswith('No agent starts: The container tool (docker) is not running'))

    def test_with_nothing_stopping_no_such_block_is_on_the_page(self):
        self.assertNotIn('No agent starts', self.body(self.project()))


class StatusListsWhatWaitsForTheOwner(Real):
    def test_status_prints_every_waiting_item_with_what_to_type_even_when_the_page_is_cut(self):
        p = self.project()
        out = []
        item = {'item': 'finding/main@abc', 'title': 'A secret', 'sentence': LINE}
        with mock.patch.object(page, 'compute', lambda *a, **k: ('', {'waiting': [item], 'cards': []})):
            health.status(p.gh, p.cfg(), out.append, root=p.root)
        self.assertIn('Waiting for you:', out)
        self.assertTrue(any('A secret' in x and 'approve-local --item finding/main@abc123def' in x for x in out))


class WhatAnOwnerMustSeeFirstOnTheVeryLargeCopy(Real):
    def first(self, body):
        return body.split('## Look at this first\n')[1].split('\n\n')[0]

    def test_no_agent_fitting_the_disk_is_the_first_thing_on_the_page(self):
        from sfk import budget

        p = self.project()
        with mock.patch.object(budget, 'host', lambda cfg, root: {'memory_mb': 64000, 'cpus': 8, 'disk_mb': 10}):
            body = self.body(p)
        self.assertIn(
            'No agent starts: No agent fits on this computer (0 slots: disk for 0', self.first(body).replace('\\', '')
        )

    def test_a_risky_card_under_the_one_tool_arrangement_is_said_first_and_only_when_one_is_there(self):
        p = self.project()
        risky = {'n': 9, 'title': 't', 'stage': 'human', 'owner': True, 'blocker': 'x', 'risky': True}
        one = dict(p.cfg(), accounts=dict(p.cfg()['accounts'], reviewer2=''))
        with mock.patch.object(flow, 'two_families', lambda cfg: False):
            said = pagesays.risky_note(one, [risky])
            self.assertEqual(pagesays.risky_note(one, [dict(risky, risky=False)]), '')
        self.assertIn(
            said, [t for _, t in pagesays.first_items(p.gh, p.cfg(), p.root, None, risky=said)]
        )  # on the page
        self.assertIn('Under the one-tool arrangement every risky card is refused', said)
        self.assertEqual(
            pagesays.risky_note(dict(p.cfg(), accounts=dict(p.cfg()['accounts'], reviewer2='r2')), [risky]), ''
        )

    def test_an_item_for_the_owner_is_never_cut_short(self):
        long = 'Approve it. ' + 'word ' * 300 + 'and the line to type is factory approve-local --item x'
        body = render(others=[{'item': 'plan/1', 'title': 'Plan', 'sentence': long}])
        self.assertIn('and the line to type is factory approve-local --item x', body)
        self.assertNotIn('(cut short)', body)
        self.assertGreater(pagerender.SENTENCE_LIMIT, 1500)

    def test_the_accepted_gate_sentence_says_your_tests_for_one_gate_and_not_the_tests_of_tests(self):
        p = self.project(gates_unproven_ok=['tests'])
        said = ' '.join(adopt.gate_notes(p.gh, p.cfg(), p.root))
        self.assertIn('Set-up could not show that your tests catch a fault', said)
        self.assertNotIn('tests of tests', said)
        many = dict(
            p.cfg(),
            gates=[{'name': 'a', 'paths': ['a/**'], 'cmd': 'true'}, {'name': 'b', 'paths': ['b/**'], 'cmd': 'true'}],
        )
        many['gates_unproven_ok'] = ['a']
        self.assertIn('the tests of the gates named a catch a fault', ' '.join(adopt.gate_notes(p.gh, many, p.root)))


if __name__ == '__main__':
    unittest.main()


class TheCutPageFitsInsideTheLimitWithItsNotice(unittest.TestCase):
    def items(self, n, word):
        return [
            {
                'item': 'plan/%d' % i,
                'title': 'Plan %d' % i,
                'sentence': 'Approve it with `factory approve-local %d`. %s' % (i, word),
            }
            for i in range(n)
        ]

    def test_seven_hundred_owner_rows_make_a_body_inside_the_limit_that_still_says_where_the_rest_is(self):
        for pad in range(0, 60):  # whatever the rows' lengths, where the last whole line falls
            body = render(
                others=self.items(700, 'Look at what the plan does to the billing part of the work.' + 'x' * pad)
            )
            self.assertLessEqual(len(body), pagerender.POST_LIMIT, pad)
            self.assertIn('`factory status` lists every card that waits for you', body)

    def test_the_same_with_text_of_many_bytes_a_character(self):
        body = render(others=self.items(700, 'Prüfen Sie den Plan für die Abrechnung, bitte: 計画を確認してください。'))
        self.assertLessEqual(len(body), pagerender.POST_LIMIT)
        self.assertLessEqual(len(body.encode('utf-8')), 65536 * 4)
        self.assertIn('(cut at %d characters' % pagerender.POST_LIMIT, body)
        self.assertEqual(body, body.encode('utf-8').decode('utf-8'))  # nothing split in the middle of a character
