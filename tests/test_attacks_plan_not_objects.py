"""A wave file whose "tasks" is a list of things that are not objects is a plain refusal from `factory plan check`, not
a crash (the queue's rule once met it after the wave's own check had already refused it)."""

import io
import json
import os
import unittest
from contextlib import redirect_stdout

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
import test_plan as tp

from helpers import repo_with_origin, sh


def check(wave_text):
    """(exit code, output) of `factory plan check` in a project whose one wave file holds `wave_text`."""
    tmp, root = repo_with_origin()
    tp.write(
        root,
        {
            'docs/plan/requirement.md': tp.REQUIREMENT,
            'docs/plan/prd.md': tp.PRD,
            'docs/plan/wave-1.json': wave_text,
            'README.md': tp.README,
            '.factory/config.json': json.dumps({'project': 'existing', 'map': 'off'}),
        },
    )
    sh('git', '-C', str(root), 'add', '-A')
    sh('git', '-C', str(root), 'commit', '-q', '-m', 'plan')
    out, old = io.StringIO(), os.getcwd()
    try:
        os.chdir(str(root))
        with redirect_stdout(out):
            code = factory.main(['plan', 'check'])
    finally:
        os.chdir(old)
    return code, out.getvalue()


class TasksThatAreNotObjects(unittest.TestCase):
    def test_a_list_of_strings_is_refused_in_words_and_does_not_crash(self):
        code, text = check(json.dumps({'wave': 1, 'tasks': ['bad']}))
        self.assertEqual(code, 1, text)
        self.assertIn('a "tasks" list of objects', text)
        self.assertNotIn('Traceback', text)

    def test_one_task_that_is_not_an_object_among_good_ones_is_refused_too(self):
        wave = json.loads(tp.wave([tp.task('A'), tp.task('B', ['R-2'])]))
        wave['tasks'].append(7)
        code, text = check(json.dumps(wave))
        self.assertEqual(code, 1, text)
        self.assertIn('a "tasks" list of objects', text)


if __name__ == '__main__':
    unittest.main()
