"""The owner's commands on a project with no page buttons (18, 55), each through the command line
and the page a machine pass wrote."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
import test_w13_page

from sfk import mergejob


class NoButtons(unittest.TestCase):
    """A practice project with records and no approve address: the owner decides with `approve-local`."""

    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        self.site = Path(tempfile.mkdtemp()) / 'site'
        self.store = self.site.parent / 'records'
        self.p, self.pr = test_w13_page.waiting_card(
            {
                'approval_source': 'records',
                'approval_store': str(self.store),
                'mode': 'practice',
                'page_dir': str(self.site),
            }
        )

    def page(self, state=None):
        if state:  # the runner's own account writes the card's state, as the real runner does
            runner = copy.copy(self.p.gh)
            runner.me = 'runner-person'
            runner.comment(1, 'Factory state\n<!-- factory-state %s -->' % json.dumps(state))
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        return json.loads((self.site / 'page.json').read_text())['waiting'][0]

    def approve(self, item, version, value='approve'):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.p.root)}),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = factory.main(['approve-local', '--item', item, '--version', version, '--value', value])
        return code, out.getvalue() + err.getvalue()

    def records(self):
        return [json.loads(f.read_text()) for f in self.store.rglob('*.json')] if self.store.exists() else []

    def test_a_mistyped_version_is_refused_and_names_the_right_one(self):
        item = self.page()
        code, said = self.approve(item['item'], item['version'][:-1] + 'x')
        self.assertEqual(code, 1, said)
        self.assertIn(item['version'], said)  # the version the page waits on, so the owner can copy it
        self.assertIn('Nothing was written', said)
        self.assertEqual(self.records(), [])

    def test_the_start_of_the_version_is_enough_and_the_record_carries_the_whole(self):
        item = self.page()
        code, said = self.approve(item['item'], item['version'][:12])
        self.assertEqual(code, 0, said)
        self.assertEqual([r['version'] for r in self.records()], [item['version']])

    def test_a_prefix_shorter_than_twelve_characters_is_refused(self):
        item = self.page()
        code, said = self.approve(item['item'], item['version'][:8])
        self.assertEqual(code, 1, said)
        self.assertEqual(self.records(), [])

    def test_with_no_page_written_yet_nothing_is_written(self):
        out = self.approve('card/1', 'f' * 40)
        self.assertEqual(out[0], 1, out[1])
        self.assertEqual(self.records(), [])

    def test_an_item_the_page_does_not_wait_for_is_refused(self):
        self.page()
        code, said = self.approve('card/99', 'f' * 12)
        self.assertEqual(code, 1, said)
        self.assertIn('waits for nothing under card/99', said)
        self.assertEqual(self.records(), [])

    def test_the_page_issue_carries_the_command_beside_the_waiting_item_with_the_whole_version(self):
        item = self.page()
        body = self.p.gh.issues_[7]['body']
        self.assertIn('approve-local --item %s --version %s --value approve' % (item['item'], item['version']), body)

    def test_with_buttons_the_issue_prints_no_command(self):
        site = Path(tempfile.mkdtemp()) / 'site'
        p, _ = test_w13_page.waiting_card(
            {'approve_url': 'https://approve.example.org/press', 'mode': 'practice', 'page_dir': str(site)}
        )
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.assertNotIn('approve-local', p.gh.issues_[7]['body'])

    def test_a_parked_card_prints_its_choices_and_the_command_is_not_cut(self):
        item = self.page({'parked': 'build', 'parked_from': 'build', 'parked_why': 'attempts'})
        self.assertEqual(item['values'], ['drop', 'simpler', 'more'])
        text = item['sentence']
        self.assertIn('--value VALUE`, VALUE being one of drop, simpler, more', text)  # not one value to copy as it is
        self.assertNotIn('--value drop`', text)
        self.assertIn('--version %s' % item['version'], text)  # whole, before the long list of choices
        self.assertLess(text.index('--version'), text.index('Choose:'))


class FindingsPrintTheCommand(unittest.TestCase):
    """35: the secret finding, like every other item, says the command to run where the page has no buttons."""

    def test_a_finding_and_a_merge_without_approval_print_the_command_not_only_its_name(self):
        from adoption import adopt
        from test_mergejob import FEATURE, Project

        from sfk import page

        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        p = Project({'page_issue': 7, 'test_cmd': 'true'}, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        found = {'main@abc': {'where': 'in what landed on main (abc)', 'landed': True}}
        merged = [('T1', {'number': 5, 'head': {'sha': 'a' * 40}}, 'a-person', False)]
        with (
            mock.patch.object(adopt, 'findings', return_value=found),
            mock.patch.object(adopt, 'merged_without_approval', return_value=merged),
        ):
            data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})[1]
        said = {i['item']: i['sentence'] for i in data['waiting'] if i['item'].startswith(('finding/', 'merged/'))}
        self.assertEqual(len(said), 2, said)
        for item, text in said.items():
            self.assertIn('approve-local --item %s --version' % item, text)
            self.assertIn('--value handled`', text)


class ReleaseCardNeedsNoPage(unittest.TestCase):
    """56: `release-card` answers a card only where there is no page; with a page it is answered on the page."""

    def run_it(self, config):
        root = Path(tempfile.mkdtemp())
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps(dict({'repo': 'acme/widgets'}, **config)))
        err = io.StringIO()
        with (
            mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
            contextlib.redirect_stderr(err),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            code = factory.main(['release-card', '1', '--choice', 'drop'])
        return code, err.getvalue()

    def test_with_a_page_it_is_refused_and_says_where_to_answer(self):
        code, said = self.run_it({'page_issue': 7})
        self.assertEqual(code, 1)
        self.assertIn('This project has a page, and a card is answered there', said)

    def test_without_a_page_it_goes_on_to_the_card(self):
        code, said = self.run_it({})
        self.assertNotIn('has a page', said)


if __name__ == '__main__':
    unittest.main()
