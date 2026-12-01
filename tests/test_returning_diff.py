"""A card whose work goes back to what it was two attempts ago is parked, with the attempts named in plain words
(through the runner's own pass, with a scripted builder that rewrites one file back and forth)."""

import json
import unittest

import test_circling as base

from sfk import flow


class Returning(unittest.TestCase):
    setUp, tick, failing_card = base.Circling.setUp, base.Circling.tick, base.Circling.failing_card

    def launch_with(self, trees):
        """A builder that pushes a new head holding the next tree of `trees`, whose checks fail."""
        heads = iter('%040x' % i for i in range(500, 600))
        files = iter(trees)

        def launch(cfg, role, text, cwd, log_dir):
            self.started.append(role)
            if role == 'builder':
                head = next(heads)
                self.gh.push(self.gh.prs_for_branch(flow.branch(1))[-1], head, tree=next(files))
                self.gh.set_checks(head, 'failure')
            return True, None

        self.launch = launch

    def card_state(self):
        found = [c for c in self.gh.comments_[1] if 'factory-state' in c['body']]
        return json.loads(found[-1]['body'].split('factory-state ', 1)[1].split(' -->')[0])

    def start(self):
        self.failing_card(1)
        self.gh.push(self.gh.prs_for_branch(flow.branch(1))[-1], '1' * 40, tree='tree-A')  # the first build's files

    def test_files_that_go_back_to_what_they_were_two_attempts_ago_park_the_card(self):
        self.start()
        self.launch_with(['tree-B', 'tree-A', 'tree-C'])
        out = []
        for _ in range(4):
            out += self.tick()
        state = self.card_state()
        self.assertEqual(state.get('parked'), 'build', out)
        said = ' '.join(c['body'] for c in self.gh.comments_[1])
        self.assertIn('back to exactly what it was two attempts ago', said)
        self.assertEqual(self.started.count('builder'), 2)  # no third attempt was started

    def test_files_that_keep_changing_are_not_parked(self):
        self.start()
        self.launch_with(['tree-B', 'tree-C', 'tree-D'])
        for _ in range(3):
            self.tick()
        said = ' '.join(c['body'] for c in self.gh.comments_[1])
        self.assertNotIn('back to exactly what it was', said)
        self.assertEqual(self.card_state()['trees'], ['tree-A', 'tree-B', 'tree-C'])  # it kept the last three


if __name__ == '__main__':
    unittest.main()
