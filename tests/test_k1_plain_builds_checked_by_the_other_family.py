"""K-1 (the correction of KI-13): one plain setting makes the other model family check a plain build. Setting
`jobs.checker.side` to the planning side does it too, but it moves the checks of specs, and it puts the check and the
review of a risky build on one side, which then needs a second reviewer account: the gap this one setting for plain
builds alone closes. The default is today's (the building side checks a plain build); the cost of the switch is one
more run on the other family's subscription for each plain build."""

import unittest

from fake import CFG, FakeGitHub
from sfk import flow, runner
from sfk.common import DEFAULTS, side_of

CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'
SETTING = 'plain_builds_checked_by_other_family'


class PlainBuildsAreCheckedByTheOtherFamily(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()

    def card(self, labels=()):
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review') + tuple(labels))
        self.gh.land_spec(1)
        pr = self.gh.open_pr(1)
        self.gh.set_checks(pr['head']['sha'])

    def decided(self, **settings):
        cfg = dict(CFG, **settings)
        return cfg, flow.decide(flow.facts(self.gh, cfg, self.gh.issue(1), self.gh.me), cfg)

    def test_the_default_is_todays_the_building_side_checks_a_plain_build(self):  # the control
        self.assertIs(DEFAULTS[SETTING], False)
        self.card()
        cfg, d = self.decided()
        self.assertEqual(d['run'], 'build_checker')
        self.assertNotIn('family', d)
        self.assertEqual(runner.run_side(cfg, d), side_of(cfg, 'build_checker'))

    def test_with_the_setting_the_other_family_checks_a_plain_build(self):
        self.card()
        cfg, d = self.decided(**{SETTING: True})
        self.assertEqual((d['run'], d.get('family')), ('build_checker', 'other'))
        side = side_of(cfg, 'build_checker')
        self.assertEqual(runner.run_side(cfg, d), cfg['other_family'][side])
        self.assertNotEqual(cfg['models'][runner.run_side(cfg, d)], cfg['models'][side_of(cfg, 'builder')])

    def test_a_risky_build_is_not_changed_by_it(self):  # the control: its other family is the review, as today
        self.card(labels=(CFG['risk_labels'][0],))
        cfg, d = self.decided(**{SETTING: True})
        self.assertEqual(d['run'], 'build_checker')
        self.assertNotIn('family', d)

    def test_the_checks_of_specs_are_not_changed_by_it(self):  # the control: `jobs.checker.side` would move them
        self.assertEqual(side_of(dict(CFG, **{SETTING: True}), 'spec_checker'), side_of(CFG, 'spec_checker'))

    def test_the_switch_is_a_guard_that_is_stronger_when_on(self):
        from projectasks import guardkeys

        self.assertEqual(guardkeys.weakens(SETTING, True, False), 'lowers')  # turning it off weakens a check
        self.assertEqual(guardkeys.weakens(SETTING, False, True), '')


if __name__ == '__main__':
    unittest.main()
