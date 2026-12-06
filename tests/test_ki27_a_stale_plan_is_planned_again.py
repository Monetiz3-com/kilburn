"""KI-27: when the account changed since the plan, the apply is refused and the kept plan dropped, and the kit now makes
the new plan itself, on the pull request, for the owner to read and press: the old yes does not cover it (a yes is for
one plan's hash). Where it cannot (the new plan is the same one, or none can be made) the old words stand."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_infra_apply as base
from infra import apply as infra_apply
from infra import page as infra_page
from infra import words

PLAN = (  # a plan that differs each time it is made, as a plan of a moved account does
    'n=$(cat "%(c)s.n" 2>/dev/null || echo 0); echo $((n+1)) > "%(c)s.n"; '
    'printf \'{"made": 1, "changed": %%s}\' "$n" > "$FACTORY_INFRA_PLAN"'
)


class AStalePlanIsPlannedAgain(unittest.TestCase):
    setUp_ = base.Applied.setUp
    machine = base.Applied.machine
    press = base.Applied.press
    approve = base.Applied.approve
    change = base.Applied.change
    land = base.Applied.land
    lines = base.Applied.lines
    status = base.Applied.status

    def setUp(self):
        self.setUp_()
        cfg = json.loads((self.p.root / '.factory/config.json').read_text())
        cfg['infra_plan_cmd'] = PLAN % {'c': str(self.code)}
        self.p.main_commit('a plan that differs each time', {'.factory/config.json': cfg})

    def kept(self, h):
        return (self.p.root / '.factory/infra' / h / 'plan.bin').exists()

    def plans(self):
        return [x[2] for x in infra_page.plans(self.p.gh, self.p.cfg(), 1) if x[0] == 'plan']

    def test_after_a_stale_apply_the_new_plan_is_made_kept_and_put_to_the_owner(self):
        old = self.approve()
        self.code.write_text('3')  # the account moved: the apply answers "stale"
        sha = self.land()
        self.machine()
        self.assertEqual(len(self.lines('apply')), 1)
        new = self.plans()[-1]
        self.assertNotEqual(new, old)  # a plan of its own
        self.assertTrue(self.kept(new))  # kept for the apply, once it is pressed
        self.assertFalse(self.kept(old))  # the stale one is gone
        said = self.status(sha)['description']
        self.assertIn(new[:12], said)
        self.assertIn('needs your yes', said)
        self.assertNotIn('make the change again', said)

    def test_the_old_yes_does_not_cover_the_new_plan_and_nothing_is_applied_until_it_is_pressed(self):
        self.approve()
        self.code.write_text('3')
        self.land()
        self.machine()
        for _ in range(2):
            self.machine()
        self.assertEqual(len(self.lines('apply')), 1)  # not applied again without a new press

    def test_a_press_of_the_new_plan_applies_it(self):
        self.approve()
        self.code.write_text('3')
        sha = self.land()
        self.machine()
        new = self.plans()[-1]
        (item,) = [i for i in infra_page.items(self.p.gh, self.p.cfg(), self.p.root) if i['version'] == new]
        self.press(item['item'], new)  # the page offers the new plan, and its yes is the owner's
        self.code.write_text('0')
        self.machine()
        self.assertEqual(len(self.lines('apply')), 2)
        self.assertEqual(self.status(sha)['state'], 'success')

    def test_where_no_new_plan_can_be_made_the_old_words_stand_and_the_kept_plan_is_still_dropped(self):
        h = self.approve()
        self.code.write_text('3')
        sha = self.land()
        from unittest import mock

        from infra import run

        with mock.patch.object(run, 'made', side_effect=run.Unboxed(words.NO_WRAPPER)):
            self.machine()
        self.assertIn(words.MOVED, self.status(sha)['description'])
        self.assertFalse(self.kept(h))
        self.assertTrue(infra_apply.STALE)

    def stale_tick(self, patcher=None):
        """The landed change whose apply answers stale, then one tick of the machine (under `patcher`, when given)."""
        self.approve()
        self.code.write_text('3')
        sha = self.land()
        self.before = len(self.plans())  # the plan comments there are when the stale apply comes
        if patcher:
            with patcher:
                self.machine()
        else:
            self.machine()
        return sha

    def test_a_halt_runs_no_plan_and_the_old_words_stand(self):
        from unittest import mock

        from sfk import halts

        sha = self.stale_tick(mock.patch.object(halts, 'agents_held', lambda cfg, root: 'the landing halt stands'))
        self.assertEqual(len(self.lines('apply')), 1)
        self.assertEqual(len(self.plans()), self.before)  # no plan was made while a halt stood
        self.assertIn(words.MOVED, self.status(sha)['description'])

    def test_a_plan_the_lint_refuses_is_not_put_and_the_refusal_is_said(self):
        from unittest import mock

        from infra import run

        sha = self.stale_tick(mock.patch.object(run, 'reasons', lambda root, cfg, sha: ['a data store is named']))
        self.assertEqual(len(self.plans()), self.before)
        self.assertIn('a data store is named', self.status(sha)['description'])


class AConstantPlan(unittest.TestCase):
    """The plan does not change when it is made again, and the apply always answers stale: one plan, one apply."""

    setUp = base.Applied.setUp
    machine = base.Applied.machine
    press = base.Applied.press
    approve = base.Applied.approve
    change = base.Applied.change
    land = base.Applied.land
    lines = base.Applied.lines
    status = base.Applied.status

    def test_four_ticks_make_one_plan_comment_and_one_apply_and_say_the_old_words(self):
        self.approve()
        self.code.write_text('3')
        sha = self.land()
        for _ in range(4):
            self.machine()
        marks = [x for x in infra_page.plans(self.p.gh, self.p.cfg(), 1) if x[0] == 'plan']
        self.assertEqual(len(marks), 1)  # no second plan comment: the same plan is not put again
        self.assertEqual(len(self.lines('apply')), 1)  # and the old yes never covers a second try
        self.assertIn(words.MOVED, self.status(sha)['description'])


if __name__ == '__main__':
    unittest.main()
