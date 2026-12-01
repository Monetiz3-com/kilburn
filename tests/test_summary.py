"""factory summary: at most twenty plain lines, once a day, only when something changed or something waits."""

import copy
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from reporting import summary
from test_page import CARD, PAGE, commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import mergejob
from sfk.common import FactoryError

SECRET = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'


def send_script(body):
    path = Path(tempfile.mkdtemp()) / 'send.sh'
    path.write_text('#!/bin/sh\n' + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


@slow
class Summary(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        self.gh.add_issue(PAGE, 'old page', labels=('factory-page',), title='Factory page')
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': PAGE}), 1_700_000_000)
        self.sent = Path(tempfile.mkdtemp()) / 'sent.txt'
        self.cfg['summary_cmd'] = [send_script('cat >> "%s"\necho --- >> "%s"\n' % (self.sent, self.sent))]
        self.cfg['page_address'] = 'https://status.example.org/factory'
        self.day('2030-01-01')
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()

    def day(self, d):
        mock.patch.dict(os.environ, {'FACTORY_NOW': d + 'T09:00:00Z'}).start()

    def run_(self):
        lines = []
        sent = summary.run(self.root, self.cfg, self.gh, out=lines.append)
        return sent, lines

    def messages(self):
        return [m.strip() for m in self.sent.read_text().split('---') if m.strip()] if self.sent.exists() else []

    def card(self, n, title='Export a report', labels=('factory', 'stage/spec'), body=CARD):
        self.gh.add_issue(n, body, labels=labels, title=title)

    def landed_card(self, n, title):
        self.gh.add_issue(n, CARD, labels=('factory', 'stage/done'), title=title)
        self.gh.issues_[n]['state'] = 'closed'
        land(self.root, str(n))

    def test_it_says_what_landed_how_many_wait_with_the_address_and_what_is_stuck(self):
        self.landed_card(1, 'Export a report')
        self.card(2, 'Needs you', labels=('factory',), body='no sections')
        self.gh.add_issue(3, CARD, labels=('factory', 'stage/done'), title='Claimed done')
        self.gh.issues_[3]['state'] = 'closed'
        sent, _ = self.run_()
        self.assertTrue(sent)
        text = self.messages()[0]
        self.assertIn('Export a report', text)
        self.assertRegex(text, r'Waiting for you: 1')
        self.assertIn('https://status.example.org/factory', text)
        self.assertRegex(text, r'Claimed done.*not on main')

    def test_the_text_is_at_most_twenty_lines(self):
        for n in range(1, 40):
            self.landed_card(n, 'Landed %d' % n)
        for n in range(50, 80):
            self.gh.add_issue(n, CARD, labels=('factory', 'stage/done'), title='Stuck %d' % n)
            self.gh.issues_[n]['state'] = 'closed'
        self.run_()
        text = self.messages()[0]
        self.assertLessEqual(len(text.splitlines()), 20)
        self.assertIn('and 3', text.split('Waiting')[0])  # the landed list says how many more

    def test_two_runs_on_the_same_day_send_once(self):
        self.landed_card(1, 'Export a report')
        self.assertTrue(self.run_()[0])
        self.landed_card(2, 'Another one')
        sent, lines = self.run_()
        self.assertFalse(sent)
        self.assertEqual(len(self.messages()), 1)
        self.assertTrue(any('already sent today' in x for x in lines), lines)

    def test_the_next_day_sends_only_what_is_new(self):
        self.landed_card(1, 'First one')
        self.run_()
        self.day('2030-01-02')
        self.landed_card(2, 'Second one')
        self.assertTrue(self.run_()[0])
        second = self.messages()[1]
        self.assertIn('Second one', second)
        self.assertNotIn('First one', second)

    def test_a_day_with_nothing_new_and_nothing_waiting_sends_nothing(self):
        self.landed_card(1, 'First one')
        self.run_()
        self.day('2030-01-02')
        sent, lines = self.run_()
        self.assertFalse(sent)
        self.assertEqual(len(self.messages()), 1)
        self.assertTrue(any('nothing to send' in x for x in lines), lines)

    def test_something_waiting_is_sent_once_then_again_only_as_a_reminder_after_a_few_days(self):
        self.card(2, 'Needs you', labels=('factory',), body='no sections')
        self.assertTrue(self.run_()[0])
        self.day('2030-01-02')
        self.assertFalse(self.run_()[0])  # nothing changed: the same summary is not sent again
        self.day('2030-01-04')
        self.assertTrue(self.run_()[0])  # three days on, a reminder
        self.assertFalse(self.run_()[0])  # and never twice in one day
        self.assertEqual(len(self.messages()), 2)

    def test_a_title_with_a_secret_a_path_a_login_or_an_address_is_withheld(self):
        self.landed_card(1, 'Rotate ' + SECRET)
        self.landed_card(2, 'See /' + 'Users/someone/notes.md')
        self.landed_card(3, 'Ask @someone about it')
        self.landed_card(4, 'Mail a.person' + '@example.com')
        self.landed_card(5, 'Use smtp.acme-corp.com for mail')
        self.run_()
        text = self.messages()[0]
        for bad in (SECRET, '/' + 'Users/', 'someone', 'a.person', 'smtp.acme'):
            self.assertNotIn(bad, text)
        self.assertEqual(text.count('(withheld: names or paths)'), 5)

    def test_a_short_host_is_withheld_but_a_file_name_and_a_version_are_not_an_address(self):
        self.landed_card(1, 'Check acme.com for the page')
        self.landed_card(2, 'Fix app.py and v1.2.3 parsing')
        self.run_()
        text = self.messages()[0]
        self.assertNotIn('acme.com', text)
        self.assertIn('Fix app.py and v1.2.3 parsing', text)

    def test_the_only_address_in_the_text_is_the_pages_own(self):
        self.landed_card(1, 'Export a report')
        self.run_()
        text = self.messages()[0]
        self.assertEqual(text.count('http'), 1)

    def test_a_page_address_that_is_not_a_web_address_is_not_used(self):
        self.landed_card(1, 'Export a report')
        self.cfg['page_address'] = '/' + 'home/someone/page.html'
        self.run_()
        text = self.messages()[0]
        self.assertIn(
            'No page address is set yet: name it when set-up asks.',
            text,
        )
        self.assertNotIn('someone', text)

    def test_a_spec_landing_is_not_listed_as_a_task_landing(self):
        self.landed_card(1, 'Export a report')
        land(self.root, '1.s')
        self.run_()
        text = self.messages()[0]
        self.assertIn('Landed since the last summary: 1.', text)
        self.assertNotIn('1.s', text)

    def test_the_last_sent_mark_is_a_comment_on_the_page_issue_and_not_a_local_file(self):
        self.landed_card(1, 'Export a report')
        self.run_()
        self.assertFalse((self.root / '.factory' / 'summary.json').exists())
        marks = [c for c in self.gh.comments(PAGE) if c['body'].startswith(summary.MARK)]
        self.assertEqual(len(marks), 1)
        self.assertIn('2030-01-01', marks[0]['body'])
        self.day('2030-01-02')
        self.landed_card(2, 'Another one')
        self.run_()
        marks = [c for c in self.gh.comments(PAGE) if c['body'].startswith(summary.MARK)]
        self.assertEqual(len(marks), 1)  # the same comment is edited, not a new one each day
        self.assertIn('2030-01-02', marks[0]['body'])
        # a new machine with no local state still knows: the second run the same day sends nothing
        self.assertFalse(self.run_()[0])

    def test_with_no_page_issue_nothing_is_sent_it_is_said_once_and_no_local_file_decides_anything(self):
        commit(self.root, '.factory/config.json', json.dumps({}), 1_700_000_100)
        self.landed_card(1, 'Export a report')
        summary.SAID.clear()
        sent, lines = self.run_()
        self.assertFalse(sent)
        self.assertTrue(any('no page issue is set, so no summary is sent' in x for x in lines), lines)
        self.assertEqual(self.messages(), [])
        again, lines2 = self.run_()
        self.assertFalse(again)
        self.assertEqual([x for x in lines2 if 'no page issue' in x], [])  # said once per run, not on every pass
        self.assertFalse((self.root / '.factory' / 'summary.json').exists())

    def test_the_summary_is_sent_once_a_day_whoever_the_runner_account_is(self):
        self.cfg['accounts']['runner'] = 'another-login'
        self.landed_card(1, 'Export a report')
        self.assertTrue(self.run_()[0])
        self.assertFalse(self.run_()[0])
        self.assertFalse(self.run_()[0])
        self.assertEqual(len(self.messages()), 1)
        marks = [c for c in self.gh.comments(PAGE) if c['body'].startswith(summary.MARK)]
        self.assertEqual(len(marks), 1)

    def test_a_failing_send_command_is_an_error_and_is_tried_again(self):
        self.landed_card(1, 'Export a report')
        good = self.cfg['summary_cmd']
        self.cfg['summary_cmd'] = ['false']
        with self.assertRaises(FactoryError):
            self.run_()
        self.cfg['summary_cmd'] = good
        self.assertTrue(self.run_()[0])
        self.assertEqual(len(self.messages()), 1)

    def test_with_no_send_command_the_text_is_shown_and_nothing_is_recorded(self):
        self.landed_card(1, 'Export a report')
        self.cfg['summary_cmd'] = []
        sent, lines = self.run_()
        self.assertFalse(sent)
        self.assertTrue(any('Export a report' in x for x in lines), lines)
        self.assertFalse((self.root / '.factory' / 'summary.json').exists())


if __name__ == '__main__':
    unittest.main()


@slow
class MachinePass(unittest.TestCase):
    """The machine pass sends the summary after the page, only when `summary_cmd` is set and the pass is real."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.p = Project({'test_cmd': 'true', 'page_issue': 7}, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.sent = Path(tempfile.mkdtemp()) / 'sent.txt'
        self.script = send_script('cat >> "%s"\n' % self.sent)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', mergejob.WRAPPER_ENV: '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def machine(self, cfg, dry=False):
        out = []
        mergejob.machine_once(self.p.gh, cfg, self.p.root, dry=dry, out=out.append)
        return out

    def test_a_pass_with_summary_cmd_sends_it_once_and_a_second_pass_the_same_day_does_not(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.add_issue(9, 'no sections', labels=('factory',), title='Needs you')  # something waits for the owner
        cfg = dict(self.p.cfg(), summary_cmd=[self.script])
        self.machine(cfg)
        self.assertEqual(self.sent.read_text().count('Factory summary for'), 1)
        self.machine(cfg)
        self.assertEqual(self.sent.read_text().count('Factory summary for'), 1)

    def test_no_summary_cmd_or_a_dry_pass_sends_nothing(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.add_issue(9, 'no sections', labels=('factory',), title='Needs you')  # something waits for the owner
        self.machine(self.p.cfg())
        self.machine(dict(self.p.cfg(), summary_cmd=[self.script]), dry=True)
        self.assertFalse(self.sent.exists())

    def test_a_failing_summary_command_is_printed_and_does_not_fail_the_pass(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.gh.add_issue(9, 'no sections', labels=('factory',), title='Needs you')  # something waits for the owner
        out = self.machine(dict(self.p.cfg(), summary_cmd=['false']))
        self.assertTrue(any(x.startswith('summary: summary_cmd failed') for x in out), out)
