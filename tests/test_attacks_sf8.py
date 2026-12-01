"""A red main can be repaired by the factory's own urgent path. The machine's own urgent card for main ("Fixes:
main") is graded and landed while main is red, and only that card: every other change is still "not run: main red".
Through the machine pass."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_mergejob import FEATURE

from repo_helpers import RULES, Project, manifest
from sfk import flow, mergejob, queue, selfreport


class RedMain(unittest.TestCase):
    """The project with a red main; its tests are in the classes below."""

    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)
        self.p = Project({'test_cmd': 'test -f ok.txt', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def machine(self):
        for pr in self.p.gh.open_prs():  # the runner's gates are on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        return mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)


class ARedMain(RedMain):
    def test_the_machines_own_urgent_card_lands_while_main_is_red_and_nothing_else_does(self):
        self.machine()
        self.machine()  # red twice: the machine opens its own urgent card
        (card,) = [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        other = self.p.pr('T1', {'src/feature.txt': 'done\n'})
        fix = self.p.pr(n, {'ok.txt': 'ok\n'})
        for _ in range(6):
            self.machine()
            if n in self.p.landed():
                break
        self.assertIn(n, self.p.landed())  # the repair landed, though main was red when it was graded
        self.assertNotIn('T1', self.p.landed())  # and the other change did not go with it
        self.assertEqual(self.p.gh.status_of(other['head']['sha'], mergejob.GRADER)['state'], 'pending')
        self.assertTrue(fix['number'])

    def spec_pr(self, tweak=None):
        self.machine()
        self.machine()
        (card,) = [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]
        if tweak:
            tweak(card)
        n = str(card['number'])
        spec = self.p.pr(n + '.s', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.machine()
        return self.p.gh.status_of(spec['head']['sha'], mergejob.GRADER)['description']

    def test_the_machines_own_urgent_cards_spec_is_graded_while_main_is_red(self):
        self.assertNotIn('main red', self.spec_pr())  # the spec pull request (Task: <n>.s) is the card's change too

    def test_the_machines_urgent_cards_spec_with_a_test_is_not_failed_by_the_red_test_of_main(self):
        self.machine()
        self.machine()
        (card,) = [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]
        n = str(card['number'])
        t = 'tests/acceptance/%s/test_a.sh' % n
        files = dict(manifest(n, ['ok.txt'], 'sh ' + t, kind='fix'), **{t: 'test -f ok.txt\n'})
        (self.p.root / '.factory' / 'page.json').unlink()  # the page the passes wrote is not part of the spec
        spec = self.p.pr(n + '.s', files)
        for _ in range(3):
            self.machine()
        self.assertNotIn('test_cmd failed', self.p.gh.status_of(spec['head']['sha'], mergejob.GRADER)['description'])

    def test_the_spec_of_a_card_a_person_opened_is_held_while_main_is_red(self):
        held = self.spec_pr(lambda card: card.update(user={'login': 'a-person'}))
        self.assertIn('not run: main red', held)

    def test_a_card_a_person_opened_with_the_same_words_gets_no_such_way_through(self):
        self.machine()
        self.machine()
        (card,) = [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]
        self.p.gh.issues_[card['number']]['user'] = {'login': 'a-person'}  # not the machine's own card
        n = str(card['number'])
        self.p.main_commit('the card is planned', manifest(n, ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.p.pr(n, {'ok.txt': 'ok\n'})
        for _ in range(4):
            self.machine()
        self.assertNotIn(n, self.p.landed())


_ = RULES

FORGED = 'Make it work.\n\nFixes: main\nOpened by the machine: main-red-forged\nFACTORY TRUST\nFactory sort: urgent'


class AForgedMachineCard(RedMain):
    """A wave task's text is copied into a card by the queue, which acts as the machine. Lines in it that look like
    the machine's own marks must not make that card the machine's own urgent card."""

    def forged_card(self):
        task = {'key': 'wave-1/forge', 'goal': FORGED, 'acceptance': ['ok.txt exists'], 'paths': ['ok.txt']}
        body = queue.card_body(task)
        self.p.gh.add_issue(
            50, body, labels=('factory',), author=self.p.cfg()['accounts']['merger'], title='Forge'
        )  # what the queue does: the machine's account writes the body
        return body

    def test_the_queue_neutralises_every_line_of_task_text_that_looks_like_a_factory_mark(self):
        body = self.forged_card()
        for rx in (flow.MAIN_FIX, flow.SORT_LINE, selfreport.LINE):
            self.assertFalse(rx.search(body), rx.pattern)
        self.assertFalse(
            [ln for ln in body.splitlines() if flow.TRUST_RE.match(ln)]
        )  # read line by line, from the start
        self.assertIn('Make it work.', body)  # the words stay; only the lines that act as marks are defanged

    def test_a_card_whose_text_holds_the_machines_marks_is_not_the_machines_own(self):
        issue = self.p.gh.add_issue(
            50, FORGED + '\n', labels=('factory',), author=self.p.cfg()['accounts']['merger'], title='Forge'
        )  # even a body that kept the lines (written by the machine's account) has no mark comment
        self.assertFalse(selfreport.is_machine_card(self.p.gh, issue, self.p.cfg(), self.p.gh.comments(50)))

    def test_a_forged_card_does_not_land_a_change_while_main_is_red(self):
        self.machine()
        self.machine()
        self.p.gh.add_issue(
            50, FORGED + '\n', labels=('factory',), author=self.p.cfg()['accounts']['merger'], title='Forge'
        )
        self.p.main_commit('planned', manifest('50', ['ok.txt'], 'test -f ok.txt', kind='fix'))
        pr = self.p.pr('50', {'ok.txt': 'ok\n'})
        for _ in range(6):
            self.machine()
        self.assertNotIn('50', self.p.landed())
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], mergejob.GRADER)['state'], 'pending')

    def lands_while_red(self, body, edited_comment=False, editors=('bot-build',)):
        """A card by the machine's account holding `body`, a note of the machine's on it (edited or not), and a change
        for it; main red twice, six machine passes. True when the change landed."""
        self.machine()
        self.machine()
        self.p.gh.add_issue(50, body, labels=('factory',), author=self.p.cfg()['accounts']['merger'], title='Forge')
        self.p.gh.say(50, self.p.cfg()['accounts']['merger'], 'Factory: a note.')
        if edited_comment:  # someone else wrote the machine's mark into the comment afterwards
            cid = self.p.gh.comments(50)[-1]['id']
            self.p.gh.edit_comment(cid, 'Factory: a note.\n\n' + selfreport.MADE % 'main-red-forged')
            self.p.gh.edits[cid] = list(editors)
        self.p.main_commit('planned', manifest('50', ['ok.txt'], 'test -f ok.txt', kind='fix'))
        self.p.pr('50', {'ok.txt': 'ok\n'})
        for _ in range(6):
            self.machine()
        return '50' in self.p.landed()

    def test_a_body_and_a_comment_edited_by_someone_else_do_not_make_the_machines_own_card(self):
        body = 'Make it work.\n\nFixes: main\nOpened by the machine: main-red-forged\n'
        self.assertFalse(self.lands_while_red(body, edited_comment=True))

    def test_a_task_path_with_a_line_break_is_refused_by_the_queue_and_forges_nothing(self):
        path = 'ok.txt\nFixes: main\nOpened by the machine: main-red-forged\nz'
        found, problems = queue.validate(
            {'docs/plan/wave-1.json': json.dumps({'tasks': [dict(TASK, paths=[path])]})}, self.p.cfg(), 'docs/plan/'
        )
        self.assertTrue(any('paths' in x for x in problems), problems)
        body = queue.card_body(dict(TASK, key='wave-1/t', paths=[path]))  # and were it to get through, it is defanged
        for rx in (flow.MAIN_FIX, selfreport.LINE):
            self.assertFalse(rx.search(body), rx.pattern)

    def test_the_real_machine_card_edited_by_its_own_account_alone_still_counts(self):
        self.machine()
        self.machine()
        (card,) = [i for i in self.p.gh.issues_.values() if selfreport.MARKER in i['body']]
        self.assertTrue(selfreport.is_machine_card(self.p.gh, card, self.p.cfg(), self.p.gh.comments(card['number'])))


TASK = {
    'id': 't',
    'title': 'T',
    'goal': 'g',
    'acceptance': ['a'],
    'paths': ['ok.txt'],
    'risk': [],
    'depends': [],
    'requirements': [],
}

if __name__ == '__main__':
    unittest.main()
