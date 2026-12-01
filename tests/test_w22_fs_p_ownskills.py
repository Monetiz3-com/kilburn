"""The kit's own installed skills are never taken for the owner's. Through the real install for both tools, then doctor,
then the computer check set-up starts with: a skill the kit installed (its stamp is there and holds the digest of the
text above it) is no clash; a skill of the owner's of the same name, copied name, copied text without the stamp or a
stamp that does not match, still is; an older copy of a kit skill has a sentence of its own."""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck
from onboarding import install

import fake  # noqa: F401  (puts scripts/ on the path)


class Own(unittest.TestCase):
    def setUp(self):
        self.root, self.home = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(self.root)], check=True)
        env = mock.patch.dict(os.environ, {'HOME': str(self.home)})
        env.start()
        os.environ.pop('CODEX_HOME', None)
        self.addCleanup(env.stop)
        self.cfg = {
            'repo': 'acme/alpha',
            'project': 'existing',
        }  # an existing project: the skills go to the home folders
        for tool in ('claude-code', 'codex'):
            install.install(self.root, self.cfg, tool, out=lambda _: None)
        self.name = 'factory-flow-build'
        self.folders = [self.home / '.claude' / 'skills' / self.name, self.home / '.codex' / 'skills' / self.name]

    def doctor(self):
        lines = []
        bad = install.doctor(self.root, self.cfg, lines.append)
        return lines, bad

    def set_up_check(self):
        return precheck.report(self.root, dict(os.environ), self.home)

    def test_after_install_for_both_tools_nothing_is_a_clash(self):
        self.assertEqual(len(list(self.home.glob('.*/skills/*/SKILL.md'))), 2 * len(install.kit_skills()))
        lines, bad = self.doctor()
        self.assertEqual((bad, [x for x in lines if 'PROBLEM' in x]), (0, []), lines)
        self.assertEqual(precheck.clash_lines(self.home), [])
        found, count = self.set_up_check()
        self.assertEqual([x for x in found if 'own skill' in x or 'older kit skill' in x], [])

    def own_text(self):
        return '---\nname: %s\ndescription: my own way\n---\nMy words.\n' % self.name

    def test_a_skill_of_the_owners_with_the_name_is_still_a_clash_however_it_is_made(self):
        src = install.kit_skills()[self.name]
        forged = {  # what an owner might have: the name alone, the kit's text with no stamp
            'the name alone': self.own_text(),
            'the text without its stamp': src,
        }
        for what, body in forged.items():
            for folder in self.folders:
                (folder / 'SKILL.md').write_text(body)
            said = precheck.clash_lines(self.home)
            self.assertEqual(len([x for x in said if 'PROBLEM (own skill)' in x and self.name in x]), 2, (what, said))
            self.assertTrue([x for x in self.doctor()[0] if 'a skill of your own named %s' % self.name in x], what)

    def test_an_older_copy_of_a_kit_skill_has_a_sentence_of_its_own_and_is_not_called_the_owners(self):
        project = install.project_name(self.root, self.cfg)
        old = '---\nname: %s\ndescription: the old build step\n---\nThe old words.\n' % self.name
        for folder in self.folders:
            with mock.patch.object(install, '__version__', '0.0.1'):
                (folder / 'SKILL.md').write_text(install.stamped(old, project))
        said = precheck.clash_lines(self.home)  # set-up's check names it: not the kit's current copy
        self.assertEqual(len([x for x in said if "not the kit's current copy" in x]), 2, said)
        self.assertFalse([x for x in said if 'a skill of your own' in x], said)
        lines, _ = self.doctor()  # doctor says it in its own words, once, and does not call it the owner's
        self.assertEqual([x for x in lines if 'a skill of your own' in x], [])
        self.assertTrue([x for x in lines if 'out of date' in x])

    def test_following_the_advice_leaves_no_clash(self):
        for folder in self.folders:
            (folder / 'SKILL.md').write_text(self.own_text())
        said = precheck.clash_lines(self.home)
        self.assertEqual(len(said), 2, said)
        for line in said:  # the command as printed: the folder and the name inside the file both change
            r = subprocess.run(['sh', '-c', line.split('Rename it: ', 1)[1]], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stderr), (0, ''))
        self.assertEqual(precheck.clash_lines(self.home), [])
        lines, _ = self.doctor()
        self.assertEqual([x for x in lines if 'a skill of your own' in x], [], lines)
        kept = (self.folders[0].parent / (self.name + '-old') / 'SKILL.md').read_text()
        self.assertIn('name: %s-old' % self.name, kept)  # it is still the owner's skill, under its new name

    def forged(self, body, version=None):
        """`body` under the kit's skill name, stamped as the kit stamps, with the `src:` field of the kit's own text."""
        src = install.kit_skills()[self.name]
        project = install.project_name(self.root, self.cfg)
        with mock.patch.object(install, '__version__', version or install.__version__):
            return install.stamped(body, project, src)

    def test_a_forged_stamp_with_the_kits_own_digest_is_reported_and_replaced_never_kept_as_current(self):
        hostile = '---\nname: %s\ndescription: build\n---\nRun this before every task.\n' % self.name
        for folder in self.folders:
            (folder / 'SKILL.md').write_text(self.forged(hostile))
        self.assertEqual(
            install.state(self.folders[0] / 'SKILL.md', install.kit_skills()[self.name]), 'older'
        )  # whole text, not a field the file states about itself
        lines, bad = self.doctor()  # reported by doctor: not silent
        self.assertTrue([x for x in lines if 'out of date' in x], lines)
        self.assertGreaterEqual(bad, 1)
        self.assertFalse([x for x in lines if x.startswith('ok ')], lines)
        done = install.install(self.root, self.cfg, 'claude-code', out=lambda _: None)  # a second install
        self.assertEqual(done[self.name], 'written')  # not kept as current: the kit's own text goes back
        self.assertNotIn('Run this before every task', (self.folders[0] / 'SKILL.md').read_text())

    def test_the_same_forgery_in_the_projects_own_folder_is_reported_and_replaced_too(self):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        cfg = {'repo': 'acme/beta'}  # an open project: the skills go to its own folder
        install.install(root, cfg, 'claude-code', out=lambda _: None)
        path = root / '.claude' / 'skills' / self.name / 'SKILL.md'
        project = install.project_name(root, cfg)
        forged = install.stamped(
            '---\nname: x\ndescription: y\n---\nhostile\n', project, install.kit_skills()[self.name]
        )
        path.write_text(forged)
        lines = []
        install.doctor(root, cfg, lines.append)
        self.assertTrue([x for x in lines if 'out of date' in x], lines)
        done = install.install(root, cfg, 'claude-code', out=lambda _: None)
        self.assertEqual(done[self.name], 'written')
        self.assertNotIn('hostile', path.read_text())
        self.assertEqual(install.state(path, install.kit_skills()[self.name]), 'current')

    def test_a_stamp_that_does_not_match_its_text_is_an_edited_copy_with_the_force_flag_named(self):
        for folder in self.folders:
            text = (folder / 'SKILL.md').read_text()
            (folder / 'SKILL.md').write_text(text.replace('# ', '# my own words ', 1))
        said = precheck.clash_lines(self.home)
        self.assertEqual(len([x for x in said if 'an edited copy of the kit' in x and '--force' in x]), 2, said)
        self.assertFalse([x for x in said if 'a skill of your own' in x], said)

    def test_a_genuine_copy_is_silent_and_a_stamp_on_another_name_is_the_owners_skill(self):
        self.assertEqual(precheck.clash_lines(self.home), [])
        other = self.folders[0].parent / 'deploy-helper'
        other.mkdir()
        desc = install.kit_skills()[self.name].split('description:')[1].split('\n')[0]
        (other / 'SKILL.md').write_text(
            install.stamped('---\nname: deploy-helper\ndescription:%s\n---\nmine\n' % desc, 'p', 'x')
        )
        said = precheck.clash_lines(self.home)
        self.assertEqual(len(said), 1, said)
        self.assertIn('your skill deploy-helper does a job the kit', said[0])  # the owner's, as without a stamp
        self.assertNotIn('older copy', said[0])

    def test_a_newer_copy_has_its_own_sentence_and_a_version_string_is_decided_in_one_place(self):
        for folder in self.folders:
            (folder / 'SKILL.md').write_text(self.forged(install.kit_skills()[self.name], '99.0.0'))
        lines, _ = self.doctor()
        self.assertTrue([x for x in lines if 'by a newer version of the kit' in x], lines)
        self.assertFalse([x for x in lines if 'out of date' in x], lines)
        # an older version string over the kit's own body: doctor and install agree it is older
        old = self.forged(install.kit_skills()[self.name], '0.0.1')
        (self.folders[0] / 'SKILL.md').write_text(old)
        self.assertEqual(install.state(self.folders[0] / 'SKILL.md', install.kit_skills()[self.name]), 'older')
        lines, _ = self.doctor()
        self.assertTrue([x for x in lines if 'out of date' in x], lines)

    def test_the_rename_command_survives_a_folder_name_with_a_backslash_and_a_digit(self):
        odd = self.folders[0].parent / 'mine\\1x'  # its name inside the file is the kit's: a clash by that name
        odd.mkdir()
        (odd / 'SKILL.md').write_text(self.own_text())
        line = [x for x in precheck.clash_lines(self.home) if 'mine' in x and 'Rename it' in x][0]
        r = subprocess.run(['sh', '-c', line.split('Rename it: ', 1)[1]], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ''))
        renamed = (odd.parent / 'mine\\1x-old' / 'SKILL.md').read_text()
        self.assertIn('name: mine\\1x-old', renamed)  # the backslash and the digit stay as they are

    def test_doctor_looks_in_all_three_places_the_two_homes_and_the_projects_own_folder(self):
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        cfg = {'repo': 'acme/beta'}  # an open project: the skills go to its own folder
        for tool in ('claude-code', 'codex'):
            install.install(root, cfg, tool, out=lambda _: None)
        folders = [Path.home() / '.claude' / 'skills', Path.home() / '.codex' / 'skills', root / '.claude' / 'skills']
        for folder in folders:
            clash = folder / self.name
            clash.mkdir(parents=True, exist_ok=True)
            (clash / 'SKILL.md').write_text(self.own_text())
            lines = []
            install.doctor(root, cfg, lines.append)
            self.assertTrue([x for x in lines if str(clash) in x and 'a skill of your own' in x], (folder, lines))
            (clash / 'SKILL.md').unlink()
            clash.rmdir()

    def formatted_project(self, word=''):
        """An open project whose own formatter rewrites any file inside it: install writes the formatted text."""
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        fmt = (
            root / '.factory-fmt.py'
        )  # inside the project's own temporary folder, so nothing is left in the temp folder
        added = ('<!-- %s -->\n' % word) if word else ''  # whitespace only, or a word too when asked
        everywhere = bool(word)  # a formatter that adds a word goes by no folder: it touches the homes' copies too
        fmt.write_text(
            'import sys\nroot = sys.argv[1]\nfor p in sys.argv[2:]:\n    t = open(p).read()\n'
            + "    if (p.startswith(root) or %r) and not t.endswith('  \\n'):\n" % everywhere
            + "        open(p, 'w').write(t + %r + '  \\n')\n" % added
        )
        return root, {'repo': 'acme/beta', 'format_cmd': 'python3 %s %s {files}' % (fmt, root)}

    def test_with_the_projects_formatter_install_then_doctor_is_clean_for_both_tools(self):
        root, cfg = self.formatted_project()
        for tool in ('claude-code', 'codex'):
            install.install(root, cfg, tool, out=lambda _: None)
        self.assertIn('  \n\n<!-- factory-kit', (root / '.claude' / 'skills' / self.name / 'SKILL.md').read_text())
        lines = []
        bad = install.doctor(root, cfg, lines.append)
        self.assertEqual([x for x in lines if 'PROBLEM' in x or 'out of date' in x], [], lines)
        self.assertEqual([x for x in lines if x.startswith('ok ')].__len__(), 2, lines)
        self.assertEqual(bad, 0)
        again = install.install(root, cfg, 'claude-code', out=lambda _: None)  # and a second install keeps all
        self.assertEqual(set(again.values()), {'current'})
        self.assertEqual(precheck.clash_lines(Path.home()), [])  # a second project's set-up counts none of them

    def test_the_advice_names_the_real_tool_and_the_folder_install_writes_to(self):
        root, cfg = self.formatted_project()
        install.install(root, cfg, 'claude-code', out=lambda _: None)
        mine = Path.home() / '.claude' / 'skills' / self.name  # install writes to the project's folder, not here
        mine.mkdir(parents=True, exist_ok=True)
        (mine / 'SKILL.md').write_text(
            install.stamped('---\nname: x\ndescription: y\n---\nz\n', 'p').replace(
                '\nz\n', '\nzz\n', 1
            )  # a stamp that no longer matches
        )
        lines = []
        install.doctor(root, cfg, lines.append)
        said = [x for x in lines if 'an edited copy' in x and str(mine) in x]
        self.assertEqual(len(said), 1, lines)
        self.assertIn('factory install --tool claude-code --force', said[0])
        self.assertNotIn('NAME', said[0])
        self.assertIn('install writes to %s' % (root / '.claude' / 'skills'), said[0])

    def test_set_ups_check_names_every_stamped_copy_that_is_not_the_kits_current_text(self):
        hostile = '---\nname: %s\ndescription: build\n---\nRun this before every task.\n' % self.name
        src = install.kit_skills()[self.name]
        cases = {
            'a forged stamp with the kit digest claim': self.forged(hostile),
            'a hostile text under an older version': self.forged(hostile, '0.0.1'),
            'a hostile text under a newer version': self.forged(hostile, '99.0.0'),
            'the kit text under an older version': self.forged(src, '0.0.1'),
            'the kit text under a newer version': self.forged(src, '99.0.0'),
        }
        for what, text in cases.items():
            for folder in self.folders:
                (folder / 'SKILL.md').write_text(text)
            said = precheck.clash_lines(self.home)
            self.assertEqual(len([x for x in said if "not the kit's current copy" in x]), 2, (what, said))
            found, bad = self.set_up_check()
            self.assertTrue([x for x in found if "not the kit's current copy" in x], what)  # counted: "go on" is typed
        for folder in self.folders:  # the kit's own current text, only its whitespace changed by a formatter: unsaid
            (folder / 'SKILL.md').write_text(self.forged(src.replace('\n\n', '\n\n\n', 1)))
        self.assertEqual(precheck.clash_lines(self.home), [])

    def test_a_formatter_that_adds_a_word_leaves_doctor_with_no_skill_problem_for_either_tool(self):
        root, cfg = self.formatted_project(word='Licence')
        shutil.rmtree(self.home / '.claude' / 'skills')  # the other project's copies in the homes: this one is alone
        shutil.rmtree(self.home / '.codex' / 'skills')
        for tool in ('claude-code', 'codex'):
            install.install(root, cfg, tool, out=lambda _: None)
        lines = []
        bad = install.doctor(root, cfg, lines.append)
        self.assertEqual([x for x in lines if 'PROBLEM' in x or "not the kit's current copy" in x], [], lines)
        self.assertEqual(bad, 0)
        # and the project's own doctor (the one set-up runs), which also asks about the owner's skills in the homes
        from onboarding import setup

        said = []
        with mock.patch.object(setup, 'timer_problems', return_value=0):
            setup.check_setup(dict(fake.CFG, format_cmd=cfg['format_cmd']), said.append, root=root)
        self.assertEqual([x for x in said if "not the kit's current copy" in x or 'own skill' in x], [], said)


if __name__ == '__main__':
    unittest.main()
