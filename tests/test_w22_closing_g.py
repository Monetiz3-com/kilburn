"""`factory fresh --look` says that the old agent tool's own hooks do not stop the kit's merge job, and what does, only
for a project whose agent tool has hooks of its own."""

import json
import shutil
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_w22_fs_35_look import asked, project

SAYS = "they do not stop the kit's merge job"
STOP_HOOK = json.dumps({'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'make check'}]}]}})


class OldAgentHooks(unittest.TestCase):
    def look(self, files):
        tmp, root = project(files)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        return asked(root, {'new_repo': 'no'})

    def test_a_settings_file_with_hooks_gets_the_sentence_naming_the_file_and_what_does_stop_the_job(self):
        text = self.look({'.claude/settings.json': STOP_HOOK, 'src/app.py': 'x = 1\n'})
        self.assertIn(SAYS, text)
        self.assertIn('.claude/settings.json', text)
        self.assertIn("the branch's protection, the kit's guard and the project's own checks", text)

    def test_a_project_without_such_hooks_hears_nothing_of_it(self):
        self.assertNotIn(SAYS, self.look({'.claude/settings.json': '{"model": "x"}', 'src/app.py': 'x = 1\n'}))
        self.assertNotIn(SAYS, self.look({'src/app.py': 'x = 1\n'}))


if __name__ == '__main__':
    unittest.main()
