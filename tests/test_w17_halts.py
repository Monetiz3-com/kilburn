"""W17 line 24: a second halt with the same reason is a new halt with its own press. Nothing here runs in a real
account."""

import os
import tempfile
import unittest
from pathlib import Path

import test_attacks_owner

import fake  # noqa: F401  (puts scripts/ on the path)
from sfk import decisions, mergejob
from sfk.common import halt_file


class RepeatHalt(unittest.TestCase):
    def version(self, root):
        (item,) = [i for i in decisions.halt_items(root) if i['item'].startswith('halt/team')]
        return item['version']

    def test_the_same_reason_halting_again_offers_a_press_with_a_new_version(self):
        root = Path(tempfile.mkdtemp())
        path = halt_file(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"reason": "an agent tried a push to main", "role": "builder"}')
        os.utime(path, ns=(1_000_000_000, 1_000_000_000))
        first = self.version(root)
        path.unlink()  # the owner let it go on
        path.write_text('{"reason": "an agent tried a push to main", "role": "builder"}')  # the same rule fired again
        os.utime(path, ns=(2_000_000_000, 2_000_000_000))
        self.assertNotEqual(first, self.version(root))


class RepeatHaltThroughThePass(unittest.TestCase):
    def test_a_press_for_the_first_halt_lifts_it_and_the_same_reason_again_waits_for_a_new_press(self):
        h = test_attacks_owner.Halts('test_a_halted_team_is_a_page_item_with_a_choice_in_plain_words')
        h.setUp()
        run = lambda: mergejob.machine_once(h.gh, h.p.cfg(), h.p.root, out=lambda *_: None)  # noqa: E731
        h.halt_team()
        os.utime(halt_file(h.p.root), ns=(1_000_000_000, 1_000_000_000))
        first = h.item('team')[0]['version']
        h.press('team', first)
        run()
        self.assertFalse(halt_file(h.p.root).exists())  # the press lifted it
        h.halt_team()  # the same rule fires again, with the same reason
        run()
        self.assertTrue(halt_file(h.p.root).exists())  # the old press does not lift the new halt
        self.assertNotEqual(h.item('team')[0]['version'], first)


class StaleHeldMark(unittest.TestCase):
    def test_after_going_back_the_handed_over_change_is_no_longer_said_to_be_held(self):
        import test_cutover
        from adoption import cutover

        from sfk import page

        case = test_cutover.Lander('test_it_is_labelled_once_not_every_pass')
        case.setUp()
        p = case.project(lander='old', old_queue_handover=True, old_queue_label='ready-to-merge')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        p.gh.add_issue(pr['number'], 'x', labels=())
        p.gh.review(pr, 'bot-review', 'APPROVED')
        cutover.save(p.gh, p.cfg(), p.root, {'done': [{'step': 1}]})  # the cut-over is under way: held
        case.machine(p)
        held = p.gh.status_of(pr['head']['sha'], 'factory/merge')
        self.assertTrue(held['description'].startswith('held: '))
        cutover.back(p.gh, p.cfg(), p.root, out=lambda *_: None)
        case.machine(p)  # now it goes to the old queue
        self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/merge')['description'], 'handed to the old queue')
        _, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        self.assertEqual([x for x in data['first'] if 'held' in x and 'cut-over' in x and 'change' in x], [])


if __name__ == '__main__':
    unittest.main()
