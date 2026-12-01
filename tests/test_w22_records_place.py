"""A new home's yes when the old project's settings on main name no records folder: the owner names a place for this
run (`--records`), outside every repository and inside a `.factory-records` folder; it is held in memory only, so a run
that is not given it again refuses, and the old repository is not changed."""

import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_21 as base
from freshstart import recordsplace

from sfk import approvals


class Place(unittest.TestCase):
    def setUp(self):
        self.c = base.Carrying('test_a_wrong_typed_name_creates_nothing')
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)
        self.addCleanup(approvals.FIRST.clear)
        cfg = dict(
            self.c.cfg, approval_store='', approval_public_key=''
        )  # main's file says no records folder, as written
        (self.c.root / '.factory' / 'config.json').write_text(json.dumps(cfg))
        for args in (['add', '-A', '-f'], ['commit', '-q', '-m', 'no records'], ['push', '-q', 'origin', 'main']):
            base.sh('git', '-C', str(self.c.root), '-c', 'user.name=t', '-c', 'user.email=t@t', *args)
        self.c.cfg = cfg
        self.place = recordsplace.proposed(self.c.home)

    def old_project(self):
        return subprocess.run(
            ['git', '-C', str(self.c.root), 'status', '--porcelain', '--ignored'], capture_output=True, text=True
        ).stdout

    def test_with_no_place_named_the_yes_says_the_two_ways_first_and_changes_nothing(self):
        before = self.old_project()
        code, out, err = self.c.yes(self.c.name(), from_main=True)
        self.assertEqual(code, 1)
        self.assertIn('Two ways: name a place now', err)
        self.assertIn(str(self.place), err)
        self.assertIn('run `factory setup` in the old project once', err)
        self.assertFalse(self.c.home.exists())
        self.assertEqual(self.old_project(), before)

    def test_a_named_place_keeps_the_yes_the_new_home_is_made_and_the_old_project_is_not_changed(self):
        before = self.old_project()
        code, out, err = self.c.yes(self.c.name(), extra=('--records', str(self.place)), from_main=True)
        self.assertEqual(code, 0, out + err)
        self.assertTrue(list(self.place.glob('*')), 'the yes is a record in the place')
        added = set(self.old_project().splitlines()) - set(before.splitlines())
        self.assertEqual(added, set())  # nothing written, tracked or not: the note of the push is in the place
        self.assertEqual(self.c.state()[:0], '')  # the take-over record is there for the steps
        self.assertTrue((self.c.home / '.git').is_dir())

    def test_the_place_is_not_remembered_a_run_without_it_is_told_to_give_it_again(self):
        self.c.yes(self.c.name(), extra=('--records', str(self.place)), from_main=True)
        approvals.FIRST.clear()  # a later run: nothing is held in memory
        code, out, err = self.c.yes(self.c.name(), from_main=True)
        self.assertEqual(code, 1)
        self.assertIn('not remembered: give it again to go on, with --records PLACE', err)

    def test_the_place_must_be_in_a_records_folder_outside_every_repository_and_not_in_either_folder(self):
        c = self.c
        for bad, words in (
            (c.tmp / 'records', 'inside a folder named .factory-records'),
            (c.root / '.factory-records' / 'x', 'inside the old project or the new home'),
            (c.home / '.factory-records' / 'x', 'inside the old project or the new home'),
        ):
            code, out, err = c.yes(c.name(), extra=('--records', str(bad)), from_main=True)
            self.assertEqual(code, 1)
            self.assertIn(words, err)
        base.sh('git', '-C', str(c.tmp), 'init', '-q', str(c.tmp / 'other'))
        code, out, err = c.yes(
            c.name(), extra=('--records', str(c.tmp / 'other' / '.factory-records' / 'x')), from_main=True
        )
        self.assertIn('outside every git repository', err)
        self.assertFalse(c.home.exists())

    def test_the_folder_itself_a_place_with_records_and_a_place_others_can_write_are_refused(self):
        c = self.c
        folder = c.tmp / '.factory-records'
        folder.mkdir()
        for place, words in (
            (folder, 'not .factory-records itself'),
            (folder / 'p' / 'approvals', 'already holds records'),
            (c.tmp / 'open' / '.factory-records' / 'p', 'can be written by other accounts'),
        ):
            if 'holds' in words:
                place.mkdir(parents=True)
                (place / 'a-record').write_text('x')
            if 'other accounts' in words:
                place.parent.mkdir(parents=True)
                place.parent.chmod(0o777)
            code, out, err = c.yes(c.name(), extra=('--records', str(place)), from_main=True)
            self.assertEqual(code, 1)
            self.assertIn(words, err)
            self.assertFalse(c.home.exists())
        # a resume of this take-over may use a place that holds its own record
        again = folder / 'p2' / 'approvals'
        self.assertEqual(c.yes(c.name(), extra=('--records', str(again)), from_main=True)[0], 0)
        approvals.FIRST.clear()
        self.assertEqual(c.yes(c.name(), extra=('--records', str(again)), from_main=True)[0], 0)

    def test_settings_that_name_no_owner_take_the_login_typed_and_go_on(self):
        c = self.c
        body = {k: v for k, v in c.cfg.items() if k != 'owners'}  # an older install's settings: no owners
        (c.root / '.factory' / 'config.json').write_text(json.dumps(body))
        for args in (['add', '-A', '-f'], ['commit', '-q', '-m', 'no owners'], ['push', '-q', 'origin', 'main']):
            base.sh('git', '-C', str(c.root), '-c', 'user.name=t', '-c', 'user.email=t@t', *args)
        c.cfg = body
        code, out, err = c.yes(c.name(), extra=('--records', str(self.place)), from_main=True, login='olive')
        self.assertEqual(code, 0, out + err)  # not "  is not an owner": the login typed is the one that says the yes
        self.assertTrue(list(self.place.glob('*')))

    def test_naming_a_place_when_main_already_names_one_is_refused(self):
        args = mock.Mock(records=str(self.place))
        with mock.patch.object(approvals, 'open_store', return_value=(object(), None)):
            with self.assertRaises(recordsplace.FactoryError) as e:
                recordsplace.hold(args, self.c.root, self.c.cfg, self.c.home, input)
        self.assertIn('already name a records folder', str(e.exception))
        self.assertEqual(approvals.FIRST, {})

    def test_the_proposed_place_is_the_one_set_up_names_for_a_project_of_that_folder(self):
        from onboarding import wizard

        home = self.c.home
        self.assertEqual(
            (home / '..' / '.factory-records' / home.name / 'approvals').resolve(), recordsplace.proposed(home)
        )
        self.assertIn('../.factory-records/%s/approvals', Path(wizard.__file__).read_text())  # set-up's own form


if __name__ == '__main__':
    unittest.main()
