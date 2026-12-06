"""A4 (the part that needs nothing from tracks A and C): the plan key `replaces`, what the plan check says about it,
the reasons that make a card a failed candidate of its goal, the limit's boundary, and the way the setting that will
bound replans is guarded (0, no limit, is its weakest value). The queue's hold and the page item come with the verdict
counts of track C."""

import ast
import unittest
from pathlib import Path

import test_plan as tp
from planning import goals
from projectasks import guardkeys

from sfk import plan

ROOT = Path(__file__).resolve().parent.parent


def check(**tasks):
    """The plan check's problems and notes for a plan whose wave file holds `tasks` {id: extra task fields}."""
    notes = []
    text = tp.wave([tp.task(i, **kw) for i, kw in tasks.items()] + [tp.task('Z', ['R-2'])])  # Z serves R-2
    out = plan.check(tp.plan_dir(**{'docs/plan/wave-1.json': text}), notes=notes, wave_size=20)
    return out, [n for n in notes if 'decides each' not in n]  # the acceptance notes are not what these tests are about


class TheLinkOfAReplacement(unittest.TestCase):
    def test_a_replacement_of_a_task_in_the_plan_passes(self):
        out, notes = check(A={}, B={'replaces': 'wave-1/A'})
        self.assertEqual((out, notes), ([], []))

    def test_a_link_that_is_not_a_task_key_is_refused(self):
        for bad in ('', 'A', 5, ['wave-1/A'], 'wave-1/ A'):
            out, _ = check(A={}, B={'replaces': bad})
            self.assertTrue(any('not the key of a task' in x and 'wave-1.json:' in x for x in out), (bad, out))

    def test_a_cycle_is_refused(self):
        out, _ = check(A={'replaces': 'wave-1/B'}, B={'replaces': 'wave-1/A'})
        self.assertTrue(any('a cycle of replaces' in x for x in out), out)

    def test_a_task_that_replaces_itself_is_a_cycle(self):
        out, _ = check(A={'replaces': 'wave-1/A'})
        self.assertTrue(any('a cycle of replaces' in x for x in out), out)

    def test_a_chain_of_ten_passes_and_eleven_is_refused(self):
        def chain(n):  # n links: T0 <- T1 <- ... <- Tn
            return {'T0': {}, **{'T%d' % i: {'replaces': 'wave-1/T%d' % (i - 1)} for i in range(1, n + 1)}}

        self.assertEqual(check(**chain(10))[0], [])
        out, _ = check(**chain(11))
        self.assertTrue(any('longer than 10' in x for x in out), out)

    def test_a_task_taken_out_of_the_plan_is_noted_when_the_cards_cannot_be_read(self):
        out, notes = check(B={'replaces': 'wave-1/Gone'})
        self.assertEqual(out, [])
        self.assertTrue(any('not in the plan' in n and 'has a card' in n for n in notes), notes)

    def test_a_key_with_neither_a_task_nor_a_card_is_refused_where_the_cards_are_known(self):
        said = []
        pairs = [('docs/plan/wave-1.json', tp.task('B', replaces='wave-1/Gone'))]
        out = goals.problems(pairs, 'docs/plan/', lambda p, i: 1, said, cards={'wave-1/Other'})
        self.assertTrue(any('neither a task of the plan nor a task with a card' in x for x in out), out)

    def test_a_key_with_a_card_but_no_task_passes_where_the_cards_are_known(self):
        said = []
        pairs = [('docs/plan/wave-1.json', tp.task('B', replaces='wave-1/Gone'))]
        out = goals.problems(pairs, 'docs/plan/', lambda p, i: 1, said, cards={'wave-1/Gone'})
        self.assertEqual((out, said), ([], []))

    def test_two_tasks_sharing_no_requirement_are_noted_and_not_refused(self):
        out, notes = check(A={'requirements': ['R-1']}, B={'requirements': ['R-2'], 'replaces': 'wave-1/A'})
        self.assertEqual(out, [])
        self.assertTrue(any('shares no requirement' in n for n in notes), notes)

    def test_two_tasks_sharing_a_requirement_are_not_noted(self):
        out, notes = check(A={'requirements': ['R-1', 'R-2']}, B={'requirements': ['R-2'], 'replaces': 'wave-1/A'})
        self.assertEqual((out, notes), ([], []))

    def test_goal_is_still_the_text_of_the_task(self):
        out, _ = check(A={'goal': ''})  # `goal` is a required text; the link is not named by it
        self.assertTrue(any('goal' in x for x in out), out)


class WhatMakesACardFailed(unittest.TestCase):
    def test_each_row_of_the_table_counts_or_not_as_the_design_says(self):
        counted = {'attempts', 'verdicts', 'closed', 'done_not_on_main', 'dropped'}
        for end, counts in goals.COUNTS.items():
            with self.subTest(end=end):
                self.assertEqual(goals.failed([{'number': 7, 'end': end}]), [7] if end in counted else [])
                self.assertEqual(counts, end in counted)

    def test_every_reason_the_runner_writes_for_a_parked_card_is_in_the_table(self):
        """Read as syntax, so that `parked_why=`, a dict's key and a store into the state are all seen."""
        written = set()
        for path in (ROOT / 'scripts').rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, ast.keyword) and node.arg == 'parked_why':
                    value = node.value
                elif isinstance(node, ast.Dict):
                    value = next(
                        (v for k, v in zip(node.keys, node.values) if getattr(k, 'value', None) == 'parked_why'), None
                    )
                elif isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Subscript) and getattr(t.slice, 'value', None) == 'parked_why'
                    for t in node.targets
                ):
                    value = node.value
                else:
                    continue
                if isinstance(value, ast.Constant) and isinstance(value.value, str) and value.value:
                    written.add(value.value)
        self.assertTrue({'wait', 'closed', 'blocked'} <= written, written)  # the scan sees keywords and stores alike
        self.assertEqual(sorted(w for w in written if goals.PARKED.get(w, w) not in goals.COUNTS), [])

    def test_a_card_that_waits_for_a_person_is_classed_from_its_own_state(self):
        cfg = {'max_failures': 3, 'max_review_rounds': 3}
        for state, end in (
            ({'parked': 'build', 'fails': 3}, 'attempts'),
            ({'parked': 'build', 'fails': 1, 'human_why': 'sorted again'}, 'human_why'),
            ({'parked': 'build', 'fails': 1, 'refused_lines': ['refused']}, 'refused_lines'),
            ({'parked': 'build', 'fails': 1}, 'unclassed'),
            ({'parked': 'build', 'parked_why': 'closed'}, 'pr_closed_awaiting'),
            ({'parked': 'build', 'parked_why': 'wait'}, 'wait'),
        ):
            with self.subTest(state=state):
                self.assertEqual(goals.parked_end(state, 1, cfg), end)

    def test_the_verdicts_end_is_never_shown_while_nothing_writes_it(self):
        """The review-verdict limit is not in this release: no state the kit can write ends as `verdicts`, and a state
        that names it (or the limit's count) does not make a card a failed candidate."""
        cfg = {'max_failures': 3, 'max_review_rounds': 3}
        for state in (
            {'parked': 'build', 'parked_why': 'verdicts'},
            {'parked': 'build', 'verdicts': 9, 'review_verdicts': 9},
            {'parked': 'build', 'fails': 1},
            {'parked': 'build', 'fails': 3},
            {'parked': 'spec', 'spec_fails': 3},
            {},
        ):
            with self.subTest(state=state):
                self.assertNotEqual(goals.parked_end(state, 1, cfg), 'verdicts')
        self.assertEqual(goals.failed([{'number': 1, 'end': goals.parked_end({'parked_why': 'verdicts'}, 1, cfg)}]), [])

    def test_a_card_is_counted_once_and_an_unclassed_end_is_not_counted(self):
        cards = [{'number': 3, 'end': 'attempts'}, {'number': 3, 'end': 'closed'}, {'number': 9, 'end': 'nobody-knows'}]
        self.assertEqual(goals.failed(cards), [3])

    def test_a_plan_change_and_a_wait_do_not_count(self):
        for end in ('plan_change', 'wait', 'unguarded', 'advisory', 'inherited', 'dropped_dep', 'landed', 'live'):
            self.assertEqual(goals.failed([{'number': 1, 'end': end}]), [], end)


class TheLimit(unittest.TestCase):
    def test_off_never_holds(self):
        self.assertFalse(goals.limit_reached([1, 2, 3, 4, 5], 0))

    def test_one_replan_is_held_only_when_the_second_candidate_fails(self):
        self.assertFalse(goals.limit_reached([1], 1))
        self.assertTrue(goals.limit_reached([1, 2], 1))

    def test_the_owners_allowance_moves_the_limit(self):
        self.assertFalse(goals.limit_reached([1, 2], 1, 1))
        self.assertTrue(goals.limit_reached([1, 2, 3], 1, 1))


class TheSettingsGuard(unittest.TestCase):
    """The setting is documented where it is read, with the queue's hold; its direction is set here first so that it
    cannot be turned off, or raised, without being said as a weakening."""

    def test_raising_weakens_and_zero_is_the_weakest(self):
        w = guardkeys.weakens
        self.assertEqual(w('goal_replans_max', 3, 5), 'lowers')
        self.assertEqual(w('goal_replans_max', 3, 0), 'lowers')
        self.assertEqual(w('goal_replans_max', 5, 3), '')
        self.assertEqual(w('goal_replans_max', 0, 3), '')
        self.assertEqual(w('goal_replans_max', 0, 0), '')

    def test_a_negative_number_is_read_as_zero_and_so_is_the_weakest(self):
        w = guardkeys.weakens
        self.assertEqual(w('goal_replans_max', 3, -1), 'lowers')
        self.assertEqual(w('goal_replans_max', -1, 3), '')

    def test_the_setting_is_a_whole_number_from_zero_to_fifty(self):
        from sfk import common

        def bad(v):
            return [
                x for x in common.kind_problems(dict(common.DEFAULTS, goal_replans_max=v)) if 'goal_replans_max' in x
            ]

        for v in (0, 1, 50):
            self.assertEqual(bad(v), [], v)
        for v in (-1, 51, 2.5, True, '3'):
            self.assertTrue(bad(v), v)

    def test_a_reset_of_the_counters_leaves_the_owners_goal_lines_standing(self):
        """A release that starts the counters afresh writes resets; the owner's `goal_more` and `goal_drop` are not
        counters of the card, so they survive it, and the counters ignore them."""
        from sfk import flow

        def said(body):
            return {'user': {'login': 'runner'}, 'body': body}

        comments = [
            said('Factory count: goal_more +1'),
            said('Factory attempt: fails +1'),
            said('Factory count: * reset'),
            said('Factory count: fails reset'),
            said('Factory count: goal_drop +1'),
            said('Factory count: goal_more +1'),
        ]
        self.assertEqual(goals.standing(comments, {'runner'}), (2, True))
        self.assertEqual(flow.ledger(comments, 'runner'), {})  # the counters were reset; the goal lines are no counter
        self.assertEqual(goals.standing([said('Factory count: * reset')], {'runner'}), (0, False))

    def test_a_card_that_kept_its_root_ends_the_walk(self):
        links = {'t2': 't1'}  # t1 is out of the plan, t0 with it
        self.assertEqual(goals.root_of('t2', links), ('t1', ''))
        self.assertEqual(goals.root_of('t2', links, {'t1': 't0'}), ('t0', ''))
        # the root a card recorded stands even if the plan's chain now points elsewhere (an edited `replaces`)
        self.assertEqual(goals.root_of('t2', {'t2': 't1', 't1': 'tx'}, {'t1': 't0'}), ('t0', ''))

    def test_the_chain_walk_follows_the_links(self):
        self.assertEqual(goals.root_of('c', {'c': 'b', 'b': 'a'}), ('a', ''))
        self.assertEqual(goals.root_of('a', {}), ('a', ''))


if __name__ == '__main__':
    unittest.main()
