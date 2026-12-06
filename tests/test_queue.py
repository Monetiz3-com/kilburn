"""factory queue: cards opened from the approved wave file on main, in order, within the builders set."""

import copy
import json
import os
import subprocess
import unittest

from fake import CFG, FakeGitHub
from helpers import ID, repo_with_origin
from sfk import queue


def task(tid, depends=(), risk=()):
    return {
        'id': tid,
        'title': 'Task %s' % tid,
        'goal': 'Users can do %s.' % tid,
        'acceptance': ['%s works' % tid],
        'paths': ['src/%s/**' % tid],
        'risk': list(risk),
        'depends': list(depends),
    }


def commit(root, path, text, msg=None):
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)
    env = dict(os.environ, **ID)
    for args in (['add', '-A'], ['commit', '-q', '-m', msg or path], ['push', '-q', 'origin', 'HEAD:main']):
        subprocess.run(['git', '-C', str(root)] + args, env=env, check=True, capture_output=True)
    subprocess.run(['git', '-C', str(root), 'fetch', '-q', 'origin'], check=True, capture_output=True)


class Queue(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['parallel'] = 2
        self.gh = FakeGitHub()
        self.wave([task('a'), task('b'), task('c', ['a']), task('d'), task('e')])

    def wave(self, tasks, name='w1'):
        commit(self.root, 'docs/plan/%s.json' % name, json.dumps({'tasks': tasks}))

    def run_queue(self):
        out = []
        queue.run(self.root, self.cfg, self.gh, out=out.append)
        return out

    def open_cards(self):
        return sorted(
            (n, queue.MARK.search(i['body']).group(1))
            for n, i in self.gh.issues_.items()
            if i.get('state') != 'closed' and queue.MARK.search(i['body'])
        )

    def land(self, n):
        commit(self.root, 'src/t%d.py' % n, 'x\n', 'Graded.\n\nTask: %d' % n)
        self.gh.issues_[n]['state'] = 'closed'

    def test_a_wave_title_that_would_mention_everyone_or_run_on_opens_a_card_with_a_safe_title(self):
        wicked = dict(task('w'), title='Fix @everyone [x](http://e.vil) ' + 'y' * 300)
        self.wave([wicked, task('b')])
        self.run_queue()
        (title,) = [i['title'] for i in self.gh.issues_.values() if 'w1/w' in i['body']]
        self.assertNotIn('@everyone', title.replace('@\u200b', ''))  # nobody is mentioned
        self.assertLessEqual(len(title), 200 + len(' (cut short)'))

    def test_two_builders_five_tasks_the_third_waits_for_the_first(self):
        lines = self.run_queue()
        self.assertEqual(self.open_cards(), [(1, 'w1/a'), (2, 'w1/b')])
        self.assertTrue(any('w1/c' in x and 'waiting on w1/a' in x for x in lines), lines)
        self.land(1)
        self.run_queue()
        self.assertEqual(self.open_cards(), [(2, 'w1/b'), (3, 'w1/c')])  # one slot freed, and c is next in order

    def test_two_runs_at_the_same_time_open_one_card_not_two(self, stale=False):
        import threading
        import time

        if stale:  # what a crashed run left behind: the lock is the kernel's, so this text holds nothing
            (self.root / '.factory').mkdir(exist_ok=True)
            (self.root / '.factory' / 'queue.lock').write_text('999999 - -\n')
        make = self.gh.create_issue

        def slow(*a, **k):
            time.sleep(0.3)  # the time the API takes between the listing of the cards and the new card
            return make(*a, **k)

        self.gh.create_issue = slow
        outs = [[], []]
        runs = [threading.Thread(target=queue.run, args=(self.root, self.cfg, self.gh, o.append)) for o in outs]
        for t in runs:
            t.start()
        for t in runs:
            t.join()
        self.assertEqual(self.open_cards(), [(1, 'w1/a'), (2, 'w1/b')])  # a duplicate would be a third and fourth card
        self.assertTrue(any('another queue run' in x for o in outs for x in o), outs)

    def test_two_runs_at_the_same_time_after_a_crash_still_open_one_card_not_two(self):
        self.test_two_runs_at_the_same_time_open_one_card_not_two(stale=True)

    def test_running_it_twice_opens_nothing_new(self):
        self.run_queue()
        before = {n: dict(i) for n, i in self.gh.issues_.items()}
        lines = self.run_queue()
        self.assertEqual(self.gh.issues_, before)
        self.assertFalse(any('opened' in x for x in lines))

    def test_a_card_the_runner_opened_is_seen_by_the_machine_and_not_opened_again(self):
        self.run_queue()  # the runner's account opens the cards (`factory queue`)
        before = set(self.gh.issues_)
        self.gh.me = self.cfg['accounts']['merger'] = 'bot-merge'  # the checks machine's pass, a second account
        self.run_queue()
        self.assertEqual(set(self.gh.issues_), before)  # the same cards, no second set

    def test_a_marker_on_an_issue_the_queue_did_not_write_is_not_one_of_its_cards(self):
        self.cfg['accounts']['merger'] = 'bot-merge'
        for n, author in ((40, 'a-stranger'), (41, 'bot-build')):  # a stranger, and the builder agent's account
            self.gh.add_issue(n, '## Goal\nx\n\n## Acceptance\n- y\n\nWave task: w1/a\n', author=author)
        self.run_queue()
        ours = sorted(n for n in self.gh.issues_ if n not in (40, 41))
        self.assertEqual(len(ours), 2)  # w1/a is opened for real, despite the forged markers
        self.assertTrue(any('Wave task: w1/a' in self.gh.issues_[n]['body'] for n in ours))

    def test_the_wave_folder_has_one_default_in_the_shared_defaults(self):
        from sfk.common import DEFAULTS

        self.assertEqual(DEFAULTS['wave_dir'], 'docs/plan')

    def test_the_card_has_the_sections_labels_and_task_marker_the_loop_reads(self):
        self.wave([task('q', risk=['risk/security'])])  # replaces w1
        self.run_queue()
        issue = self.gh.issues_[1]
        self.assertIn('## Goal\nUsers can do q.', issue['body'])
        self.assertIn('## Acceptance\n- q works', issue['body'])
        self.assertIn('src/q/**', issue['body'])
        self.assertIn('Wave task: w1/q', issue['body'])
        self.assertEqual(sorted(lb['name'] for lb in issue['labels']), ['factory', 'risk/security'])

    def test_nothing_opens_while_the_plan_on_main_has_a_problem(self):
        commit(self.root, 'docs/plan/requirement.md', '# Requirement\n\nTBD: write the requirement.\n')
        out = self.run_queue()
        self.assertEqual(self.gh.issues_, {})
        self.assertTrue(any('so no card opens' in x for x in out), out)

    def test_a_task_with_a_cycle_an_unknown_dependency_or_a_repeated_id_is_held_and_the_others_open(self):
        cases = {
            'cycle': ([task('x', ['y']), task('y', ['x'])], 'cycle'),
            'unknown': ([task('x', ['zzz'])], "unknown dependency 'zzz'"),
            'repeat': ([task('x'), task('x')], "id 'x' is used twice"),
            'risk': ([task('x', risk=['risk/nothing'])], 'unknown risk'),
        }
        for name, (tasks, text) in cases.items():
            with self.subTest(name):
                self.wave(tasks, name='w9')
                lines = self.run_queue()
                held = [x for x in lines if 'w9/' in x and 'held' in x]
                self.assertTrue(held and text in ' '.join(held), lines)
                self.assertIn((1, 'w1/a'), self.open_cards())  # the good tasks of w1 are not held for w9's fault
                self.assertFalse([c for c in self.open_cards() if c[1].startswith('w9/')])
                self.gh.issues_.clear()  # the next case starts with no card

    def test_a_dropped_or_parked_dependency_is_the_reason_its_dependents_wait(self):
        self.run_queue()
        self.gh.issues_[1]['labels'].append({'name': 'dropped'})
        self.gh.issues_[1]['state'] = 'closed'
        lines = self.run_queue()
        self.assertTrue(any('w1/c' in x and 'waiting on w1/a' in x and 'dropped' in x for x in lines), lines)
        self.assertNotIn((3, 'w1/c'), self.open_cards())

    def test_two_tasks_on_overlapping_paths_are_never_live_together(self):
        self.cfg['parallel'] = 4
        a, d, e = task('a'), task('d'), task('e')
        d['paths'] = ['src/a/inner.py']  # inside what a may change
        e['paths'] = ['src/ab/**']  # next to it, not inside it
        self.wave([a, d, e])
        lines = self.run_queue()
        self.assertEqual(self.open_cards(), [(1, 'w1/a'), (2, 'w1/e')])
        self.assertTrue(any('w1/d' in x and 'waiting for card #1' in x and 'same files' in x for x in lines), lines)
        self.land(1)
        self.run_queue()
        self.assertIn((3, 'w1/d'), self.open_cards())  # the files are free again

    def test_a_pattern_that_matches_another_path_is_a_clash_and_plain_neighbours_are_not(self):
        for a, b in [
            ('src/api*.py', 'src/api.py'),
            ('src/api*.py', 'src/api_v2.py'),
            ('src/api.py', 'src/api*.py'),
            ('src/api*.py', 'src/api_v2*.py'),  # pattern against pattern: the literal starts decide
            ('src/a/**', 'src/a/x.py'),
            ('src/a', 'src/a/x.py'),  # a folder against a file inside it
            ('src/a/*.py', 'src/a'),
            ('./src/x.py', 'src/x.py'),  # a leading ./ names the same file
            ('src//x.py', 'src/x.py'),
            ('src/./x.py', 'src/x.py'),
            ('/src/x.py', 'src/x.py'),
            ('SRC/x.py', 'src/x.py'),
            ('SRC/**', 'src/x.py'),
            ('./src/x.py', 'src/**'),
            ('src/**', './src/x.py'),
        ]:
            self.assertTrue(queue.overlap(a, b), (a, b))
        for a, b in [('src/api', 'src/api.py'), ('src/api*.py', 'src/other.py'), ('src/a/*.py', 'src/b/*.py')]:
            self.assertFalse(queue.overlap(a, b), (a, b))
        self.cfg['parallel'] = 4  # and the queue itself keeps the two off one another
        a, b = task('a'), task('d')
        a['paths'], b['paths'] = ['src/api*.py'], ['src/api.py']
        self.wave([a, b])
        self.run_queue()
        self.assertEqual(self.open_cards(), [(1, 'w1/a')])

    def test_a_task_with_no_paths_is_held_in_words_and_the_others_open(self):
        t = task('x')
        t['paths'] = []
        self.wave([t], name='w9')
        lines = self.run_queue()
        self.assertTrue(any('held' in x and 'paths' in x for x in lines), lines)
        self.assertIn((1, 'w1/a'), self.open_cards())

    def test_with_five_items_waiting_for_the_owner_the_queue_opens_none(self):
        self.cfg['parallel'] = 9
        for n in range(20, 25):
            self.gh.add_issue(n, '## Goal\nx\n\n## Acceptance\n- y\n', labels=('factory', 'stage/human'))
        lines = self.run_queue()
        self.assertEqual(self.open_cards(), [])
        self.assertTrue(any('5 items wait for the owner' in x and 'opens nothing' in x for x in lines), lines)
        self.gh.issues_[24]['labels'] = [{'name': 'factory'}, {'name': 'stage/done'}]
        self.gh.issues_[24]['state'] = 'closed'
        self.run_queue()
        self.assertTrue(self.open_cards())  # four waiting: the queue opens again

    def test_a_dependency_closed_by_hand_is_the_reason_with_a_plain_choice(self):
        self.run_queue()
        self.gh.issues_[1]['state'] = 'closed'  # closed by a person: not landed, not dropped
        lines = self.run_queue()
        why = next(x for x in lines if 'w1/c' in x)
        self.assertIn(
            'closed, and GitHub did not say by whom', why
        )  # no closer is named: it is not said to be a person
        self.assertIn('reopen', why)
        self.assertNotIn((3, 'w1/c'), self.open_cards())

    def test_holds_list_the_dependents_of_a_closed_card_and_say_when_each_is_late(self):
        self.run_queue()
        self.gh.issues_[1]['state'] = 'closed'
        self.gh.issues_[1]['closed_at'] = '2026-11-20T12:00:00Z'
        landed = set()
        os.environ['FACTORY_NOW'] = '2026-11-20T13:00:00Z'
        self.addCleanup(os.environ.pop, 'FACTORY_NOW', None)
        (hold,) = queue.holds(self.root, self.cfg, self.gh, landed)
        self.assertEqual((hold['key'], hold['late']), ('w1/c', False))
        os.environ['FACTORY_NOW'] = '2026-11-25T13:00:00Z'
        (hold,) = queue.holds(self.root, self.cfg, self.gh, landed)
        self.assertTrue(hold['late'])


if __name__ == '__main__':
    unittest.main()
