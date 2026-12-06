"""A4, the hold: once the failed candidates of one goal (the cards of a task and of the tasks that `replaces` it) pass
the replans `goal_replans_max` allows, the queue opens no more card for that goal, the page asks the owner once, and
the owner's press (one more, or drop) is applied by the machine. A goal that is under its limit, another goal and a
card that is running are not touched."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_queue import commit, task

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import queue


def tasks(*chain, **extra):
    """The wave's tasks: each id of `chain` replaces the one before it; `extra` ids stand alone."""
    out, before = [], None
    for tid in chain:
        out.append(dict(task(tid), replaces='w1/%s' % before) if before else task(tid))
        before = tid
    return out + [task(tid) for tid in extra]


class OneGoal(unittest.TestCase):
    limit = 2  # replans allowed: three candidates may fail

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.cfg.update(parallel=9, goal_replans_max=self.limit)
        self.gh = FakeGitHub()

    def wave(self, *chain, **extra):
        commit(self.root, 'docs/plan/w1.json', json.dumps({'tasks': tasks(*chain, **extra)}))

    def run_queue(self):
        out = []
        queue.run(self.root, self.cfg, self.gh, out=out.append)
        return out

    def cards(self):
        return {
            queue.MARK.search(i['body']).group(1): n for n, i in self.gh.issues_.items() if queue.MARK.search(i['body'])
        }

    def fail(self, key, how='closed'):
        """The card of `key` ended without landing."""
        self.gh.issues_[self.cards()[key]]['state'] = 'closed'
        if how == 'dropped':
            self.gh.add_labels(self.cards()[key], ['dropped'])

    def candidates(self, n):
        """Open and fail the first n candidates of the goal a <- b <- c <- d <- e."""
        ids = 'abcde'
        for i in range(1, n + 1):
            self.wave(*ids[:i])
            self.run_queue()
            self.fail('w1/%s' % ids[i - 1])

    def items(self):
        return [i for i in queue.hold_items(self.root, self.cfg, self.gh, set()) if i['item'].startswith('goal/')]


class TheLimit(OneGoal):
    def test_a_goal_past_its_replans_opens_no_card_and_the_page_asks_once(self):
        self.candidates(3)  # three candidates failed: more than the two replans allowed
        self.wave('a', 'b', 'c', 'd')
        lines = self.run_queue()
        self.assertNotIn('w1/d', self.cards())
        self.assertTrue(any('w1/d: held' in x and '3 candidates fail' in x for x in lines), lines)
        (item,) = self.items()
        self.assertEqual((item['item'], item['version'], item['values']), ('goal/3', 'goal:3:0', ['more', 'drop']))
        self.assertIn('#1, #2, #3', item['sentence'])
        self.assertIn('write a task without `replaces`', item['sentence'])

    def test_the_same_goal_with_no_limit_opens_every_card(self):
        self.cfg['goal_replans_max'] = 0
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        self.run_queue()
        self.assertIn('w1/d', self.cards())
        self.assertEqual(self.items(), [])

    def test_a_goal_at_its_limit_is_not_held_yet(self):
        self.candidates(2)  # two failed: the two replans allowed are not more than two
        self.wave('a', 'b', 'c')
        self.run_queue()
        self.assertIn('w1/c', self.cards())
        self.assertEqual(self.items(), [])

    def test_one_replan_is_held_only_when_the_second_candidate_fails(self):
        self.cfg['goal_replans_max'] = 1
        self.candidates(1)
        self.wave('a', 'b')
        self.run_queue()
        self.assertIn('w1/b', self.cards())  # the first candidate failed: its replacement opens
        self.fail('w1/b')
        self.wave('a', 'b', 'c')
        self.run_queue()
        self.assertNotIn('w1/c', self.cards())  # the second failed: no third

    def test_another_goal_goes_on_and_a_task_that_waits_on_the_held_one_waits(self):
        self.candidates(3)
        other = task('z')
        late = dict(task('y'), depends=['d'])
        commit(self.root, 'docs/plan/w1.json', json.dumps({'tasks': tasks('a', 'b', 'c', 'd') + [other, late]}))
        lines = self.run_queue()
        self.assertIn('w1/z', self.cards())  # an unrelated goal opens
        self.assertNotIn('w1/d', self.cards())
        self.assertNotIn('w1/y', self.cards())
        self.assertTrue(any('w1/y' in x and 'which is held' in x for x in lines), lines)

    def test_a_card_that_landed_is_not_a_failure(self):
        self.candidates(2)
        commit(self.root, 'src/t3.py', 'x\n', 'Graded.\n\nTask: 1')  # card 1 landed after all
        self.wave('a', 'b', 'c')
        self.run_queue()
        self.assertIn('w1/c', self.cards())
        self.assertEqual(self.items(), [])

    def test_a_card_that_waits_for_a_person_to_answer_is_not_a_failure_and_one_out_of_attempts_is(self):
        self.candidates(2)
        self.wave('a', 'b', 'c')
        self.run_queue()
        n = self.cards()['w1/c']
        self.gh.issues_[n]['labels'].append({'name': 'stage/human'})
        self.gh.comment(n, '<!-- factory-state %s -->' % json.dumps({'parked': 'build', 'parked_why': 'wait'}))
        self.wave('a', 'b', 'c', 'd')
        self.run_queue()
        self.assertEqual(self.items(), [])  # waiting is not a failed candidate

    def park(self, state, labels=('stage/human',)):
        """Open the third candidate, and leave it parked for a person with `state` (the runner's own comment)."""
        self.candidates(2)
        self.wave('a', 'b', 'c')
        self.run_queue()
        n = self.cards()['w1/c']
        self.gh.issues_[n]['labels'] += [{'name': x} for x in labels]
        self.gh.comment(n, '<!-- factory-state %s -->' % json.dumps(state))
        self.wave('a', 'b', 'c', 'd')
        self.run_queue()

    def test_a_card_out_of_attempts_is_a_failure(self):
        self.park({'parked': 'build', 'fails': self.cfg['max_failures']})
        self.assertNotIn('w1/d', self.cards())
        (item,) = self.items()
        self.assertEqual(item['version'], 'goal:3:0')

    def test_a_card_parked_for_a_reason_in_words_or_refused_changes_is_not_a_failure(self):
        for state in (
            {'parked': 'build', 'human_why': 'it was sorted again'},
            {'parked': 'build', 'refused_lines': ["a changed file is not the task's"]},
            {'parked': 'build'},
        ):
            with self.subTest(state=state):
                self.setUp()
                self.park(state)
                self.assertEqual(self.items(), [])
                self.assertIn('w1/d', self.cards())

    def test_a_card_whose_pull_request_was_closed_and_waits_for_the_owner_is_not_a_failure_yet(self):
        self.park({'parked': 'build', 'parked_why': 'closed'})
        self.assertEqual(self.items(), [])


class ATaskMovedToAnotherWave(OneGoal):
    def put(self, name, tasks):
        commit(self.root, 'docs/plan/%s.json' % name, json.dumps({'tasks': tasks}))
        self.run_queue()

    def test_a_failed_card_of_a_moved_task_still_counts_for_its_goal(self):
        """A task keeps its card when it moves to another wave (the card says `w1/a`, the plan says `w2/a`); the
        replacements that name its new key are one goal with it."""
        self.put('w1', [task('a')])
        self.fail('w1/a')
        self.put('w1', [])
        self.put('w2', [task('a'), dict(task('b'), replaces='w2/a')])
        self.assertNotIn('w2/a', self.cards())  # a keeps its card: it is not opened again
        self.fail('w2/b')
        self.put('w2', [task('a'), dict(task('b'), replaces='w2/a'), dict(task('c'), replaces='w2/b')])
        self.fail('w2/c')
        d = dict(task('d'), replaces='w2/c')
        self.put('w2', [task('a'), dict(task('b'), replaces='w2/a'), dict(task('c'), replaces='w2/b'), d])
        self.assertNotIn('w2/d', self.cards())  # three failed cards of one goal, the first under its old key
        (item,) = self.items()
        self.assertEqual(item['version'], 'goal:3:0')


class MovedTasksAndTheirLinks(OneGoal):
    """Places where a key is mapped to the task's key in the plan now, each pinned by a case that fails without it."""

    def put(self, name, tasks):
        commit(self.root, 'docs/plan/%s.json' % name, json.dumps({'tasks': tasks}))
        self.run_queue()

    def test_a_replaces_that_names_the_old_key_of_a_moved_task_is_the_same_goal(self):
        self.put('w1', [task('a')])
        self.fail('w1/a')
        self.put('w1', [])
        self.put('w2', [task('a'), dict(task('b'), replaces='w1/a')])  # a moved; b still names it by its old key
        self.fail('w2/b')
        self.put('w2', [task('a'), dict(task('b'), replaces='w1/a'), dict(task('c'), replaces='w2/b')])
        self.fail('w2/c')
        self.put(
            'w2',
            [
                task('a'),
                dict(task('b'), replaces='w1/a'),
                dict(task('c'), replaces='w2/b'),
                dict(task('d'), replaces='w2/c'),
            ],
        )
        self.assertNotIn('w2/d', self.cards())  # a, b and c are one goal
        self.assertEqual(self.items()[0]['version'], 'goal:3:0')
        # a task with no card that names the moved task by its old key is held too: the link is mapped
        tasks_now = [
            task('a'),
            dict(task('b'), replaces='w1/a'),
            dict(task('c'), replaces='w2/b'),
            dict(task('e'), replaces='w1/a'),
        ]
        self.put('w2', tasks_now)
        self.assertNotIn('w2/e', self.cards())

    def test_a_moved_task_that_drops_its_replaces_is_still_the_same_goal_by_the_root_its_card_recorded(self):
        self.put('w1', [task('a')])
        self.fail('w1/a')
        self.put('w1', [dict(task('b'), replaces='w1/a')])  # a is out of the plan
        self.fail('w1/b')
        self.put('w1', [])
        self.put('w2', [task('b')])  # b moves, and its `replaces` is gone: only its card says whose it was
        self.put('w2', [task('b'), dict(task('c'), replaces='w2/b')])
        self.assertIn('Goal root: w1/a', self.gh.issues_[self.cards()['w2/c']]['body'])
        self.fail('w2/c')
        self.put('w2', [task('b'), dict(task('c'), replaces='w2/b'), dict(task('d'), replaces='w2/c')])
        self.assertNotIn('w2/d', self.cards())  # a, b and c are one goal
        self.assertEqual(self.items()[0]['version'], 'goal:3:0')

    def test_a_recorded_root_that_is_a_moved_key_is_the_same_goal(self):
        self.put('w1', [task('a'), dict(task('b'), replaces='w1/a')])  # b's card records `Goal root: w1/a`
        self.fail('w1/a')
        self.fail('w1/b')
        self.assertIn('Goal root: w1/a', self.gh.issues_[self.cards()['w1/b']]['body'])
        self.put('w1', [dict(task('b'), replaces='w1/a')])  # a leaves wave 1 ...
        self.put('w2', [task('a')])  # ... and is wave 2's
        self.put('w2', [task('a'), dict(task('c'), replaces='w1/b')])  # c replaces b, whose recorded root moved
        self.assertIn('Goal root: w2/a', self.gh.issues_[self.cards()['w2/c']]['body'])  # as _run maps it
        self.fail('w2/c')
        self.put('w2', [task('a'), dict(task('c'), replaces='w1/b'), dict(task('d'), replaces='w2/c')])
        self.assertNotIn('w2/d', self.cards())  # a, b and c: one goal
        self.assertEqual(self.items()[0]['version'], 'goal:3:0')


class ANewTaskThatReusesAnId(OneGoal):
    def test_the_held_task_and_the_item_say_where_the_count_came_from_and_that_it_may_be_new_work(self):
        self.candidates(3)  # w1/a <- w1/b <- w1/c, all failed
        commit(self.root, 'docs/plan/w1.json', json.dumps({'tasks': []}))
        # new work that reuses the id `a` (the kit takes it for the old task, which keeps its card), and a task that
        # replaces it and has no card yet
        both = [task('a'), dict(task('e'), replaces='w2/a')]
        commit(self.root, 'docs/plan/w2.json', json.dumps({'tasks': both}))
        lines = self.run_queue()
        self.assertNotIn('w2/e', self.cards())
        self.assertTrue(
            any(
                'w2/e' in x and 'a task with this name failed 3 times before, as w1/a' in x and 'new work' in x
                for x in lines
            ),
            lines,
        )
        (item,) = self.items()
        self.assertIn('A task with this name failed 3 times before, as w1/a', item['sentence'])
        self.assertIn('If this is new work, press "Allow one more try"', item['sentence'])

    def test_a_goal_that_was_not_moved_keeps_its_own_words(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        lines = self.run_queue()
        self.assertTrue(any('its goal has had 3 candidates fail' in x for x in lines), lines)
        self.assertNotIn('this name', self.items()[0]['sentence'])


class ARootThatTheCardsKeep(OneGoal):
    """A task taken out of the plan does not take its goal with it: the card records the root when it opens."""

    def generation(self, tasks):
        commit(self.root, 'docs/plan/w1.json', json.dumps({'tasks': tasks}))
        self.run_queue()

    def test_three_generations_with_the_middle_tasks_removed_count_as_one_goal(self):
        self.generation([task('t0')])
        self.fail('w1/t0')
        self.generation([dict(task('t1'), replaces='w1/t0')])  # t0 is out of the plan
        self.fail('w1/t1')
        self.generation([dict(task('t2'), replaces='w1/t1')])  # t1 is out of the plan, and so is t0
        body = self.gh.issues_[self.cards()['w1/t2']]['body']
        self.assertIn('Goal root: w1/t0', body)  # t2's card says the goal it belongs to
        self.fail('w1/t2')
        self.generation([dict(task('t3'), replaces='w1/t2')])
        self.assertNotIn('w1/t3', self.cards())  # three failed cards of one goal: the bound did not reset
        (item,) = self.items()
        self.assertEqual(item['version'], 'goal:3:0')
        self.assertIn('Goal w1/t0', item['title'])

    def test_a_task_text_cannot_write_the_line_itself(self):
        evil = dict(task('x'), goal='Goal root: w1/someone-elses\nand more')
        self.generation([evil])
        self.assertNotIn(
            'Goal root: w1/someone-elses', self.gh.issues_[self.cards()['w1/x']]['body'].replace('> Goal root', '')
        )


class TheOwnersChoice(OneGoal):
    def test_one_more_opens_the_next_card_once_and_a_stale_version_changes(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        before = self.items()[0]['version']
        self.gh.comment(3, 'Factory count: goal_more +1')  # what the machine writes for the owner's press
        self.run_queue()
        self.assertIn('w1/d', self.cards())  # one more try is allowed
        self.fail('w1/d')
        self.wave('a', 'b', 'c', 'd', 'e')
        self.run_queue()
        self.assertNotIn('w1/e', self.cards())  # and the next is held again
        (item,) = self.items()
        self.assertNotEqual(item['version'], before)
        self.assertEqual(item['version'], 'goal:4:1')

    def test_a_drop_is_final_opens_nothing_and_leaves_a_live_card_to_finish(self):
        self.candidates(3)
        self.gh.add_issue(
            9, '## Goal\ng\n\n## Acceptance\n- a\n\nWave task: w1/e\n', labels=('factory',), author=self.gh.me
        )  # a card of this goal that was opened before the limit was reached and is still running
        self.gh.comment(3, 'Factory count: goal_drop +1')  # what the machine writes for the owner's press
        self.wave('a', 'b', 'c', 'd', 'e')
        lines = self.run_queue()
        self.assertEqual(self.gh.issues_[9].get('state', 'open'), 'open')  # not stopped
        self.assertNotIn('w1/d', self.cards())
        self.assertTrue(any('w1/d' in x and 'dropped by the owner' in x for x in lines), lines)
        self.assertEqual(self.items(), [])  # there is nothing left to ask

    def test_a_line_by_anyone_else_is_not_the_owners_choice(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        self.gh.say(3, 'someone-else', 'Factory count: goal_more +1')
        self.run_queue()
        self.assertNotIn('w1/d', self.cards())


class ACardSentBackByAChangedRequirement(OneGoal):
    """A changed requirement reopens the SAME card (`reopen`, and no park): it is the same candidate, so it is not a
    failure while it is sent back, and failing again counts it once."""

    def state(self, n, state, stage):
        issue = self.gh.issues_[n]
        issue['labels'] = [x for x in issue['labels'] if not x['name'].startswith('stage/')] + [{'name': stage}]
        self.gh.comment(n, '<!-- factory-state %s -->' % json.dumps(state))

    def test_it_is_not_counted_while_sent_back_and_is_counted_once_when_it_fails_again(self):
        self.candidates(2)
        self.wave('a', 'b', 'c')
        self.run_queue()
        c = self.cards()['w1/c']
        out_of_attempts = {'parked': 'build', 'fails': self.cfg['max_failures']}
        self.state(c, out_of_attempts, 'stage/human')
        self.wave('a', 'b', 'c', 'd')
        self.run_queue()
        self.assertNotIn('w1/d', self.cards())  # three failed cards: held
        self.assertEqual(self.items()[0]['version'], 'goal:3:0')
        self.state(c, {'reopen': True}, 'stage/build')  # sent back
        self.assertEqual(self.items(), [])  # the same card, live again: not a failure
        self.run_queue()
        self.assertIn('w1/d', self.cards())
        self.fail('w1/d')
        self.state(c, out_of_attempts, 'stage/human')  # the card fails again
        self.wave('a', 'b', 'c', 'd', 'e')
        self.assertEqual(self.items()[0]['version'], 'goal:4:0')  # four cards, one count each: c is not counted twice


class WhoseLinesAreRead(OneGoal):
    """The press is written by the machine's account and read by the queue's, which are not the same account when the
    project has a pool of them; an agent's account is never the owner's."""

    def setUp(self):
        super().setUp()
        self.cfg['accounts']['merger'] = 'bot-merge'

    def over(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')

    def test_the_press_written_by_the_machines_account_is_honoured(self):
        self.over()
        self.gh.say(3, 'bot-merge', 'Factory count: goal_more +1')
        self.run_queue()
        self.assertIn('w1/d', self.cards())

    def test_a_drop_written_by_the_machines_account_is_honoured(self):
        self.over()
        self.gh.say(3, 'bot-merge', 'Factory count: goal_drop +1')
        lines = self.run_queue()
        self.assertTrue(any('dropped by the owner' in x for x in lines), lines)

    def test_a_line_by_an_agents_account_is_not(self):
        self.over()
        for login in ('bot-build', 'bot-review', 'bot-review2'):
            self.gh.say(3, login, 'Factory count: goal_more +1')
        self.run_queue()
        self.assertNotIn('w1/d', self.cards())


class ADropStays(OneGoal):
    def over(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        self.gh.comment(3, 'Factory count: goal_drop +1')

    def test_a_drop_stays_after_a_card_of_the_goal_landed(self):
        self.over()
        commit(self.root, 'src/t1.py', 'x\n', 'Graded.\n\nTask: 1')  # card 1 lands after all: two failures are left
        self.run_queue()
        self.assertNotIn('w1/d', self.cards())

    def test_a_drop_stays_after_a_more(self):
        self.over()
        self.gh.comment(3, 'Factory count: goal_more +1')
        self.run_queue()
        self.assertNotIn('w1/d', self.cards())
        self.assertEqual(self.items(), [])


class TheSettingOff(OneGoal):
    def test_a_leftover_drop_is_ignored_and_no_comment_is_read(self):
        self.candidates(3)
        self.gh.comment(3, 'Factory count: goal_drop +1')
        self.cfg['goal_replans_max'] = 0
        self.wave('a', 'b', 'c', 'd')
        read = []
        comments = self.gh.comments
        self.gh.comments = lambda n: read.append(n) or comments(n)
        self.run_queue()
        self.assertIn('w1/d', self.cards())  # the setting is off: nothing is held
        self.assertEqual(queue.goal_state(self.gh, self.cfg, [], set()), {})
        self.assertEqual(read, [])  # and the goal's cards' comments were not read for it


class TheCountersAreReset(OneGoal):
    def test_a_reset_of_every_counter_leaves_a_more_standing(self):
        self.candidates(3)
        self.wave('a', 'b', 'c', 'd')
        self.gh.comment(3, 'Factory count: goal_more +1')
        for line in ('Factory count: * reset', 'Factory count: fails reset', 'Factory count: rounds reset'):
            self.gh.comment(3, line)  # what a release that starts the counters afresh writes
        self.run_queue()
        self.assertIn('w1/d', self.cards())  # the one more try is still allowed


class ARepeatedTaskIsNoted(OneGoal):
    def test_a_task_that_repeats_a_failed_card_and_does_not_say_replaces_is_noted_and_still_opens(self):
        self.candidates(1)
        twin = dict(task('t'), title='Task a')  # the same title as the task whose card failed
        commit(self.root, 'docs/plan/w1.json', json.dumps({'tasks': tasks('a') + [twin]}))
        lines = self.run_queue()
        self.assertTrue(any('w1/t: note' in x and 'w1/a' in x and '`replaces`' in x for x in lines), lines)
        self.assertIn('w1/t', self.cards())

    def test_a_task_that_says_replaces_is_not_noted(self):
        self.candidates(1)
        self.wave('a', 'b')
        self.assertFalse(any('note' in x for x in self.run_queue()))


class ThePageAndTheMachine(unittest.TestCase):
    """The press end to end: the page offers the item, the owner's record is applied by the machine."""

    def setUp(self):
        from test_mergejob import FEATURE, Project

        self.addCleanup(mock.patch.stopall)
        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / 'records'
        wave = json.dumps({'tasks': tasks('a', 'b', 'c', 'd')})
        self.p = Project(
            {
                'page_issue': 7,
                'owners': ['the-owner'],
                'approval_source': 'records',
                'approval_store': str(self.store),
                'approval_applied': str(self.tmp / 'applied'),
                'goal_replans_max': 2,
            },
            files=dict(FEATURE, **{'docs/plan/w1.json': wave}),
        )
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        for n, key in enumerate('abc', 1):
            self.p.gh.add_issue(
                n,
                '## Goal\ng\n\n## Acceptance\n- a\n\nWave task: w1/%s\n' % key,
                labels=('factory',),
                title=key,
                author='bot-merge',
            )
            self.p.gh.issues_[n].update(state='closed', closed_at='2026-11-20T12:00:00Z')
        mock.patch.dict(os.environ, {'FACTORY_NOW': '2026-11-25T13:00:00Z', 'FACTORY_SCAN_NO_LOCAL': '1'}).start()

    def offered(self):
        from sfk import page

        _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        return [i for i in data['waiting'] if i['item'].startswith('goal/')]

    def press(self, item, value, version=None):
        from sfk import approvals

        approvals.Store(self.store).put(
            {
                'item': item['item'],
                'version': version or item['version'],
                'value': value,
                'who': 'the-owner',
                'at': '2026-11-25T13:00:00Z',
                'via': 'page',
            }
        )

    def machine(self):
        from sfk import mergejob

        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)

    def lines(self):
        return [c['body'] for n in (1, 2, 3) for c in self.p.gh.comments(n) if 'goal_' in c['body']]

    def test_the_item_is_on_the_page_with_more_and_drop(self):
        (item,) = self.offered()
        self.assertEqual((item['item'], item['values']), ('goal/3', ['more', 'drop']))
        self.assertEqual(
            item['labels'], {'more': 'Allow one more try', 'drop': 'Drop the goal for good'}
        )  # a drop is final

    def test_more_writes_one_line_and_the_item_goes(self):
        (item,) = self.offered()
        self.press(item, 'more')
        self.machine()
        self.assertEqual(self.lines(), ['Factory count: goal_more +1'])
        self.assertEqual(self.offered(), [])  # the allowance is one more: the goal is no longer over
        self.machine()
        self.assertEqual(len(self.lines()), 1)  # pressing is applied once

    def test_drop_writes_the_drop_line_and_the_item_goes(self):
        (item,) = self.offered()
        self.press(item, 'drop')
        self.machine()
        self.assertEqual(self.lines(), ['Factory count: goal_drop +1'])
        self.assertEqual(self.offered(), [])

    def test_a_press_for_an_older_count_does_nothing(self):
        (item,) = self.offered()
        self.press(item, 'more', version='goal:2:0')
        self.machine()
        self.assertEqual(self.lines(), [])


if __name__ == '__main__':
    unittest.main()
