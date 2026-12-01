"""A fault in one task of a plan holds that task and what waits for it, not every card. Each case runs the
queue on a project's main (the in-memory GitHub), and the page's sentence for the refusal."""

import copy
import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from reporting import queuewords
from test_queue import commit, task

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import queue


class OneTaskAtFault(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.cfg['parallel'] = 4
        self.gh = FakeGitHub()

    def wave(self, tasks, name='w1'):
        commit(self.root, 'docs/plan/%s.json' % name, json.dumps({'tasks': tasks}))

    def tick(self):
        out = []
        queue.run(self.root, self.cfg, self.gh, out=out.append)
        return out

    def keys(self):
        return sorted(queue.MARK.search(i['body']).group(1) for i in self.gh.issues_.values())

    def test_a_task_with_an_unknown_dependency_is_held_and_the_good_ones_open(self):
        self.wave([task('a'), task('b', ['nowhere']), task('c')])
        lines = self.tick()
        self.assertEqual(self.keys(), ['w1/a', 'w1/c'])
        self.assertTrue(any('w1/b' in x and 'held' in x and "unknown dependency 'nowhere'" in x for x in lines), lines)

    def test_a_task_that_waits_for_a_held_one_is_held_for_it_and_no_card_opens_for_it(self):
        self.wave([task('a', ['zzz']), task('b', ['a']), task('c')])
        lines = self.tick()
        self.assertEqual(self.keys(), ['w1/c'])
        self.assertTrue(
            any('w1/b' in x and "waits for w1/a, which is held: unknown dependency 'zzz'" in x for x in lines), lines
        )

    def test_a_fault_in_another_wave_does_not_hold_this_one(self):
        self.wave([task('a')])
        self.wave([task('x', risk=['risk/nothing'])], name='w2')
        self.tick()
        self.assertEqual(self.keys(), ['w1/a'])

    def test_the_plans_own_check_names_a_task_by_its_line_and_holds_only_that_task(self):
        self.cfg['project'] = 'existing'
        commit(self.root, 'docs/plan/requirement.md', tp.REQUIREMENT)
        commit(self.root, 'docs/program/PRD.md', tp.PRD)
        commit(self.root, 'README.md', tp.README)
        good, bad = tp.task('A', ['R-1']), tp.task('B', ['R-2', 'R-9'])  # R-9 is in no requirement list
        commit(self.root, 'docs/plan/wave-1.json', tp.wave([good, bad]))
        tasks_, held, whole = queue.sort_out(self.root, self.cfg)
        self.assertEqual(whole, [])
        self.assertEqual(sorted(held), ['wave-1/B'], held)
        self.assertEqual([t['key'] for t in tasks_ if t['key'] not in held], ['wave-1/A'])

    def test_a_fault_in_the_plans_own_documents_still_stops_every_card(self):
        self.wave([task('a')])
        commit(self.root, 'docs/plan/requirement.md', '# Requirement\n\nTBD: write the requirement.\n')
        lines = self.tick()
        self.assertEqual(self.gh.issues_, {})
        self.assertTrue(any('so no card opens' in x for x in lines), lines)

    def test_a_task_that_is_not_an_object_is_held_and_the_tasks_of_every_wave_open(self):
        self.wave([task('a'), 'bad'])
        self.wave([task('z')], name='w2')
        lines = self.tick()
        self.assertEqual(self.keys(), ['w1/a', 'w2/z'])
        self.assertTrue(any('held' in x and 'needs to be an object' in x for x in lines), lines)

    def test_an_id_repeated_in_a_later_wave_holds_that_task_and_not_the_one_that_waits_for_the_first(self):
        self.wave([task('a'), task('b', ['a'])])
        self.wave([task('a')], name='w2')
        self.tick()
        self.assertIn('w1/a', self.keys())
        self.assertNotIn('w2/a', self.keys())
        _, held, _ = queue.sort_out(self.root, self.cfg)
        self.assertEqual(sorted(held), ['w2/a'], held)

    def test_the_page_says_which_task_is_held_and_that_the_others_go_on(self):
        self.wave([task('a'), task('b', ['nowhere'])])
        (said,) = queuewords.refusals(self.root, self.cfg)
        self.assertIn('Task w1/b is held', said)
        self.assertIn('The other tasks open as usual', said)

    def test_a_wave_file_that_is_not_json_still_stops_every_card(self):
        self.wave([task('a')])
        commit(self.root, 'docs/plan/w2.json', '{not json')
        self.tick()
        self.assertEqual(self.gh.issues_, {})


if __name__ == '__main__':
    unittest.main()
