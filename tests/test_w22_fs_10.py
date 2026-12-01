"""An older install is named, and its settings are never read as answers or rewritten unasked."""

import json
import shutil
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import older
from onboarding import wizard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from helpers import repo_with_origin, sh, trusted
from sfk.common import FactoryError


class AnOlderInstall(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        (self.root / '.factory').mkdir()
        self.settings = self.root / '.factory' / 'config.json'

    def set_up(self, existing):
        self.settings.write_text(json.dumps(dict(existing, repo='acme/widgets')))
        lines = []
        with mock.patch.object(wizard.setup, 'doctor', return_value=0):
            wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, project='existing'), env={})
        return '\n'.join(lines), json.loads(self.settings.read_text())

    def test_the_file_is_named_with_what_reads_it_and_its_values_are_not_the_answers(self):
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts' / 'deploy.sh').write_text('cat .factory/config.json\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        said, written = self.set_up({'test_timeout_minutes': 77})
        self.assertIn('I found an existing project with settings of an older install', said)
        self.assertIn("read the older install's settings (scripts/deploy.sh)", said)
        self.assertNotEqual(written.get('test_timeout_minutes'), 77)  # the kit's own default, not the old value
        self.assertIn(
            'test_timeout_minutes: found 77, now the default', said
        )  # shown with both values before the write
        self.assertEqual(written['kit_setup'], older.digest(written))  # the stamp is a digest of the content
        self.assertFalse(older.stamped(self.root, written, self.settings))  # a kept copy is trusted for nothing
        self.assertTrue(older.stamped(self.root, trusted(self.root, written), self.settings))  # main holds it
        self.assertIn('upgrade in place', said)  # an older install of the kit alone: said in those words

    def test_a_second_run_after_the_stamp_takes_its_own_values_as_before(self):
        self.set_up({'test_timeout_minutes': 77})
        again = trusted(self.root, dict(json.loads(self.settings.read_text()), test_timeout_minutes=45))
        said, written = self.set_up(again)
        self.assertEqual(written['test_timeout_minutes'], 45)
        self.assertNotIn('older install', said)

    def test_a_forged_stamp_is_not_read_as_answers_and_an_edited_honest_file_is_not_either(self):
        forged = {'mode': 'real', 'kit_setup': 'written by the kit set-up', 'test_timeout_minutes': 77}
        said, written = self.set_up(forged)
        self.assertIn('I found an existing project with settings of an older install', said)
        self.assertNotEqual(written.get('test_timeout_minutes'), 77)
        self.assertNotEqual(written.get('mode'), 'real')
        copied = dict(forged, kit_setup=older.digest(forged))  # a stamp that matches its content, never kept by set-up
        self.assertFalse(older.stamped(self.root, copied, self.settings))
        honest = trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})
        self.assertTrue(older.stamped(self.root, honest, self.settings))
        self.assertFalse(older.stamped(self.root, dict(honest, test_timeout_minutes=99), self.settings))  # edited

    def test_a_fresh_clone_reads_the_file_only_when_main_holds_the_same_one(self):
        trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})
        older.kept_path(self.root).unlink()  # a fresh clone has no kept copy
        cfg = json.loads(self.settings.read_text())
        self.assertTrue(older.stamped(self.root, cfg, self.settings))
        forged = dict(cfg, mode='real')
        forged['kit_setup'] = older.digest(forged)
        self.assertFalse(older.stamped(self.root, forged, self.settings))  # not main's file

    def test_a_settings_folder_that_is_a_link_out_of_the_project_is_said_and_stops(self):
        outside = self.root.parent / 'elsewhere'
        outside.mkdir()
        (outside / 'config.json').write_text('{}')
        shutil.rmtree(self.settings.parent)
        self.settings.parent.symlink_to(outside)
        with self.assertRaisesRegex(FactoryError, 'outside the project'):
            older.readers(self.root, self.settings)

    def test_the_files_opened_are_bounded_and_the_list_says_and_more(self):
        for i in range(older.NAMED + 1):
            (self.root / ('f%d.txt' % i)).write_text('.factory/config.json')
        sh('git', '-C', str(self.root), 'add', '-A')
        found = older.readers(self.root, self.settings)
        self.assertEqual(found[-1], 'and more')
        self.assertEqual(len(found), older.NAMED + 1)

    def test_a_big_project_is_searched_whole_so_a_script_that_sorts_last_is_found(self):
        for i in range(450):
            (self.root / ('a%03d.txt' % i)).write_text('nothing')
        (self.root / 'zz.sh').write_text('cat .factory/config.json')  # sorts past four hundred files
        sh('git', '-C', str(self.root), 'add', '-A')
        self.assertEqual(older.readers(self.root, self.settings), ['zz.sh'])

    def with_the_owners_key(self):
        """The owner's mark key, kept outside the project where set-up makes it (no stand-in for the store)."""
        import os
        import tempfile

        from sfk import approvals

        env = mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()})
        env.start()
        self.addCleanup(env.stop)
        approvals.make_key(older.default_store(self.root))

    def test_an_origin_repointed_to_a_repository_of_the_attackers_is_not_the_one_the_owner_confirmed(self):
        from freshstart import signscan

        self.with_the_owners_key()
        good = trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})  # confirmed with the real key
        self.assertTrue(older.stamped(self.root, good, self.settings))
        evil = Path(self.tmp) / 'evil'
        sh('git', 'clone', '-q', str(self.root.parent / 'origin.git'), str(evil))
        forged = dict(good, mode='real')  # its main names no approvals store
        forged['kit_setup'] = older.digest(forged)
        (evil / '.factory' / 'config.json').write_text(json.dumps(forged))
        sh('git', '-C', str(evil), 'commit', '-qam', 'forged')
        sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', str(evil))  # what an agent can do
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        sh('git', '-C', str(self.root), 'update-ref', 'refs/remotes/origin/main', 'FETCH_HEAD')
        self.assertFalse(older.stamped(self.root, forged, self.settings))
        note = signscan.tree(self.root)[1][-1]
        self.assertIn('origin is %s, and you confirmed' % older.shown(str(evil)), note)
        self.assertIn('run set-up again and say yes at its question', note)

    def test_where_the_owners_key_exists_and_no_address_was_confirmed_the_answer_is_not_confirmed(self):
        self.with_the_owners_key()
        self.assertEqual(
            older.default_store(self.root),
            self.root.resolve().parent / '.factory-records' / self.root.name / 'approvals',
        )
        self.assertIn('was never confirmed', older.address_problem(self.root))  # the key is there, the yes is not
        good = trusted(self.root, {'repo': 'acme/widgets'})
        file, _, _ = older.anchor(self.root)
        file.unlink()
        self.assertIn('was never confirmed', older.address_problem(self.root))
        self.assertFalse(older.stamped(self.root, good, self.settings))
        _, top, _ = older.anchor(self.root)
        file.write_text(json.dumps({top: {'store': 'x', 'address': 'y', 'shown': 'z', 'mark': '0' * 64}}))  # no key
        self.assertIn('cannot be read', older.address_problem(self.root))

    def test_one_repository_in_several_spellings_is_one_and_anything_else_differs(self):
        same = (
            'https://github.com/Acme/Widgets.git',
            'https://github.com/acme/widgets/',
            'ssh://git' + '@github.com/acme/widgets.git',
            'git' + '@github.com:acme/widgets.git',
            'https://user:token' + '@' + 'GitHub.com:443/acme/widgets?x=1#y',
        )
        self.assertEqual({older.normal(u) for u in same}, {'github.com/acme/widgets'})
        for other in (
            'https://github.com/acme/widgets2',
            'https://example.org/acme/widgets',
            'git' + '@github.com:acme2/widgets',
        ):
            self.assertNotEqual(older.normal(other), 'github.com/acme/widgets')

    def test_a_port_is_kept_for_a_host_that_is_not_a_well_known_hosting_service(self):
        self.assertEqual(older.normal('https://git.example.org:8443/o/n.git'), 'git.example.org:8443/o/n')
        self.assertNotEqual(
            older.normal('https://git.example.org:8443/o/n'), older.normal('https://git.example.org:9443/o/n')
        )
        self.assertEqual(older.normal('https://github.com:443/o/n'), older.normal('ssh://git' + '@github.com:22/o/n'))

    def test_an_entry_edited_to_another_address_with_its_old_seal_cannot_be_read(self):
        self.with_the_owners_key()
        trusted(self.root, {'repo': 'acme/widgets'})
        file, top, _ = older.anchor(self.root)
        data = json.loads(file.read_text())
        data[top]['address'] = older.hashlib.sha256(b'another').hexdigest()  # the old seal stays
        file.write_text(json.dumps(data))
        self.assertIn('an address that cannot be read', older.address_problem(self.root))
        data[top]['shown'] = 'https://example.org/other.git'  # the displayed address is sealed too
        file.write_text(json.dumps(dict(data)))
        self.assertIn('cannot be read', older.address_problem(self.root))

    def test_an_address_is_said_without_its_login_its_query_or_its_fragment(self):
        self.assertEqual(
            older.shown('https://user:pa' + '@' + 'ss' + '@' + 'host.example/o/n.git?token=abc#frag'),
            'https://host.example/o/n.git',
        )
        self.assertEqual(older.shown('https://host.example/o/n.git?token=abc'), 'https://host.example/o/n.git')

    def test_the_question_names_the_repository_and_a_remote_that_is_another_is_refused_without_asking(self):
        sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'git' + '@github.com:Acme/Widgets.git')
        self.assertEqual(
            older.repo_question(self.root, 'acme/widgets'),
            'Your remote is github.com:Acme/Widgets.git; you named acme/widgets: is this the same repository?',
        )
        with self.assertRaises(FactoryError) as why:
            older.repo_question(self.root, 'acme/other')
        for part in ('github.com:Acme/Widgets.git', 'acme/other', 'run set-up again and say yes at its question'):
            self.assertIn(part, str(why.exception))

    def test_a_forged_file_and_a_digest_written_beside_it_are_not_trusted(self):
        forged = {'repo': 'acme/widgets', 'mode': 'real'}
        forged['kit_setup'] = older.digest(forged)
        self.settings.write_text(json.dumps(forged))
        older.kept_path(self.root).write_text(forged['kit_setup'] + '\n')  # what a process of the owner's can write
        self.assertFalse(older.stamped(self.root, forged, self.settings))
        self.assertTrue(older.written_here(self.root, forged))  # a hint for what an undo lists, never trust

    def test_the_remote_is_asked_first_and_a_ref_an_agent_can_repoint_is_not_believed(self):
        good = trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})
        git = ['git', '-C', str(self.root)]
        sh(*git, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/task/evil')
        self.assertIsNone(older.trunk(self.root))  # the local origin/HEAD disagrees with the remote's answer
        self.assertFalse(older.stamped(self.root, good, self.settings))
        sh(*git, 'symbolic-ref', '--delete', 'refs/remotes/origin/HEAD')
        self.assertTrue(older.stamped(self.root, good, self.settings))
        sh(*git, 'remote', 'set-url', 'origin', str(self.root.parent / 'nowhere.git'))  # the remote cannot be asked
        self.assertIsNone(older.trunk(self.root))
        self.assertFalse(older.stamped(self.root, good, self.settings))

    def test_a_slow_remote_is_announced_with_its_address_before_it_is_asked(self):
        import io

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        sh(
            'git',
            '-C',
            str(self.root),
            'remote',
            'set-url',
            'origin',
            'https://user:secret' + '@example.invalid/a/b.git',
        )
        err = Terminal()
        with mock.patch('sys.stderr', err):
            older.remote_head(self.root)
        self.assertIn('asking the remote at https://example.invalid/a/b.git', err.getvalue())
        self.assertNotIn('secret', err.getvalue())

    def test_a_remote_that_cannot_be_asked_is_not_sure_for_the_deploy_scan_and_it_says_so(self):
        from freshstart import signscan

        sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', str(self.root.parent / 'nowhere.git'))
        with signscan.fetching():  # the remote is asked only where a person waits for a careful answer
            self.assertTrue(any('could not be asked' in x for x in signscan.tree(self.root)[1]))

    def test_a_remote_branch_ref_moved_on_this_computer_is_not_the_remotes_tip(self):
        good = trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})
        forged = dict(good, mode='real')
        forged['kit_setup'] = older.digest(forged)
        self.settings.write_text(json.dumps(forged))
        sh('git', '-C', str(self.root), 'commit', '-qam', 'forged')
        sh('git', '-C', str(self.root), 'update-ref', 'refs/remotes/origin/main', 'HEAD')  # no push: only the local ref
        self.assertFalse(older.stamped(self.root, forged, self.settings))

    def test_a_forged_file_naming_its_own_branch_is_not_trusted_on_a_clone_that_has_it_checked_out(self):
        good = trusted(self.root, {'repo': 'acme/widgets', 'test_timeout_minutes': 45})
        forged = dict(good, main='task/evil', mode='real')
        forged['kit_setup'] = older.digest(forged)
        self.settings.write_text(json.dumps(forged))
        sh('git', '-C', str(self.root), 'commit', '-qam', 'forged')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:refs/heads/task/evil')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        older.kept_path(self.root).unlink()
        self.assertEqual(older.trunk(self.root), 'main')
        self.assertFalse(older.stamped(self.root, forged, self.settings))
        self.assertTrue(older.stamped(self.root, good, self.settings))  # the origin's own default still counts

    def test_the_other_things_it_finds_are_named_facts_and_an_older_install_with_a_hook_is_not_alone(self):
        hooks = older.kept_path(self.root).parent / 'hooks'
        hooks.mkdir(exist_ok=True)
        (hooks / 'post-merge').write_text('#!/bin/sh\n')
        (hooks / 'post-merge').chmod(0o755)
        (hooks / 'pre-push').write_text('#!/bin/sh\n')  # not executable: git ignores it, so it is not counted
        (self.root / 'scripts').mkdir()
        (self.root / 'scripts' / 'lint.sh').write_text('cat CLAUDE.md\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        found = older.facts(self.root, {}, True)
        self.assertEqual(
            found,
            {
                'older_install': True,
                'merge_hooks': ['post-merge'],
                'checks_read_instruction_files': ['scripts/lint.sh'],
            },
        )
        said, _ = self.set_up({'test_timeout_minutes': 77})
        self.assertNotIn('upgrade in place', said)  # something else of the old way is there too

    def test_a_test_a_makefile_and_the_newer_file_names_are_found_as_checks_that_read_instruction_files(self):
        for name in ('tests/test_x.py', 'Makefile', 'package.json', 'pkg/scripts/go.sh', 'docs/notes.md'):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(
                'open(".windsurfrules"); .github/copilot-instructions.md; .agents/; .mcp.json'
            )
        sh('git', '-C', str(self.root), 'add', '-A')
        found = older.facts(self.root, {}, False)['checks_read_instruction_files']
        self.assertEqual(found, ['Makefile', 'package.json', 'pkg/scripts/go.sh', 'tests/test_x.py'])

    def test_a_project_keys_of_its_own_are_kept_beside_the_older_file(self):
        said, written = self.set_up({'deploy_script': 'bin/deploy.sh'})
        self.assertEqual(written['deploy_script'], 'bin/deploy.sh')
        self.assertEqual(written['own_keys'], ['deploy_script'])

    def test_the_old_value_is_said_beside_its_question(self):
        asked = []
        a = wizard.Asker(ask=lambda prompt: asked.append(prompt) or '', out=lambda *_: None)
        a.old = {'mode': 'real'}
        self.assertEqual(a('mode', 'Where do agents work', 'practice'), 'practice')
        self.assertIn('[practice] (found, not used: real)', asked[0])


if __name__ == '__main__':
    unittest.main()
