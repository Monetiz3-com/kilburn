"""Reading GitHub at size. A list is read a page at a time, each page with its own limit and a plain
"still reading" line; a slow or slowed-down page is tried again and only fails itself; the comments of many pull
requests and the sizes of the open ones are read in a batch, not one read each."""

import json
import re
import subprocess
import time
import unittest
from unittest import mock

import _paths  # noqa: F401

from adoption import adopt
from lessons import propose as learn
from reporting import health

from fake import CFG, FakeGitHub
from sfk.common import FactoryError
from sfk.github import GitHub


def closed(i, merged):
    return {
        'number': i,
        'state': 'closed',
        'merged_at': '2026-01-01T00:00:00Z' if merged else None,
        'head': {'ref': 'task/%d' % i, 'sha': 'a' * 40, 'repo': {'full_name': 'a/b'}},
        'base': {'ref': 'main', 'repo': {'full_name': 'a/b'}},
    }


class Served:
    """`gh api` standing in: serves a list a page at a time and can fail one page's first tries."""

    def __init__(self, rows, trouble=None):
        self.rows, self.trouble, self.calls, self.tries = rows, dict(trouble or {}), [], {}

    def __call__(self, cmd, env=None, stdin=None, timeout=None):
        self.calls.append((cmd, timeout))
        page = int(re.search(r'[?&]page=(\d+)', cmd[4]).group(1))
        n = self.tries[page] = self.tries.get(page, 0) + 1
        if n <= self.trouble.get(page, (0,))[0]:
            code, said = self.trouble[page][1:]
            return subprocess.CompletedProcess(cmd, code, '', said)
        chunk = self.rows[(page - 1) * 100 : page * 100]
        return subprocess.CompletedProcess(cmd, 0, json.dumps(chunk), '')


class ReadingAListAPageAtATime(unittest.TestCase):
    def read(self, served, call):
        said, waited = [], []
        with (
            mock.patch('sfk.github.run', served),
            mock.patch('sfk.github.SAY', said.append),
            mock.patch('sfk.github.WAIT', waited.append),
        ):
            return call(GitHub('a/b')), said, waited

    def test_five_thousand_closed_pull_requests_are_fifty_reads_each_with_its_own_limit(self):
        served = Served([closed(i, i % 2 == 0) for i in range(5000)])
        got, said, _ = self.read(served, lambda gh: gh.merged_prs())
        self.assertEqual(len(got), 2500)
        self.assertEqual(len(served.calls), 51)  # fifty full pages, and the empty one that shows there is no more
        self.assertTrue(all(t == 120 for _, t in served.calls))  # a limit for every page, not one for the whole list
        self.assertEqual(len(said), 5)  # "still reading ..." every ten pages
        self.assertIn('still reading', said[0])

    def test_a_page_that_times_out_is_tried_again_and_the_list_is_whole(self):
        served = Served([closed(i, True) for i in range(350)], trouble={3: (1, 124, 'timed out after 120s')})
        got, said, waited = self.read(served, lambda gh: gh.merged_prs())
        self.assertEqual(len(got), 350)
        self.assertEqual(served.tries, {1: 1, 2: 1, 3: 2, 4: 1})
        self.assertIn('did not answer', said[0])
        self.assertTrue(waited)

    def test_when_github_says_to_slow_down_the_kit_waits_and_says_so(self):
        served = Served([closed(i, True) for i in range(150)], trouble={2: (1, 1, 'HTTP 403: API rate limit exceeded')})
        got, said, waited = self.read(served, lambda gh: gh.merged_prs())
        self.assertEqual(len(got), 150)
        self.assertEqual(waited, [60])
        self.assertIn('asked to slow down', said[0])

    def test_a_page_that_never_answers_fails_the_read_and_never_gives_a_part_of_the_list(self):
        served = Served([closed(i, True) for i in range(250)], trouble={2: (9, 124, 'timed out')})
        with self.assertRaises(FactoryError):
            self.read(served, lambda gh: gh.merged_prs())
        self.assertEqual(served.tries[2], 3)

    def test_the_comments_of_many_pull_requests_are_one_list_not_one_read_each(self):
        rows = [{'issue_url': 'https://x/repos/a/b/issues/%d' % (i % 40), 'body': str(i)} for i in range(250)]
        served = Served(rows)
        got, _, _ = self.read(served, lambda gh: gh.comments_by_number(list(range(40))))
        self.assertEqual(len(served.calls), 3)  # 250 comments, a hundred to a page
        self.assertEqual(sum(len(v) for v in got.values()), 250)
        served = Served(rows)
        self.read(served, lambda gh: gh.comments_by_number(list(range(40)), since='2026-01-01T00:00:00Z'))
        self.assertIn('since=2026-01-01T00:00:00Z', served.calls[0][0][4])  # not every comment from the first
        served = Served(rows[:5])
        self.read(served, lambda gh: gh.comments_by_number([1, 2, 3]))
        self.assertEqual(len(served.calls), 3)  # few: one read each

    def test_the_sizes_of_the_open_pull_requests_are_read_a_hundred_to_a_read(self):
        pages = [
            {
                'repository': {
                    'pullRequests': {'pageInfo': {'hasNextPage': True, 'endCursor': 'c'}, 'nodes': [{'number': 1}]}
                }
            },
            {'repository': {'pullRequests': {'pageInfo': {'hasNextPage': False}, 'nodes': [{'number': 2}]}}},
        ]
        gh = GitHub('a/b')
        with mock.patch.object(GitHub, 'graphql', side_effect=pages) as g:
            self.assertEqual(sorted(gh.open_pr_sizes()), [1, 2])
        self.assertEqual(g.call_count, 2)
        with mock.patch.object(GitHub, 'graphql', side_effect=FactoryError('no')):
            self.assertEqual(gh.open_pr_sizes(), {})  # the caller reads them one at a time


class Counting(FakeGitHub):
    def __init__(self):
        super().__init__()
        self.reads = {'pr': 0, 'comments': 0}

    def pr(self, n):
        self.reads['pr'] += 1
        return super().pr(n)

    def comments(self, n):
        self.reads['comments'] += 1
        return super().comments(n)


class ALargeProjectFinishes(unittest.TestCase):
    def test_health_adoption_and_the_lessons_step_finish_with_5000_closed_and_500_open_pull_requests(self):
        gh = Counting()
        for i in range(500):
            gh.open_pr(i % 90 + 1, head='%040d' % i)
            gh.prs[-1]['number'] = 10000 + i
        gh.prs += [dict(closed(i, i % 2 == 0), user={'login': 'bot-build'}) for i in range(1, 5001)]
        start = time.time()
        health.github_readings(gh, 'main', time.time(), cfg=CFG)
        learn.evidence(gh, CFG)
        adopt.open_pull_requests(gh, CFG)
        self.assertLess(time.time() - start, 30)
        self.assertEqual(gh.reads, {'pr': 0, 'comments': 0})  # no read for each pull request


if __name__ == '__main__':
    unittest.main()
