"""a key in a pull request's title, seen while observing, is kept as a finding (the page says it) and is never
said to pass, as a key in a file is."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from test_w18_b6 import TOKEN, MachinePass


class ATitleKeyIsAFinding(MachinePass):
    __test__ = True

    def test_the_observation_names_it_and_the_finding_is_kept(self):
        p = self.observing()
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        for open_pr in p.gh.prs:
            open_pr['title'] = 'fix: rotate %s' % TOKEN
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.machine(p)
        status = p.gh.status_of(pr['head']['sha'], 'factory/observe')
        self.assertEqual(status['state'], 'failure')
        self.assertIn('privacy scan', status['description'])
        self.assertIn('PR title', status['description'])
        self.assertNotIn(TOKEN, status['description'])
        found = adopt._found_now(p.gh, p.cfg())
        self.assertEqual([f['pr'] for f in found.values()], [pr['number']])


if __name__ == '__main__':
    unittest.main()
