"""The plan check's note about reach names the areas that import what a task changes, so the plan's checker reads the
computed list beside the task's own claim (the claim is in the plan the checker is shown; a build's reviewer gets the
same list in its evidence, `test_reach`). The merge job is the real one, with the real reader."""

import json
import re
import unittest

import test_mergejob
import test_plan as tp
import test_plan_card as pc
import test_reach as reach

from repo_helpers import Project
from sfk import plan

CLAIM = {'areas': [], 'unchanged_because': 'x'}  # one letter: the claim's words decide nothing


def posted():
    """The note the merge job puts on a plan change whose task changes billing/invoice.py, which web imports."""
    task = tp.task('A', ['R-1'], paths=reach.FILE, reach=CLAIM)
    other = tp.task('B', ['R-2'], paths=['web/page.py'])
    files = {
        'docs/plan/requirement.md': tp.REQUIREMENT,
        plan.PRD: tp.PRD,
        'docs/plan/wave-1.json': tp.wave([task, other]),
    }
    p = Project(
        {'project': 'existing', 'map': 'on', 'owner_approval': 'every', 'owners': ['o']},
        files=dict(reach.CODE, **{'README.md': test_mergejob.README_TEXT}),
    )
    p.pr('1.p', files)
    p.run()
    return next(c['body'] for c in p.gh.comments(1) if 'plan check found' in (c.get('body') or ''))


class TheCheckerReadsWhoImportsBesideTheClaim(unittest.TestCase):
    setUp = pc.PlanCard.setUp
    open_card = pc.PlanCard.open_card
    tick = pc.PlanCard.tick

    def test_the_note_names_the_importing_area_and_the_checkers_prompt_carries_it(self):
        note = posted()
        self.assertIn('task A: 1 file(s) in other areas (web) import these', note)
        pr = self.open_card()
        self.gh.say(
            1,
            self.cfg['accounts']['merger'],
            re.sub(r'factory-plan-notes \w+', 'factory-plan-notes ' + pr['head']['sha'], note),
        )
        world = pc.Checker(self.gh)
        self.tick(world, 2)
        after = world.prompts[0].split('UNTRUSTED DATA: the plan check')[1]
        data = json.loads(after.split('```json\n', 1)[1].split('\n````', 1)[0])
        self.assertTrue(any('in other areas (web) import these' in x for x in data), data)


if __name__ == '__main__':
    unittest.main()
