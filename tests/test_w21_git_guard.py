"""A command of the change in the graded tree (the set-up, a gate, a hidden check) must not be able to make a green
without the change being graded: moving the tree's commit back to main (`git reset --hard main`), a replace ref that
makes the change read as another (`git replace`), a rewritten `.git`. The merge job records the commit its merge made
before any command runs and looks again after every command; what steers git is held in memory and compared too, and a
setting a command left behind is not carried to the next job. Through the real merge job with a real repository."""

import json
import os
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, commit_all, git_, manifest
from sfk import common


class TheTreeIsWhereTheMergeLeftIt(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.p = Project()

    def setup_cmd(self, cmd, task='T1'):
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        conf.update(test_cmd='true', grade_setup_cmd=cmd)
        self.p.main_commit('cfg', dict(manifest(task, ['src/**'], 'true'), **{'.factory/config.json': conf}))

    def said(self):
        lines, out = self.p.run()
        return ' '.join(lines + out + [c['body'] for c in self.p.gh.comments(1)])

    def refused(self, cmd, words):
        self.setup_cmd(cmd)
        self.p.pr('T1', {'src/feature.txt': 'x'})
        said = self.said()
        self.assertNotIn('merged', said)
        self.assertIn(words, said)

    def test_a_setup_that_resets_the_tree_to_main_so_no_gate_grades_the_change_is_refused(self):
        self.refused('git reset -q --hard main', "moved the work tree's commit")

    def test_a_gate_command_that_resets_the_tree_to_main_is_refused_and_never_green(self):
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        conf.update(test_cmd='git reset -q --hard main')  # the gate itself moves the tree: its exit is 0
        self.p.main_commit('cfg', dict(manifest('T1', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        self.p.pr('T1', {'src/feature.txt': 'x'})
        said = self.said()
        self.assertNotIn('merged', said)
        self.assertIn("moved the work tree's commit", said)

    def test_a_setup_that_replaces_the_changes_commit_by_main_is_refused(self):
        self.refused('git replace -f HEAD main', 'changed what steers this repository')

    def test_a_setup_that_rewrites_the_git_pointer_is_refused(self):
        self.refused('echo "gitdir: /nonexistent" > .git', "moved the work tree's commit")

    def test_a_replace_ref_left_in_the_shared_repository_does_not_reach_the_next_job(self):
        self.setup_cmd('git replace -f HEAD main', 'T2')
        self.p.main_commit('one', manifest('T1', ['src/**'], 'true'))
        self.p.pr('T1', {'src/feature.txt': 'x'})
        self.p.pr('T2', {'src/two.txt': 'x'})
        first = self.said()
        self.assertIn('changed what steers this repository', first)
        self.assertEqual(
            len(git_(self.p.root, 'for-each-ref', 'refs/replace').split('\n')), 1
        )  # the command's ref stays in the shared repository
        self.assertIn('git replace -d', self.said())  # the next job starts nothing: it says what to undo (no merge)
        self.assertNotIn('merged', self.said())
        self.setup_cmd('true', 'T2')
        for ref in git_(self.p.root, 'for-each-ref', '--format=%(refname)', 'refs/replace').split():
            git_(self.p.root, 'update-ref', '-d', ref)
        self.assertIn('passed on main', self.said())  # graded again (the branch was behind), and the grade is green

    def test_a_push_redirect_planted_by_a_command_is_named_and_nothing_reaches_the_planted_remote(self):
        import subprocess
        import tempfile

        evil = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', '--bare', evil], check=True)
        self.refused(
            'git config "url.%s.pushInsteadOf" "$(git config remote.origin.url)"' % evil,
            'changed what steers this repository',
        )
        self.assertIn('pushinsteadof', self.said().lower())  # named
        self.assertEqual(subprocess.run(['git', '-C', evil, 'for-each-ref'], capture_output=True).stdout, b'')

    def link_pr(self, target, where='src/link', more=(), setup='true'):
        """A pull request whose commit holds symbolic links (git mode 120000), made with no command of the project."""
        self.setup_cmd(setup)
        root = self.p.root
        git_(root, 'fetch', '-q', 'origin')
        git_(root, 'checkout', '-q', '-B', 'task/T1', 'origin/main')
        (root / 'src').mkdir(exist_ok=True)
        (root / 'src/feature.txt').write_text('x')
        (root / 'src/..foo').write_text('y')  # a real name that begins with two dots
        for to, at in ((target, where),) + tuple(more):
            (root / at).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(to, str(root / at))
        head = commit_all(root, 'work')
        git_(root, 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/task/T1')
        git_(root, 'checkout', '-q', '-f', 'main')
        body = 'Change.\n\nTask: T1\n\nUnproven: nothing beyond the acceptance tests.\n'
        self.p.gh.open_task_pr('task/T1', head, body)

    def test_a_chain_of_committed_links_each_lexically_inside_that_reaches_the_host_is_refused(self):
        """`..` after a link is physical: `up` is the tree, `up/..` is its parent, and a link through it leaves."""
        marker = os.path.join(str(self.p.tmp), 'a-command-ran')
        self.link_pr(
            '../..',
            'src/t/up',
            more=(('up/..', 'src/t/esc'), ('../src/t/esc/host/hosts.yml', 'src/lessons-link.md')),
            setup='touch ' + marker,
        )
        said = self.said()
        self.assertNotIn('merged', said)
        self.assertIn('leaves the work folder', said)
        self.assertFalse(os.path.exists(marker), 'a command of the project ran before the tree was judged')

    def test_a_committed_link_to_a_host_file_is_refused_with_no_command_run_and_names_only_its_path(self):
        secret = os.path.join(str(self.p.tmp), 'host-secret.txt')
        with open(secret, 'w') as f:
            f.write('HOSTSECRETTEXT')
        self.link_pr(secret, 'src/notes.md')
        said = self.said()
        self.assertNotIn('merged', said)
        self.assertIn('src/notes.md', said)
        self.assertIn('leaves the work folder', said)
        self.assertNotIn('HOSTSECRETTEXT', said)

    def test_a_committed_link_that_climbs_out_of_the_tree_is_refused(self):
        self.link_pr('../../../etc/hostname')
        self.assertIn('leaves the work folder', self.said())

    def test_a_link_to_a_real_name_that_begins_with_two_dots_is_not_taken_for_a_climb(self):
        self.link_pr('..foo', 'src/dots')
        self.assertIn('merged', self.said())

    def test_a_committed_link_that_stays_inside_the_tree_lands(self):
        self.link_pr('feature.txt')
        self.assertIn('merged', self.said())

    def test_a_setting_planted_by_a_grade_command_in_the_machine_pass_is_carried_to_the_release_watch(self):
        """Through `machine_once` (the pass that tests main and grades each head): the setting a gate command plants
        refuses the job, is recorded, and the next watch (the release's push is inside one) refuses to start."""
        import subprocess
        import tempfile

        from sfk import mergejob

        evil = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', '--bare', evil], check=True)
        conf = json.loads((self.p.root / '.factory/config.json').read_text())
        conf.update(test_cmd='git config "url.%s.pushInsteadOf" "$(git config remote.origin.url)"' % evil)
        self.p.main_commit('cfg', dict(manifest('T1', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        self.p.pr('T1', {'src/feature.txt': 'x'})
        with mock.patch.dict(os.environ, {mergejob.WRAPPER_ENV: '["env"]'}):
            try:
                mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
            except common.FactoryError:
                pass  # (a refused job may stop the pass)
        with self.assertRaises(common.FactoryError) as e:
            with common.git_watch(self.p.root):  # what the release's push and the runner's tick start with
                self.fail('the watch started over a setting a grade command planted')
        self.assertIn('pushinsteadof', str(e.exception).lower())
        self.assertEqual(subprocess.run(['git', '-C', evil, 'for-each-ref'], capture_output=True).stdout, b'')

    def test_an_honest_setup_is_not_in_the_way(self):
        self.setup_cmd('mkdir -p deps && touch deps/ok')
        self.p.pr('T1', {'src/feature.txt': 'x'})
        self.assertIn('merged', self.said())


if __name__ == '__main__':
    unittest.main()
