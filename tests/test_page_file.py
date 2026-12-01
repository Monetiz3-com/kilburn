"""factory page --out DIR: the page as one self-contained file, from the same facts, with exact versions only."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from reporting import pagerender
from test_page import CARD, PAGE, commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import page

V1, V2 = 'a' * 40, 'b' * 40
CLEAN = {'failing': [], 'ok': True}


def row(n, title='Export', owner=False, **kw):
    r = {'n': n, 'title': title, 'stage': 'build', 'owner': owner, 'blocker': ''}
    r.update(kw)
    return r


def data(rows=(), landed=(), release=None):
    waiting = page.waiting_items(list(rows))
    return {
        'main': 'c' * 40,
        'landed': sorted(landed),
        'cards': list(rows),
        'asks': [],
        'waiting': waiting,
        'release': release,
    }


class Pure(unittest.TestCase):
    def test_an_item_is_listed_for_the_owner_only_with_an_exact_version(self):
        rows = [
            row(
                1,
                owner=True,
                blocker='needs you',
                version=V1,
                values=['approve', 'hold'],
                sentence='Approving lands it.',
            ),
            row(2, owner=True, blocker='the card is not ready'),  # waits for a person, but names no version
            row(3, owner=False, version=V2, values=['approve']),  # not waiting for the owner
        ]
        got = page.waiting_items(rows)
        self.assertEqual([(x['item'], x['version']) for x in got], [('card/1', V1)])
        self.assertEqual(got[0]['values'], ['approve', 'hold'])

    def test_markup_in_a_title_is_shown_as_text(self):
        rows = [
            row(1, title='<script>alert(1)</script> & "q"', owner=True, version=V1, values=['approve'], sentence='s')
        ]
        html = pagerender.render_html(data(rows), {})
        self.assertNotIn('<script', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt; &amp; &quot;q&quot;', html)

    def test_the_same_facts_give_the_same_bytes(self):
        rows = [row(2, owner=True, version=V2, values=['approve', 'hold'], sentence='s'), row(1)]
        a = pagerender.render_html(data(rows, landed=['9']), {'approve_url': 'https://approve.example.org/x'})
        b = pagerender.render_html(
            data(list(reversed(rows)), landed=['9']), {'approve_url': 'https://approve.example.org/x'}
        )
        self.assertEqual(a, b)

    def test_it_needs_nothing_from_the_network(self):
        rows = [row(1, owner=True, version=V1, values=['approve'], sentence='s')]
        html = pagerender.render_html(data(rows), {})
        for bad in ('http://', 'https://', '<script', '<link', '<img', '@import', 'url('):
            self.assertNotIn(bad, html)

    def test_a_button_posts_to_the_address_in_config_with_the_item_the_version_and_the_value(self):
        rows = [row(1, owner=True, version=V1, values=['approve', 'hold'], sentence='s')]
        html = pagerender.render_html(data(rows), {'approve_url': 'https://approve.example.org/x'})
        self.assertEqual(html.count('<form method="post" action="https://approve.example.org/x">'), 2)
        for needle in ('name="item" value="card/1"', 'name="version" value="%s"' % V1, 'name="value" value="hold"'):
            self.assertIn(needle, html)

    def test_an_item_can_name_its_button_in_its_own_words(self):
        rows = [row(1, owner=True, version=V1, values=['hold'], labels={'hold': 'Take my approval back'}, sentence='s')]
        html = pagerender.render_html(data(rows), {'approve_url': 'https://approve.example.org/x'})
        self.assertIn('>Take my approval back</button>', html)
        self.assertNotIn('>Hold</button>', html)

    def test_with_no_address_the_page_says_where_to_approve(self):
        rows = [row(1, owner=True, version=V1, values=['approve'], sentence='s')]
        html = pagerender.render_html(data(rows), {})
        self.assertNotIn('<form', html)
        self.assertIn('Nothing here can be pressed', html)

    def test_the_sections_come_in_the_agreed_order(self):
        rows = [
            row(1, owner=True, version=V1, values=['approve'], sentence='s'),
            row(2, stage='build', holder='the loop'),
            row(3, stage='gate', wait='waiting for the network', blocker='x'),
        ]
        html = pagerender.render_html(data(rows, landed=['7'], release={'main': 'd' * 40, 'state': 'verified'}), {})
        order = [
            html.index('<h2>%s</h2>' % h)
            for h in ('Waiting for you', 'In progress', 'Waiting', 'Landed', 'Last release')
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn('verified', html)

    def test_an_unsafe_address_is_not_used_as_a_form_target(self):
        rows = [row(1, owner=True, version=V1, values=['approve'], sentence='s')]
        html = pagerender.render_html(data(rows), {'approve_url': 'javascript:alert(1)'})
        self.assertNotIn('<form', html)


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Factory page')
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        self.out = Path(tempfile.mkdtemp()) / 'site'
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)

    def write(self):
        return pagerender.write_files(self.root, self.cfg, self.gh, self.out, readings=CLEAN)

    def test_two_runs_on_the_same_facts_write_the_same_bytes_and_the_second_writes_nothing(self):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/done'), title='Done one')
        self.gh.issues_[1]['state'] = 'closed'
        land(self.root, '1')
        self.gh.add_issue(2, 'no sections', labels=('factory',), title='Not ready')
        self.assertEqual(self.write(), ['page.json', 'index.html'])
        first = {n: (self.out / n).read_bytes() for n in ('page.json', 'index.html')}
        marks = {n: (self.out / n).stat().st_mtime_ns for n in first}
        self.assertEqual(self.write(), [])
        self.assertEqual({n: (self.out / n).read_bytes() for n in first}, first)
        self.assertEqual({n: (self.out / n).stat().st_mtime_ns for n in first}, marks)

    def test_a_card_that_waits_for_a_person_without_a_version_is_not_offered_for_approval(self):
        self.gh.add_issue(2, 'no sections', labels=('factory',), title='Not ready')
        self.write()
        pj = json.loads((self.out / 'page.json').read_text())
        self.assertEqual(pj['waiting'], [])
        self.assertIn('Not ready', (self.out / 'index.html').read_text())
        self.assertIn('release', pj)

    def test_a_card_title_with_markup_is_escaped_in_the_written_file(self):
        self.gh.add_issue(2, 'no sections', labels=('factory',), title='<b onload=x>Boo</b>')
        self.write()
        html = (self.out / 'index.html').read_text()
        self.assertNotIn('<b onload', html)
        self.assertIn('&lt;b onload=x&gt;Boo&lt;/b&gt;', html)

    def park(self, n, state, title='Parked card', who=None, labels=('factory', 'stage/human')):
        from sfk import runner

        self.gh.add_issue(n, CARD, labels=labels, title=title)
        self.gh.say(n, who or self.gh.me, runner.state_body(state))

    def items(self):
        _, data = page.compute(self.root, self.cfg, self.gh, CLEAN)
        return data, {i['item']: i for i in data['waiting']}

    def test_a_card_that_stays_parked_is_offered_on_every_later_pass_by_its_state(self):
        base = {'parked': 'build', 'parked_from': 'build', 'fails': 4, 'other_build': True, 'recut_used': True}
        self.park(1, base)
        data, got = self.items()
        self.assertEqual(got['card/1']['values'], ['drop', 'simpler', 'more'])
        self.assertTrue(got['card/1']['version'].startswith('state:'))
        self.assertEqual(
            self.items()[1]['card/1']['version'], got['card/1']['version']
        )  # the same state, the same version
        self.assertIn('allow more effort', got['card/1']['sentence'])

    def test_the_choices_offered_are_the_ones_release_accepts(self):
        base = {'parked': 'build', 'parked_from': 'build'}
        self.park(1, dict(base, more_used=True))
        self.park(2, dict(base, simpler_cut=True))
        self.park(3, dict(base, parked_why='wait', wait_why='the network'))
        got = self.items()[1]
        self.assertEqual(got['card/1']['values'], ['drop', 'simpler'])
        self.assertEqual(got['card/2']['values'], ['drop', 'more'])
        self.assertEqual(got['card/3']['values'], ['drop', 'retry'])

    def test_a_state_change_changes_the_version_so_a_pending_press_is_void(self):
        self.park(1, {'parked': 'build', 'parked_from': 'build', 'fails': 4})
        before = self.items()[1]['card/1']['version']
        self.gh.comments_[1].clear()
        from sfk import runner

        self.gh.say(
            1, self.gh.me, runner.state_body({'parked': 'build', 'parked_from': 'build', 'fails': 4, 'more_used': True})
        )
        self.assertNotEqual(self.items()[1]['card/1']['version'], before)

    def test_a_card_in_stage_human_with_a_merge_wait_is_offered_with_its_waiting_head(self):
        self.park(1, {'waiting': 'merge', 'waiting_pr': 101, 'waiting_head': V1})
        got = self.items()[1]
        self.assertEqual((got['card/1']['version'], got['card/1']['values']), (V1, ['approve', 'hold']))

    def test_the_card_state_is_read_by_the_runner_account_in_the_config(self):
        self.park(1, {'parked': 'build', 'parked_from': 'build'}, who='the-runner')
        self.assertEqual(self.items()[1], {})  # the runner account is another login: its state comments are not these
        self.cfg['accounts']['runner'] = 'the-runner'
        self.assertIn('card/1', self.items()[1])

    def test_with_no_runner_account_the_page_does_not_guess_it_says_so_and_offers_nothing(self):
        self.park(1, {'parked': 'build', 'parked_from': 'build'})
        self.cfg['accounts']['runner'] = ''
        data, got = self.items()
        self.assertEqual(got, {})
        self.assertIn("runner's account is not set", ' '.join(data['notes']))
        self.write()
        html = (self.out / 'index.html').read_text()
        self.assertLess(html.index('runner&#x27;s account is not set'), html.index('<h2>Waiting for you</h2>'))

    def test_doctor_reports_a_missing_runner_account(self):
        from onboarding import setup

        self.cfg['accounts']['runner'] = ''
        lines = []
        with mock.patch('shutil.which', return_value=None):
            setup.doctor(self.cfg, lines.append)
        self.assertTrue(any(x.startswith('PROBLEM') and "the runner's account is not named" in x for x in lines), lines)

    def test_the_published_page_json_carries_no_raw_card_text(self):
        leak = (
            'Fix /ho'
            + 'me/olive/secrets.txt for olive@corp'
            + '.example key ghp_'
            + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        )
        self.park(1, {'parked': 'build', 'parked_from': 'build'}, title=leak)
        self.write()
        for name in ('page.json', 'index.html'):
            text = (self.out / name).read_text()
            for bad in ('olive', 'secrets.txt', 'ghp_', 'corp.example'):
                self.assertNotIn(bad, text, name)

    def test_a_card_labelled_done_but_not_on_main_is_shown_under_waiting(self):
        self.gh.add_issue(4, CARD, labels=('factory', 'stage/done'), title='Claimed done')
        self.gh.issues_[4]['state'] = 'closed'
        self.write()
        html = (self.out / 'index.html').read_text()
        self.assertRegex(html.split('<h2>Waiting</h2>')[1].split('<h2>Landed')[0], r'Claimed done.*not on main')

    def test_attempts_and_the_last_runner_time_are_shown(self):
        self.gh.add_issue(5, CARD, labels=('factory', 'stage/build'), title='Building')
        from sfk import runner

        self.gh.say(5, self.gh.me, runner.state_body({'fails': 1, 'updated': '2030-01-02T03:04:05Z'}))
        self.write()
        html = (self.out / 'index.html').read_text()
        self.assertIn('attempts spec 0/3, build 1/3', html)
        from sfk import words

        self.assertIn('Runner last ran: %s' % words.ago('2030-01-02T03:04:05Z'), html)

    def test_a_missing_template_is_a_clear_refusal(self):
        from sfk.common import FactoryError

        with mock.patch.object(pagerender, 'TEMPLATE', Path(tempfile.mkdtemp()) / 'none.html'):
            with self.assertRaises(FactoryError) as e:
                self.write()
        self.assertIn('page template', str(e.exception))

    def test_the_approval_function_reads_the_written_page_and_accepts_only_its_version(self):
        sys_path = str(Path(__file__).resolve().parent.parent / 'cloud')
        import sys

        sys.path.insert(0, sys_path)
        import approve_handler

        rows = [row(5, owner=True, version=V1, values=['approve', 'hold'], sentence='s')]
        self.out.mkdir(parents=True)
        (self.out / 'page.json').write_text(json.dumps(data(rows), sort_keys=True))
        seen = json.loads((self.out / 'page.json').read_text())

        class Store(dict):
            def names(self):
                return sorted(self)

            def get(self, name):
                return self[name]

            def put(self, name, text):
                return self.setdefault(name, text) is text

        ok, _ = approve_handler.handle(
            {'identity': 'olive', 'item': 'card/5', 'version': V1, 'value': 'approve'}, Store(), seen, allowed=['olive']
        )
        bad, text = approve_handler.handle(
            {'identity': 'olive', 'item': 'card/5', 'version': V2, 'value': 'approve'}, Store(), seen, allowed=['olive']
        )
        self.assertEqual((ok, bad), (True, False), text)


if __name__ == '__main__':
    unittest.main()
