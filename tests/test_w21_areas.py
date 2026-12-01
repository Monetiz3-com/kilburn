"""A wave may name several areas, and a task is inside the wave when each of its paths is inside one of them
(through `factory plan check`, the command a person runs)."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_plan as tp
from test_attacks_plan_not_objects import check


def wave(areas_key, areas, *paths):
    tasks = [tp.task('A', ['R-1'], paths=[paths[0]]), tp.task('B', ['R-2'], paths=list(paths[1:]) or [paths[0]])]
    w = json.loads(tp.wave(tasks))
    w[areas_key] = areas
    return json.dumps(w)


class SeveralAreas(unittest.TestCase):
    def test_tasks_in_two_named_areas_pass(self):
        code, text = check(wave('areas', ['src/billing', 'src/web'], 'src/billing/a.py', 'src/web/b.py'))
        self.assertNotIn('outside the wave', text)

    def test_a_path_outside_every_named_area_is_refused_naming_them_all(self):
        code, text = check(wave('areas', ['src/billing', 'src/web'], 'src/billing/a.py', 'src/other/b.py'))
        self.assertEqual(code, 1, text)
        self.assertIn("outside the wave's area src/billing, src/web", text)

    def test_one_area_as_a_string_is_still_read(self):
        code, text = check(wave('area', 'src/billing', 'src/billing/a.py', 'src/web/b.py'))
        self.assertIn("outside the wave's area src/billing", text)

    def test_a_list_that_is_empty_or_holds_a_non_path_is_refused(self):
        for bad in ([], [3], ['../x']):
            with self.subTest(bad):
                code, text = check(wave('areas', bad, 'src/billing/a.py'))
                self.assertIn('is a folder inside the project, written as a path', text)


if __name__ == '__main__':
    unittest.main()
