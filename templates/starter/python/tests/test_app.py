import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

import app  # noqa: E402


class Greeting(unittest.TestCase):
    def test_greets_by_name(self):
        self.assertEqual(app.greeting('world'), 'Hello, world!')
