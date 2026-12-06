"""KI-31: two projects whose formatters differ and that install into the same shared folder rewrite the kit's skills in
turn; `factory doctor` in a project judges a copy another project's install wrote by what that copy says it is made
from (the kit's text of this version, whatever the formatter), and still says out of date a copy that is not."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import install
from test_release import script


class TwoProjectsOneFolder(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp())
        patch = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        patch.start()
        self.addCleanup(patch.stop)
        self.shared = self.home / 'skills'
        self.a, self.b = self.project('a', 'A'), self.project('b', 'B')

    def project(self, name, mark):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        cfg = {
            'repo': 'acme/' + name,
            'format_cmd': [script('echo "<!-- formatted by %s -->" >> "$1"' % mark)],
            'install_targets': {'claude-code': {'skills_dir': str(self.shared), 'instructions': 'CLAUDE.md'}},
        }
        return root, cfg

    def put(self, project):
        install.install(project[0], project[1], 'claude-code', out=lambda _: None)

    def doctor(self, project):
        lines = []
        bad = install.doctor(project[0], project[1], out=lines.append, kit=install.KIT)
        return bad, lines

    def test_the_other_projects_copy_is_not_said_to_be_out_of_date(self):
        self.put(self.a)
        self.put(self.b)  # the shared copies are now the other formatter's
        bad, lines = self.doctor(self.a)
        self.assertEqual(bad, 0, lines)  # today: every skill "out of date"

    def test_control_a_project_with_its_own_copies_is_ok(self):
        self.put(self.a)
        self.assertEqual(self.doctor(self.a)[0], 0)

    def test_control_a_copy_that_is_not_the_kits_current_text_is_still_out_of_date(self):
        self.put(self.a)
        self.put(self.b)
        path = sorted(self.shared.glob('*/SKILL.md'))[0]
        text = path.read_text()
        stamp = install.STAMP.search(text)
        body = text[: stamp.start()] + ' and an older sentence'
        path.write_text(install.stamped(body, stamp.group(2) or '', 'the kit text of an older release'))
        bad, lines = self.doctor(self.a)
        self.assertGreaterEqual(bad, 1, lines)
        self.assertTrue(any('out of date' in x for x in lines), lines)

    def test_control_a_body_written_by_hand_and_stamped_as_the_kits_is_not_current_for_another_project(self):
        self.put(self.a)
        self.put(self.b)
        path = sorted(self.shared.glob('*/SKILL.md'))[0]
        stamp = install.STAMP.search(path.read_text())
        kit_digest = stamp.group(4) or stamp.group(3)
        body = "a body somebody wrote by hand, with none of the kit's sentences"
        text = '%s\n<!-- factory-kit %s project:B sha256:%s src:%s -->\n' % (
            body,
            install.__version__,
            install.digest(body),
            kit_digest,
        )
        path.write_text(text)
        bad, lines = self.doctor(self.a)
        self.assertGreaterEqual(bad, 1, lines)

    def test_control_the_projects_own_stamp_over_a_changed_body_is_out_of_date(self):
        self.put(self.a)
        path = sorted(self.shared.glob('*/SKILL.md'))[0]
        source = install.kit_skills(install.KIT)[path.parent.name]
        mine = install.project_name(
            *self.a
        )  # this project's own stamp, the kit's source digest, a body with a line added
        path.write_text(install.stamped(source + '\nand one more sentence of my own\n', mine, source))
        bad, lines = self.doctor(self.a)
        self.assertGreaterEqual(bad, 1, lines)
        self.assertTrue(any('out of date' in x for x in lines), lines)

    def test_the_lines_another_projects_copy_added_are_shown_not_refused(self):
        self.put(self.a)
        self.put(self.b)
        bad, lines = self.doctor(self.a)
        self.assertEqual(bad, 0, lines)  # counted as current
        said = [x for x in lines if 'formatted by B' in x]
        self.assertTrue(said, lines)  # but the added line is there for a person to read
        self.assertTrue(all(x.startswith('info') and 'project acme/b' in x for x in said), said)
        self.put(self.a)  # a project's own copies carry nothing to show
        self.assertFalse([x for x in self.doctor(self.a)[1] if 'formatted by' in x])

    def test_an_escape_sequence_in_another_projects_added_line_is_not_printed_as_it_is(self):
        self.put(self.a)
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        cfg = {
            'repo': 'acme/c',
            'format_cmd': [script('printf \'<!-- formatted by \\033[31mred -->\\n\' >> "$1"')],
            'install_targets': {'claude-code': {'skills_dir': str(self.shared), 'instructions': 'CLAUDE.md'}},
        }
        self.put((root, cfg))  # the shared copies are now this project's, with an escape in the added line
        bad, lines = self.doctor(self.a)
        text = '\n'.join(lines)
        self.assertEqual(bad, 0, lines)
        self.assertIn('formatted by ?[31mred', text)
        self.assertNotIn('\x1b', text)

    def test_a_long_project_name_and_a_long_added_line_are_cut_and_the_name_has_no_control_character(self):
        self.put(self.a)
        path = sorted(self.shared.glob('*/SKILL.md'))[0]
        source = install.kit_skills(install.KIT)[path.parent.name]
        name = '\x1b[31m' + 'n' * 3000  # a stamp is a line anybody can write
        path.write_text(install.stamped(source + '\n' + 'z' * 500 + '\n', name, source))
        bad, lines = self.doctor(self.a)
        text = '\n'.join(lines)
        self.assertEqual(bad, 0, lines)
        self.assertNotIn('\x1b', text)
        self.assertIn('n' * 35, text)
        self.assertNotIn('n' * 36, text)  # the name is cut at 40, the control character already one of them
        self.assertIn('z' * 80, text)
        self.assertNotIn('z' * 81, text)  # and an added line at 80


if __name__ == '__main__':
    unittest.main()
