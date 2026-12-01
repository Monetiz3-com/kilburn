"""The answer "nothing goes live here" is believed from the files and from the owner's marked record, never from a
field in the settings file; the factory lands, and practice mode runs, only where a live merge is handled."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

import factory
from freshstart import deploysigns

from fake import CFG
from sfk import approvals, common, settingschange, setupstops

FLOW = '.github/workflows/deploy.yml'


def project(sign=True):
    root = Path(tempfile.mkdtemp())
    (root / '.factory').mkdir()
    (root / '.github' / 'workflows').mkdir(parents=True)
    if sign:
        (root / FLOW).write_text('on: push\njobs:\n  go:\n    steps:\n      - run: ./deploy.sh\n')
    else:
        (root / '.github' / 'workflows' / 'ci.yml').write_text('on: push\n')
    return root


def said(root, setting, command='status'):
    (root / '.factory' / 'config.json').write_text(json.dumps(dict({'repo': 'acme/widgets'}, **setting)))
    err = io.StringIO()
    with (
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        contextlib.redirect_stderr(err),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        factory.main([command])
    return err.getvalue()


class TheAnswer(unittest.TestCase):
    def setUp(self):
        self.root = project()
        self.cfg = dict(CFG, approval_store=str(self.root / 'records'), owners=['olive'])
        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
        ):
            p.start()
            self.addCleanup(p.stop)
        approvals.make_key(self.root / 'records')
        self.real = real_owner_checks()
        self.real.__enter__()
        self.addCleanup(self.real.__exit__, None, None, None)
        self.typed = mock.patch.object(common, 'owner_asks', lambda what, name: None)
        self.typed.start()
        self.addCleanup(self.typed.stop)

    def test_the_answer_is_typed_at_a_terminal_and_a_chat_has_none(self):
        self.typed.stop()
        with mock.patch('sys.stdin', io.StringIO('')):  # not a terminal: the stand-in chat's way
            with self.assertRaises(common.FactoryError):
                deploysigns.record_deploy_no(dict(self.cfg, deploy_goes_live='no'), self.root)
        self.assertTrue(setupstops.deploy_unproven(dict(self.cfg, deploy_goes_live='no'), self.root))
        self.typed.start()

    def test_both_lines_in_the_file_prove_nothing_where_a_workflow_can_deploy(self):
        for by in ('owner', 'scan', 'file', ''):
            with self.subTest(by=by):
                out = said(self.root, {'deploy_goes_live': 'no', 'deploy_goes_live_by': by})
                self.assertIn('deploy_goes_live is no', out)
                self.assertIn('deploy.yml', out)

    def test_the_owners_marked_answer_is_taken_and_a_changed_workflow_voids_it(self):
        cfg = dict(self.cfg, deploy_goes_live='no')
        self.assertTrue(setupstops.deploy_unproven(cfg, self.root))
        deploysigns.record_deploy_no(cfg, self.root)
        self.assertEqual(setupstops.deploy_unproven(cfg, self.root), [])
        (self.root / FLOW).write_text('on: push\njobs:\n  go:\n    steps:\n      - run: terraform apply\n')
        self.assertEqual(setupstops.deploy_unproven(cfg, self.root), [FLOW])

    def test_a_no_recorded_before_files_were_left_unread_does_not_stand_over_them(self):
        cfg = dict(self.cfg, deploy_goes_live='no')
        deploysigns.record_deploy_no(cfg, self.root)
        self.assertEqual(setupstops.deploy_unproven(cfg, self.root), [])
        for i in range(5):  # code the byte budget will not reach (the workflow is read whatever the budget)
            (self.root / ('c%d.sh' % i)).write_text('echo deploy\n# ' + 'y' * 200)
        with mock.patch.object(deploysigns, 'BYTES', 1):
            left = setupstops.deploy_unproven(cfg, self.root)
            with self.assertRaises(common.FactoryError):  # and no "no" is recorded over them now
                deploysigns.record_deploy_no(cfg, self.root)
        self.assertTrue(any('more files were left' in x for x in left), left)

    def test_a_script_that_hides_its_verb_voids_the_answer_though_the_scan_no_longer_finds_it(self):
        script = self.root / 'ship.sh'
        script.write_text('#!/bin/sh\nkubectl apply -f x.yaml\n')
        cfg = dict(self.cfg, deploy_goes_live='no')
        deploysigns.record_deploy_no(cfg, self.root)
        script.write_text('#!/bin/sh\nkube""ctl apply -f x.yaml\n')  # still there, its verb hidden: the file changed
        ok, changed = setupstops.stands(cfg, self.root, setupstops.DEPLOY_ITEM)
        self.assertFalse(ok)
        self.assertIn('ship.sh', changed)
        script.unlink()  # removed: nothing was added or changed
        self.assertTrue(setupstops.stands(cfg, self.root, setupstops.DEPLOY_ITEM)[0])

    def test_a_file_that_is_removed_never_voids_the_answer_and_one_that_hides_its_verb_does(self):
        cfg = dict(self.cfg, deploy_goes_live='no')
        deploysigns.record_deploy_no(cfg, self.root)
        flow = self.root / FLOW
        text = flow.read_text()
        flow.write_text(text.replace('deploy', 'dep' + '"loy"'))  # still there, its verb hidden: the file changed
        self.assertTrue(setupstops.deploy_unproven(cfg, self.root))
        flow.write_text(text)
        self.assertEqual(setupstops.deploy_unproven(cfg, self.root), [])
        flow.unlink()  # the administrator removed it, the scan is empty now: nothing was added or changed
        self.assertEqual(setupstops.deploy_unproven(cfg, self.root), [])

    def test_an_empty_scan_and_no_answer_on_record_is_taken(self):
        (self.root / FLOW).unlink()
        self.assertEqual(setupstops.deploy_unproven(dict(self.cfg, deploy_goes_live='no'), self.root), [])

    def test_an_unmarked_or_forged_record_is_not_the_owners(self):
        from freshstart import deploysigns

        cfg = dict(self.cfg, deploy_goes_live='no')
        rec = {
            'item': setupstops.DEPLOY_ITEM,
            'version': deploysigns.digest(self.root),
            'value': 'approve',
            'who': 'olive',
            'at': common.fmt(common.now()),
            'via': 'local',
        }
        store = approvals.Store(self.root / 'records')
        store.put(rec)
        self.assertTrue(setupstops.deploy_unproven(cfg, self.root))
        store.put(dict(rec, at=common.fmt(common.now() + timedelta(seconds=1)), mark='0' * 64))
        self.assertTrue(setupstops.deploy_unproven(cfg, self.root))

    def test_no_signs_and_no_is_taken(self):
        root = project(sign=False)
        self.assertEqual(setupstops.deploy_unproven(dict(self.cfg, deploy_goes_live='no'), root), [])

    def test_an_agent_cannot_record_the_answer(self):
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': '1'}):
            with self.assertRaises(common.FactoryError):
                deploysigns.record_deploy_no(self.cfg, self.root)


class TheLander(unittest.TestCase):
    def test_the_factory_does_not_become_the_lander_with_a_live_merge_unhandled(self):
        root = project()
        main = {'repo': 'acme/widgets', 'lander': 'old'}
        for body, refused in (
            ({'lander': 'factory'}, True),
            ({'lander': 'factory', 'deploy_handling': 'the team gates it'}, False),
            ({'lander': 'old'}, False),
            ({'lander': 'factory', 'deploy_goes_live': 'unsure'}, True),
        ):
            with self.subTest(body=body):
                out = settingschange.check(dict(main, **body), root, None, main, main)
                self.assertEqual(any('lander is factory' in p for p in out), refused, out)
        quiet = project(sign=False)
        self.assertFalse(
            any(
                'lander is factory' in p
                for p in settingschange.check(dict(main, lander='factory'), quiet, None, main, main)
            )
        )

    def test_practice_mode_is_refused_while_a_merge_may_go_live(self):
        self.assertIn('mode is practice', said(project(), {'mode': 'practice'}))
        self.assertIn('mode is practice', said(project(sign=False), {'mode': 'practice', 'deploy_goes_live': 'unsure'}))
        self.assertNotIn('mode is practice', said(project(sign=False), {'mode': 'practice'}))
        self.assertNotIn('mode is practice', said(project(), {'mode': 'real'}))


if __name__ == '__main__':
    unittest.main()
