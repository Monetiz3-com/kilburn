"""The routes of the kit that write into the owner's project, other than `oldplan take`: a folder or a file that is a
link to somewhere outside, or a file with a second name, is refused with a sentence, and nothing is written there."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from adoption import adopt
from chatstart import handoff
from onboarding import install, setup
from planning.formatting import format_file
from teampack import packcmd

from helpers import repo_with_origin, sh
from sfk import plan
from sfk.common import FactoryError


class Routes(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.home = Path(tempfile.mkdtemp())
        mock.patch.dict(os.environ, {'HOME': str(self.home)}).start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(mock.patch.stopall)
        self.out = Path(tempfile.mkdtemp())
        (self.root / 'CLAUDE.md').write_text('# Our rules\n')
        (self.root / 'docs').mkdir(exist_ok=True)
        (self.root / 'docs' / 'rules-decision.md').write_text('The owner opens the rules to the factory.\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'decision')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        self.cfg = {'project': 'existing', 'rules_decision': 'docs/rules-decision.md'}

    def nothing_outside(self):
        self.assertEqual(list(self.out.rglob('*')), [], 'something was written outside the project')

    def test_install_writes_no_skill_through_a_skills_folder_that_is_a_link_out(self):
        (self.root / '.claude').mkdir()
        (self.root / '.claude' / 'skills').symlink_to(self.out)
        with self.assertRaises(FactoryError):
            install.install(self.root, self.cfg, 'claude-code', out=lambda *a: None)
        self.nothing_outside()

    def test_init_apply_writes_nothing_when_the_gitignore_is_a_link_out_and_no_other_file_either(self):
        new = Path(tempfile.mkdtemp())
        sh('git', 'init', '-q', str(new))
        (self.out / 'theirs').write_text('theirs\n')
        (new / '.gitignore').symlink_to(self.out / 'theirs')
        with self.assertRaises(FactoryError) as e:
            setup.init(new, apply=True, out=lambda *a: None)
        self.assertIn('is a link', str(e.exception))
        self.assertEqual((self.out / 'theirs').read_text(), 'theirs\n')
        self.assertFalse((new / '.factory' / 'config.json').exists())  # looked at before the first write

    def test_the_formatting_route_refuses_a_link_and_a_second_name_with_text_or_without(self):
        (self.out / 'theirs').write_text('theirs\n')
        (self.root / 'a.md').symlink_to(self.out / 'theirs')
        os.link(self.out / 'theirs', self.root / 'b.md')
        for name in ('a.md', 'b.md'):
            for text in ('new\n', None):
                with self.assertRaises(FactoryError):
                    format_file(self.root, '', self.root / name, text)
        self.assertEqual((self.out / 'theirs').read_text(), 'theirs\n')

    def test_a_status_document_that_is_a_link_gets_no_pointer_line(self):
        (self.root / 'STATUS.md').write_text('Status.\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'status')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'main')
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        (self.out / 'theirs').write_text('Status.\n')
        (self.root / 'STATUS.md').unlink()
        (self.root / 'STATUS.md').symlink_to(self.out / 'theirs')
        cfg = dict(self.cfg, status_docs=['STATUS.md'], main='main')
        with (
            mock.patch.object(adopt, 'documents', lambda *a: ([{'path': 'STATUS.md'}], 0, 0)),
            self.assertRaises(FactoryError),
        ):
            plan.add_pointers(self.root, cfg, 'refs/remotes/origin/main', [])
        self.assertEqual((self.out / 'theirs').read_text(), 'Status.\n')

    def test_the_hand_over_note_that_is_a_link_is_not_rewritten(self):
        note = handoff.where(self.root)
        note.parent.mkdir(parents=True, exist_ok=True)
        (self.out / 'theirs').write_text('Note. Draft answers live at %s.\n' % handoff.answers.place(self.root))
        note.symlink_to(self.out / 'theirs')
        before = (self.out / 'theirs').read_text()
        with self.assertRaises(FactoryError):
            handoff.forget_draft(self.root)
        self.assertEqual((self.out / 'theirs').read_text(), before)

    def test_the_as_is_file_that_is_a_link_is_not_written(self):
        path = self.root / adopt.AS_IS
        path.parent.mkdir(parents=True, exist_ok=True)
        (self.out / 'theirs').write_text('{"old": 1}\n')
        path.symlink_to(self.out / 'theirs')
        with mock.patch.object(adopt, 'stored', lambda facts: {}), self.assertRaises(FactoryError):
            adopt.write(self.root, {}, None, facts={'x': 1})
        self.assertEqual((self.out / 'theirs').read_text(), '{"old": 1}\n')

    def test_a_pack_folder_that_is_a_link_out_gets_no_pack(self):
        (self.root / '.factory').mkdir(exist_ok=True)
        (self.root / '.factory' / 'packs').symlink_to(self.out)
        name = packcmd.shipped()[0]
        with self.assertRaises(FactoryError):
            packcmd.add(self.root, {'main': 'main'}, None, name, out=lambda *a: None)
        self.nothing_outside()

    def test_the_status_page_file_that_is_a_link_is_not_written(self):
        from sfk import page

        (self.out / 'theirs').write_text('{"old": 1}\n')
        path = self.root / page.PAGE_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(self.out / 'theirs')
        with (
            mock.patch.object(page, 'page_issue', lambda *a: 7),
            mock.patch.object(page, 'compute', lambda *a, **k: ('body', {'new': 2})),
            self.assertRaises(FactoryError),
        ):
            page.post(self.root, {}, mock.Mock())
        self.assertEqual((self.out / 'theirs').read_text(), '{"old": 1}\n')

    def test_the_page_files_in_a_folder_that_holds_a_link_are_not_written_through(self):
        from reporting import pagerender

        folder = self.root / 'site'
        folder.mkdir()
        (folder / 'page.json').symlink_to(self.out / 'theirs')
        with (
            mock.patch.object(pagerender, 'published', lambda d, n: {}),
            mock.patch.object(pagerender, 'render_html', lambda *a: '<p>x</p>'),
            mock.patch.object(pagerender.leaks, 'terms', lambda r: []),
            self.assertRaises(FactoryError),
        ):
            pagerender.write_files(self.root, {}, None, str(folder), data={'a': 1})
        self.assertFalse((self.out / 'theirs').exists())

    def test_the_hand_over_files_in_a_conversations_folder_that_is_a_link_out_are_not_written(self):
        from management import handover

        (self.root / 'docs').mkdir(exist_ok=True)
        (self.root / 'docs' / 'conversations').symlink_to(self.out)
        with (
            mock.patch.object(handover, 'fetch', lambda *a: None),
            mock.patch.object(handover, 'name_for', lambda *a: 'chat-one'),
            mock.patch.object(handover, 'facts', lambda *a: {}),
            mock.patch.object(handover, 'render', lambda *a: 'text'),
            mock.patch.object(handover, 'local_half', lambda *a: 'local'),
            self.assertRaises(FactoryError),
        ):
            handover.write(self.root, {}, 'chat-one', 'owner', 'claude')
        self.nothing_outside()


if __name__ == '__main__':
    unittest.main()
