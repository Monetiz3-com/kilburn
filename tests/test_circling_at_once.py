"""Sightings of one failure noted by cards handled at once (the runner's pass runs cards in threads) are all kept:
each note reads the mark, adds its card and writes it back, and two notes in between each other lost one card, so a
cause behind several cards could go unseen and no repair card was opened."""

import copy
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake  # noqa: F401  (puts scripts/ on the import path)
from fake import CFG, FakeGitHub
from sfk import circle, page


class SlowGitHub(FakeGitHub):
    def comments(self, n):  # a real read takes time: room for another thread's note in between
        got = super().comments(n)
        time.sleep(0.02)
        return got


class NotesAtOnce(unittest.TestCase):
    def test_every_card_of_a_pass_is_kept(self):
        gh, cfg, root = SlowGitHub(), copy.deepcopy(CFG), Path(tempfile.mkdtemp())
        gh.add_issue(99, 'The page', labels=('factory-page',))
        with mock.patch.object(page, 'page_issue', lambda root, cfg: 99):
            go = threading.Barrier(8)

            def one(card):
                go.wait()
                circle.note(gh, cfg, root, card, '[fl:00000001]', 'FAIL test_export')

            threads = [threading.Thread(target=one, args=(c,)) for c in range(1, 9)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            seen = circle.sightings(gh, cfg, root)
        self.assertEqual(sorted(seen['[fl:00000001]']['cards'], key=int), [str(c) for c in range(1, 9)])


if __name__ == '__main__':
    unittest.main()
