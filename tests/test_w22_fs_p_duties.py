"""A duty is shown open only while the state it names is still true, read now from the project; a project that is set
up and cut over gets no take-over on a second day's look. Through the status page's lines and `factory fresh --look`."""

import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_41 as base
from freshstart import duties, older

TIMED = base.TIMED


class Open(base.InPlace):
    """The helpers of the in-place tests, and none of its tests."""

    def lines(self, todo, files=None, **settings):
        self.project(files)
        return duties.page_lines(self.root, dict(base.CFG, fresh_duties=todo, **settings))

    def test_a_timed_job_is_open_while_its_workflow_is_on_main_and_not_after(self):
        todo = ['timed_job_writes:nightly.yml']
        self.assertEqual(len(self.lines(todo, {'.github/workflows/nightly.yml': TIMED})), 1)
        self.assertEqual(self.lines(todo), [])  # the schedule's removal on main: nothing is said

    def test_a_timed_job_left_in_the_folder_but_gone_from_main_is_no_duty(self):
        todo = ['timed_job_writes:nightly.yml']
        self.project()  # main holds no such workflow
        folder = self.root / '.github' / 'workflows'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'nightly.yml').write_text(
            TIMED + '# gh pr merge --auto\n'
        )  # the folder was not brought up to date: main is what counts
        self.assertEqual(duties.page_lines(self.root, dict(base.CFG, fresh_duties=todo)), [])

    def test_a_timed_job_renamed_on_main_keeps_the_duty_open(self):
        todo = ['timed_job_writes:nightly.yml']
        renamed = {'.github/workflows/weekly.yml': TIMED}  # the named file is gone, another with a timer stands
        self.assertEqual(len(self.lines(todo, renamed)), 1)
        self.assertEqual(self.lines(todo), [])  # no timer left: the duty is done

    def test_hiding_and_the_deploy_answer_are_open_until_the_settings_hold_them(self):
        for key in ('keep_visible', 'merge_hooks', 'checks_read_instruction_files', 'large'):
            self.assertEqual(len(self.lines([key], surface_choice='')), 1, key)
            self.assertEqual(self.lines([key], surface_choice='hidden'), [], key)
        self.assertEqual(len(self.lines(['deploy_sign:x.sh'])), 1)
        self.assertEqual(self.lines(['deploy_sign:x.sh'], deploy_handling='no, nothing goes live here'), [])

    def test_an_older_install_is_open_until_set_up_has_stamped_the_settings(self):
        self.project()
        cfg = dict(base.CFG, fresh_duties=['older_install'])
        self.assertEqual(len(duties.page_lines(self.root, cfg)), 1)
        body = older.sign(self.root, dict(cfg))
        older.keep(self.root, body)  # what set-up writes: the stamp, and its own copy of the digest
        self.assertEqual(duties.page_lines(self.root, body), [])

    def test_a_duty_with_no_state_to_read_stays_open_and_an_open_list_still_numbers_what_is_left(self):
        lines = self.lines(['outside_wiring', 'deploy_sign:x.sh'], deploy_handling='no, nothing goes live here')
        self.assertEqual(len(lines), 1)
        self.assertIn('(1) The administrator does: name what outside the repository deploys it', lines[0])
        self.assertNotIn('(2)', lines[0])

    def look(self, **settings):
        self.project({'.github/workflows/nightly.yml': TIMED}, settings)
        return self.main(['fresh', '--look', '--answers', self.answers()])

    def answers(self):
        said = self.root.parent / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no'}))
        return str(said)

    def test_a_look_on_a_project_that_is_set_up_and_cut_over_has_no_take_over_to_carry_out(self):
        code, out, err = self.look(lander='factory', adoption='enforce', kit_setup='x' * 64)
        self.assertEqual(code, 0, out + err)
        self.assertIn('no take-over is left to carry out', out)
        self.assertNotIn('Next:', out)
        self.assertNotIn('factory fresh --yes', out)
        code, out, err = self.look()  # the same project not yet cut over still gets the way forward
        self.assertIn('Next:', out)


for _n in [n for n in dir(base.InPlace) if n.startswith('test_')]:
    setattr(Open, _n, None)


if __name__ == '__main__':
    unittest.main()
