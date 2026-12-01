"""A spec is held to the code map of main when the merge job grades it: the manifest's paths and each file and
name the contract cites under Changes and Follows. Through the merge job's pass, with the real reader."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

from repo_helpers import Project, manifest

LEDGER = 'class Ledger:\n    def post(self):\n        return 1\n\n\ndef _helper():\n    return 2\n'
CODE = {
    'src/billing/ledger.py': LEDGER,
    'src/billing/big.py': ''.join('def f%d():\n    return %d\n\n\n' % (i, i) for i in range(500)),
    'docs/old/ledger.py': LEDGER,  # a byte copy: the map keeps a stub with no names
    'src/web/app.ts': 'function hidden() {\n  return 1;\n}\n\nexport function shown() {\n  return 2;\n}\n',
    'src/billing/invoice.py': 'def post_entry(x):\n    return x\n\n\ndef void_entry(x):\n    return x\n',
    'src/billing/ledger.lua': 'local M = {}\nfunction M.post(x) return x end\nreturn M\n',
}


@slow
class ASpecIsHeldToTheMap(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        self.p.main_commit('code', dict(CODE, **{'.factory/config.json': dict(conf, map='on')}))
        self.spec = manifest('T5', ['src/billing/**'], 'sh tests/acceptance/T5/test_a.sh')

    def graded(self, design='', paths=None, wave='wave-1/T5'):
        files = dict(self.spec, **{'tests/acceptance/T5/test_a.sh': 'exit 1\n'})
        if paths:
            files['docs/tasks/T5/task.json'] = dict(files['docs/tasks/T5/task.json'], paths=paths, wave_task=wave)
        if design:
            files['docs/tasks/T5/contract.md'] = '# T5\n\nWhat it does.\n\n## Design\n\n' + design
        self.p.pr('T5.s', files, msg='spec %d' % len(self.p.gh.prs))
        seen = {n: len(self.p.gh.comments(n)) for n in range(1, 6)}
        lines, _ = self.p.run()
        added = [c['body'] for n, old in seen.items() for c in self.p.gh.comments(n)[old:]]
        return ' | '.join(lines + added)

    def test_a_file_and_a_class_that_do_not_exist_are_refused_with_the_nearest_real_names(self):
        said = self.graded('### Changes\n- src/billng/invoice.py::PostEntry\n')
        self.assertIn('does not fit the code map', said)
        self.assertIn('"src/billng/invoice.py" is not a file on main; the nearest is "src/billing/invoice.py"', said)
        said = self.graded('### Follows\n- src/billing/invoice.py::post_entri\n')
        self.assertIn('"src/billing/invoice.py" has no "post_entri"; the nearest is "post_entry"', said)

    def test_a_name_in_the_file_but_not_in_its_record_is_not_refused(self):
        """The record holds top-level public names and is cut at 400: absence from it is not absence from the file."""
        for cited in (
            'src/billing/ledger.py::Ledger.post',  # a method
            'src/billing/ledger.py::_helper',  # a private helper
            'src/billing/big.py::f450',  # past the cut of the record
            'docs/old/ledger.py::Ledger',  # a copy: its original has the names
            'src/web/app.ts::hidden',  # not exported
        ):
            self.assertNotIn(
                'does not fit the code map', self.graded('### Changes\n- %s\n' % cited, ['src/**', 'docs/**']), cited
            )
        said = self.graded('### Changes\n- src/billing/ledger.py::Ledgr.post\n')  # a word that is not in the file
        self.assertIn('"src/billing/ledger.py" has no "Ledgr.post"', said)

    def test_a_folder_is_not_a_file_and_a_map_that_fails_between_questions_is_not_a_folder(self):
        from unittest import mock

        from sfk import codemap

        said = self.graded('### Follows\n- src/billing/\n')
        self.assertIn('"src/billing/" is a folder, not a file', said)
        real = codemap.ask

        def failing(root, ref, name, *a):  # the map answers the first question, then fails
            return None if name in ('file_record', 'top') else real(root, ref, name, *a)

        with mock.patch.object(codemap, 'ask', failing):
            said = self.graded('### Changes\n- src/billing/invoice.py\n')
        self.assertNotIn('a folder, not a file', said)
        self.assertIn('code map could not be built', said)  # the setting is on: refused as that, not as a folder

    def test_real_names_pass_and_adds_is_never_looked_at(self):
        said = self.graded(
            '### Changes\n- src/billing/invoice.py::post_entry\n### Adds\n- src/billing/new_thing.py::Brand\n'
        )
        self.assertNotIn('not on main', said)
        self.assertNotIn('is not a file', said)

    def test_a_language_the_reader_only_counts_says_cannot_tell_and_refuses_nothing(self):
        said = self.graded('### Changes\n- src/billing/ledger.lua::post\n')
        self.assertNotIn('not on main', said)
        self.assertIn(
            'cannot tell whether "post" is in src/billing/ledger.lua: its language is counted, not read', said
        )

    def test_the_manifests_paths_are_held_to_the_map_as_a_plans_are(self):
        said = self.graded(paths=['src/billng/**'])
        self.assertIn('does not fit the code map', said)
        self.assertIn('"src/billng/**" matches no file', said)
        plan = {
            'tasks': [
                {
                    'id': 'T5',
                    'title': 't',
                    'goal': 'g',
                    'paths': ['src/billing/export.py'],
                    'creates': ['src/billing/export.py'],
                }
            ]
        }
        self.p.main_commit('plan', {'docs/plan/wave-1.json': plan})  # the plan on main says the task makes it
        said = self.graded(paths=['src/billing/export.py'])
        self.assertIn('#2 graded', said)  # the second spec passes; the first (#1) is still the refused one
        self.assertNotIn('#2 grade failed', said)

    def test_a_card_nobody_planned_may_name_a_file_it_will_make(self):
        said = self.graded(paths=['src/billing/hotfix.py'], wave='')  # no plan task: nothing says what it creates
        self.assertIn('#1 graded', said)
        self.assertNotIn('grade failed', said)


class ASpecIsHeldToTheMapFast(unittest.TestCase):
    """The one case the fast set runs: a file and a class that do not exist are refused with the nearest real names."""

    setUp = ASpecIsHeldToTheMap.setUp
    graded = ASpecIsHeldToTheMap.graded
    test_a_file_and_a_class_that_do_not_exist_are_refused_with_the_nearest_real_names = (
        ASpecIsHeldToTheMap.test_a_file_and_a_class_that_do_not_exist_are_refused_with_the_nearest_real_names
    )


if __name__ == '__main__':
    unittest.main()
