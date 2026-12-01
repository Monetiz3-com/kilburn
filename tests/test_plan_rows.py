"""K1-5: two PRs that each change a different task's plan file never conflict (real Git)."""

import unittest

from helpers import repo_with_origin
from repo_helpers import git_, write


def row(tid, status):
    return 'Phase: 7\nId: %s\nTask: t\nStatus: %s\nDone when: d\n' % (tid, status)


class PlanRows(unittest.TestCase):
    def test_two_prs_changing_different_plan_files_merge_in_either_order(self):
        _, root = repo_with_origin()
        write(root, {'docs/plan/FK-001.md': row('FK-001', 'open'), 'docs/plan/FK-002.md': row('FK-002', 'open')})
        git_(root, 'add', '-A')
        git_(root, 'commit', '-q', '-m', 'plan')
        base = git_(root, 'rev-parse', 'HEAD')
        heads = []
        for tid in ('FK-001', 'FK-002'):
            git_(root, 'checkout', '-q', '-b', tid, base)
            write(root, {'docs/plan/%s.md' % tid: row(tid, 'done')})
            git_(root, 'commit', '-q', '-am', tid)
            heads.append(git_(root, 'rev-parse', 'HEAD'))
        for order in (heads, heads[::-1]):
            git_(root, 'checkout', '-q', '-B', 'main2', base)
            for h in order:
                git_(root, 'merge', '-q', '--no-edit', h)  # raises on a conflict
            for tid in ('FK-001', 'FK-002'):
                self.assertIn('Status: done', (root / ('docs/plan/%s.md' % tid)).read_text())


if __name__ == '__main__':
    unittest.main()
