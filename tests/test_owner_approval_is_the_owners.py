"""A chat cannot give the owner's approval: the forward commands need a terminal and the typed name, a record needs
the mark of the owner's command, and the honest limit is said in the same words in three places."""

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from test_w17_owner_commands import NoButtons

from sfk import approvals, common
from sfk.common import fmt, now

FORWARD = (
    ['approve-local', '--item', 'card/1', '--version', 'x' * 12, '--value', 'approve'],
    ['cutover'],
    ['release-card', '1'],
    ['resume'],
)


def main(argv, typed=None, terminal=False):
    out = io.StringIO()
    with (
        _paths.real_owner_checks(),
        mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: terminal)),
        mock.patch('builtins.input', lambda prompt='': typed),
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(out),
    ):
        return factory.main(argv), out.getvalue()


class Owner(NoButtons):
    def setUp(self):
        super().setUp()
        self.addCleanup(mock.patch.stopall)
        xdg = tempfile.mkdtemp()
        mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': xdg}).start()
        approvals.make_key(self.store)
        self.item = self.page()

    def approve_typed(self, item, version, typed, value='approve'):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.p.root)}):
            return main(['approve-local', '--item', item, '--version', version, '--value', value], typed, True)

    def record(self):
        (rec,) = self.records()
        return rec

    def test_no_terminal_refuses_each_forward_command(self):
        for argv in FORWARD:
            with self.subTest(argv=argv):
                code, text = main(argv)
                self.assertNotEqual(code, 0)
                self.assertIn(common.CHAT_SAYS, text)

    def test_stopping_commands_need_no_terminal(self):
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.p.root)}):
            code, text = main(['halt'])
        self.assertNotIn(common.CHAT_SAYS, text, text)

    def test_the_owner_types_the_items_name(self):
        i = self.item
        code, text = self.approve_typed(i['item'], i['version'], 'y')
        self.assertNotEqual(code, 0)
        self.assertEqual(self.records(), [])
        code, text = self.approve_typed(i['item'], i['version'], i['item'])
        self.assertEqual(code, 0, text)
        self.assertTrue(self.record()['mark'])

    def test_a_version_not_on_the_page_is_refused(self):
        code, text = self.approve_typed(self.item['item'], 'f' * 40, self.item['item'])
        self.assertNotEqual(code, 0)
        self.assertEqual(self.records(), [])

    def put(self, rec):
        f = next(self.store.rglob('*.json'))
        f.chmod(0o644)
        f.unlink()
        approvals.Store(f.parent).put(rec)

    def refused(self):
        with _paths.real_owner_checks():
            cfg = self.p.cfg()
            store, ledger = approvals.open_store(cfg, self.p.root)
            it = self.item
            _, bad = approvals.read(store, ledger, cfg, {it['item']: {'version': it['version'], 'values': ['approve']}})
        return ' '.join(why for _, why in bad)

    def test_unmarked_wrongly_marked_and_replayed_records_are_refused(self):
        i = self.item
        self.approve_typed(i['item'], i['version'], i['item'])
        good = self.record()
        self.assertEqual(self.refused(), '')
        for name, rec in (
            ('unmarked', {k: v for k, v in good.items() if k != 'mark'}),
            ('rewritten time', dict(good, at='2099-01-01T00:00:00Z')),
            ('rewritten strength', dict(good, via='local')),
            ('wrongly marked', dict(good, mark='0' * 64)),
            ('replayed on a new version', dict(good, version='9' * 40)),
        ):
            with self.subTest(name):
                self.put(rec)
                self.assertIn("not made by the owner's command", self.refused())
                self.put(good)

    def test_a_pause_that_stops_needs_no_mark_but_the_same_word_on_a_pace_or_an_order_does(self):
        def rec(item, value):
            return {
                'item': item,
                'version': '1',
                'value': value,
                'who': 'o',
                'at': fmt(now()),
                'via': 'local',
            }

        for item, value, stops in (
            ('control/team', 'pause', True),
            ('control/card:3', 'pause', True),
            ('control/halt', 'halt', True),
            ('card/3', 'hold', True),
            ('control/pace', 'pause', False),
            ('control/first:3', 'pause', False),
            ('control/other:3', 'pause', False),
            ('control/pace', 'halt', False),
            ('card/3', 'pause', False),
        ):
            with self.subTest(item=item, value=value):
                self.assertEqual(approvals.stops(rec(item, value)), stops)
                with _paths.real_owner_checks():
                    why = approvals.mark_problem(rec(item, value), {}, self.store)
                self.assertEqual(why, '' if stops else approvals.NOT_OWNERS)

    def test_an_unmarked_pause_does_not_lift_the_owners_pace_or_first_or_other(self):
        from management import controls

        root = Path(tempfile.mkdtemp())
        cfg = dict(self.p.cfg(), approval_store=str(root / 'records'), owners=['olive'], approval_public_key='')
        approvals.make_key(root / 'records')
        with _paths.real_owner_checks():
            controls.press(cfg, root, 'pace', ['1'])
            controls.press(cfg, root, 'first', ['3'])
            controls.press(cfg, root, 'other', ['4'])
            before = controls.in_force(cfg, root)
            self.assertEqual(
                {k: before[k] for k in ('pace', 'first:3', 'other:4')},
                {'pace': 'max-1', 'first:3': 'first', 'other:4': 'other'},
            )
            store, _ = approvals.open_store(cfg, root)
            for scope in ('pace', 'first:3', 'other:4'):
                store.put(
                    {
                        'item': 'control/' + scope,
                        'version': '99',
                        'value': 'pause',
                        'who': 'olive',
                        'at': '2099-01-01T00:00:00Z',
                        'via': 'local',
                    }
                )
            self.assertEqual(controls.in_force(cfg, root), before)  # the sealed orders stand
            controls.press(cfg, root, 'pause', [])  # a real stop works with no mark
            self.assertEqual(controls.in_force(cfg, root)['team'], 'pause')

    def put_unmarked(self, root, cfg, item, value, minutes, version='99'):
        from datetime import timedelta

        store, _ = approvals.open_store(cfg, root)
        at = fmt(now() + timedelta(minutes=minutes))
        store.put({'item': item, 'version': version, 'value': value, 'who': 'olive', 'at': at, 'via': 'local'})

    def project(self):
        root = Path(tempfile.mkdtemp())
        cfg = dict(self.p.cfg(), approval_store=str(root / 'records'), owners=['olive'], approval_public_key='')
        approvals.make_key(root / 'records')
        return root, cfg

    def test_a_stop_dated_in_the_future_is_no_stop(self):
        from management import controls

        root, cfg = self.project()
        with _paths.real_owner_checks():
            self.put_unmarked(root, cfg, 'control/card:3', 'pause', 60 * 24 * 365 * 70)
            self.put_unmarked(root, cfg, 'control/halt', 'halt', 60 * 24 * 365 * 70)
            self.assertEqual(controls.in_force(cfg, root), {})
            item = approvals.item('card', 3)
            self.put_unmarked(root, cfg, item, 'hold', 60 * 24 * 365 * 70, version='v' * 40)
            self.assertEqual(approvals.hold_of(root, cfg, item, 'v' * 40), '')
            self.put_unmarked(root, cfg, 'control/team', 'pause', -1)  # a stop dated just now still stops
            self.assertEqual(controls.in_force(cfg, root), {'team': 'pause'})

    def test_a_sealed_resume_ends_an_unmarked_pause_dated_a_minute_ahead(self):
        from management import controls

        root, cfg = self.project()
        with _paths.real_owner_checks():
            self.put_unmarked(root, cfg, 'control/card:3', 'pause', 1)
            self.assertEqual(controls.in_force(cfg, root), {'card:3': 'pause'})
            controls.press(cfg, root, 'resume', ['card', '3'])
            self.assertEqual(controls.in_force(cfg, root), {})

    def test_a_sealed_answer_ends_an_unmarked_hold_dated_a_minute_ahead(self):
        root, cfg = self.project()
        item, version = approvals.item('card', 3), 'v' * 40
        with _paths.real_owner_checks():
            self.put_unmarked(root, cfg, item, 'hold', 1, version=version)
            self.assertTrue(approvals.hold_of(root, cfg, item, version))
            store, _ = approvals.open_store(cfg, root)
            rec = {
                'item': item,
                'version': version,
                'value': 'approve',
                'who': 'olive',
                'at': fmt(now()),
                'via': 'local',
            }
            store.put(approvals.seal(store, rec))
            self.assertEqual(approvals.hold_of(root, cfg, item, version), '')

    def test_a_junk_mark_does_not_make_a_stop_the_owners(self):
        from datetime import timedelta

        from management import controls

        root, cfg = self.project()
        with _paths.real_owner_checks():
            store, _ = approvals.open_store(cfg, root)
            at = fmt(now() + timedelta(minutes=3))
            junk = {
                'item': 'control/card:3',
                'version': '99',
                'value': 'pause',
                'who': 'olive',
                'at': at,
                'via': 'local',
            }
            store.put(dict(junk, mark='junk'))
            self.assertEqual(controls.in_force(cfg, root), {})  # a wrong mark is refused, not counted as a stop
            self.assertIn(approvals.NOT_OWNERS, [why for _, why in controls.refused(cfg, root)])
            store.put(junk)  # the same stop with no mark still stops
            self.assertEqual(controls.in_force(cfg, root), {'card:3': 'pause'})
            controls.press(cfg, root, 'resume', ['card', '3'])  # and the owner's resume lifts it
            self.assertEqual(controls.in_force(cfg, root), {})

    def test_no_key_says_so_and_not_that_the_command_was_not_the_owners(self):
        with _paths.real_owner_checks():
            key = approvals.key_file(self.store)
            key.unlink()
            rec = {
                'item': 'card/3',
                'version': '1',
                'value': 'approve',
                'who': 'o',
                'at': '2030-01-01T00:00:00Z',
                'via': 'local',
            }
            self.assertEqual(approvals.mark_problem(rec, {}, self.store), approvals.NO_KEY)

    def test_the_key_and_the_store_are_main_s_and_with_no_settings_on_main_there_are_none(self):
        from helpers import repo_with_origin
        from sfk.common import git

        i = self.item
        self.approve_typed(i['item'], i['version'], i['item'])
        _, root = repo_with_origin()
        local = dict(self.p.cfg(), approval_store=str(self.store), approval_source='records', main='main')

        def main_says(settings):
            (root / '.factory').mkdir(exist_ok=True)
            (root / '.factory' / 'config.json').write_text(settings)
            git(root, 'add', '-A')
            git(root, 'commit', '-qm', 'settings')
            git(root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')

        with _paths.real_owner_checks(from_main=True):
            git(root, 'update-ref', '-d', 'refs/remotes/origin/main')
            self.assertEqual(approvals.given(root, local, i['item'], i['version']), [])  # no settings on main: no store
            self.assertIn('read once the settings are on main', approvals.unread(root, local))
            main_says('not json')
            self.assertEqual(approvals.given(root, local, i['item'], i['version']), [])  # unreadable: no store
            main_says(json.dumps({'approval_store': '', 'owners': ['x']}))
            self.assertEqual(approvals.given(root, local, i['item'], i['version']), [])  # main names no store
            who = self.record()['who']
            main_says(json.dumps({'approval_store': str(self.store), 'owners': ['someone-else']}))
            self.assertEqual(
                approvals.given(root, local, i['item'], i['version']), []
            )  # main's owners, not the local ones
            main_says(json.dumps({'approval_store': str(self.store), 'owners': [who]}))
            self.assertTrue(approvals.given(root, local, i['item'], i['version']))  # main names both: believed
            self.assertEqual(approvals.unread(root, local), '')

    def test_the_page_says_approvals_wait_for_the_settings_on_main(self):
        from sfk import page

        with mock.patch.object(approvals, 'trusted', lambda root, cfg: dict(cfg, approval_store='')):  # none on main
            _, data = page.compute(self.p.root, self.p.cfg(), self.p.gh, {'failing': [], 'ok': True})
        self.assertTrue(any('read once the settings are on main' in n for n in data['notes']), data['notes'])

    def test_no_module_but_approvals_opens_the_store(self):
        scripts = Path(__file__).resolve().parent.parent / 'scripts'
        for f in scripts.rglob('*.py'):
            if f.name != 'approvals.py':
                with self.subTest(f=str(f.relative_to(scripts))):
                    self.assertNotIn('Store(', re.sub(r'\w+Store\(', '', f.read_text()))

    def sealed_and_unmarked(self, scope, value='pause', version='99'):
        from management import controls

        root = Path(tempfile.mkdtemp())
        cfg = dict(self.p.cfg(), approval_store=str(root / 'records'), owners=['olive'], approval_public_key='')
        approvals.make_key(root / 'records')
        with _paths.real_owner_checks():
            controls.press(cfg, root, 'pause', scope.split(' ') if scope else [])
            key = 'team' if not scope else scope.replace(' ', ':')
            store, _ = approvals.open_store(cfg, root)
            store.put(
                {
                    'item': 'control/' + key,
                    'version': version,
                    'value': value,
                    'who': 'olive',
                    'at': '2099-01-01T00:00:00Z',
                    'via': 'local',
                }
            )
            return controls.in_force(cfg, root), key

    def test_an_unmarked_record_cannot_end_a_sealed_stop(self):
        for scope in ('', 'card 3', 'role builder', 'side primary'):
            with self.subTest(scope=scope):
                held, key = self.sealed_and_unmarked(scope, version='until:2000-01-01T00:00:00Z')
                self.assertEqual(held.get(key), 'pause')  # the owner's pause stands
                held, key = self.sealed_and_unmarked(scope, value='resume')
                self.assertEqual(held.get(key), 'pause')

    def test_an_unmarked_stop_can_be_added_and_a_sealed_resume_still_ends_one(self):
        from management import controls

        held, key = self.sealed_and_unmarked('card 3')  # a plain numbered stop on top of a sealed one
        self.assertEqual(held['card:3'], 'pause')
        root = Path(tempfile.mkdtemp())
        cfg = dict(self.p.cfg(), approval_store=str(root / 'records'), owners=['olive'], approval_public_key='')
        approvals.make_key(root / 'records')
        with _paths.real_owner_checks():
            controls.press(cfg, root, 'pause', ['card', '3'])
            controls.press(cfg, root, 'resume', ['card', '3'])
            self.assertNotIn('card:3', controls.in_force(cfg, root))

    def test_the_honest_sentence_is_in_the_setup_summary_the_page_and_the_threat_model(self):
        said = approvals.HONEST_LIMIT
        self.assertIn('only as safe as that chat', said)
        root = Path(__file__).resolve().parent.parent
        self.assertIn(said, (root / 'THREAT_MODEL.md').read_text())
        self.assertIn(said, ' '.join((root / 'docs' / 'FIRST_HOUR.md').read_text().split()))
        from onboarding import setup

        lines = []
        setup.approval_lines({'mode': 'practice'}, lines.append)
        self.assertIn(said, ' '.join(lines))
        bodies = ' '.join(re.sub(r'\s+', ' ', i.get('body') or '') for i in self.p.gh.issues_.values())
        self.assertIn(said, bodies)

    def test_every_skill_that_mentions_an_approval_says_the_chat_never_runs_the_owners_commands(self):
        said = "The chat never runs the owner's commands: it prints the exact line for the owner and waits."
        for f in (Path(__file__).resolve().parent.parent / 'skills').rglob('*.md'):
            if re.search('approv', f.read_text(), re.I):
                with self.subTest(f=f.name):
                    self.assertIn(said, f.read_text())


for _name in [n for n in dir(NoButtons) if n.startswith('test_')]:  # the base class's tests run in its own file
    setattr(Owner, _name, None)


if __name__ == '__main__':
    unittest.main()
