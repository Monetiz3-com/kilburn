"""A4 (T7, T8, audit): an agent's account is never the owner, at the place the approval is used. The config check that
refuses an agent login in `owners` runs when the config loads; here it is switched off, so only the merge job's own
refusal and the record reader's stand between an agent's approval and the card landing."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
from repo_helpers import Project
from sfk import approvals, mergejob
from sfk.common import DEFAULTS

FEATURE = {
    'src/.keep': '',
}
CHECK = 'Factory check: build_checker\nthe tests pass'


def base(**kw):
    out = {'risk_policy': DEFAULTS['risk_policy'], 'owner_approval': 'every', 'owners': ['bot-review']}
    out.update(kw)
    return out


class AnAgentIsNeverTheOwner(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(mergejob, 'rule_problems', lambda cfg: [])  # the load-time check is out of the way
        p.start()
        self.addCleanup(p.stop)

    def project(self, **kw):
        from test_mergejob import FEATURE as files

        p = Project(base(**kw), files=files)
        return p, p.pr('T1', {'src/feature.txt': 'done\n'})

    def test_an_agent_login_in_owners_does_not_make_its_review_the_owners_approval(self):
        p, pr = self.project()
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)  # the checker's own approval, read as the owner's
        self.assertIn('waiting for approvals: approval: an owner', p.run()[0][0])

    def test_an_agent_login_in_approval_accounts_does_not_either(self):
        p, pr = self.project(owners=['the-owner'], approval_accounts=['bot-review'])
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        self.assertIn('waiting for approvals: approval: an owner', p.run()[0][0])

    def test_an_approval_record_whose_author_is_not_a_listed_owner_does_not_land_the_card(self):
        store = Path(tempfile.mkdtemp()) / 'records'
        applied = Path(tempfile.mkdtemp()) / 'applied'
        p, pr = self.project(approval_source='records', approval_store=str(store), approval_applied=str(applied))
        p.gh.review(pr, 'bot-review', 'APPROVED', CHECK)
        approvals.Store(store).put(
            {
                'item': approvals.item('card', 'T1'),
                'version': pr['head']['sha'],
                'value': 'approve',
                'who': 'someone-else',  # by records the owner is whoever signs in, but only the names the settings list
                'at': '2030-01-01T10:00:00Z',
                'via': 'test',
            }
        )
        self.assertIn('waiting for approvals: approval: an owner', p.run()[0][0])
        cfg = p.cfg()
        _ok, refused = approvals.read(
            approvals.Store(store),
            approvals.Applied(applied),
            cfg,
            {approvals.item('card', 'T1'): {'version': pr['head']['sha'], 'values': ['approve', 'hold']}},
        )
        self.assertIn('is not an owner', refused[0][1])


if __name__ == '__main__':
    unittest.main()
