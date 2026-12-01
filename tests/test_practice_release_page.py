"""The practice guide's release step, followed as the owner follows it, under the real checks: after the five settings
are merged into a practice project every command stops and says which settings run a release and what to do; the owner
runs set-up, answers no and types the words the page gives; then nothing stops, and a different command voids that
answer. The page and the walk say the same words."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import chatside, deploysigns, repo, signscan
from test_w22_fs_07_scan import project

from fake import CFG
from repo_helpers import commit_all, git_, write
from sfk import approvals, common

GUIDE = (Path(__file__).resolve().parent.parent / 'docs' / 'PRACTICE.md').read_text()
FIVE = {
    'staging_cmd': 'echo "staging $FACTORY_RELEASE_SHA" >> "/p/.factory/practice-release/log"',
    'production_cmd': 'echo "$FACTORY_RELEASE_SHA" >> "/p/.factory/practice-release/versions"',
    'verify_cmd': 'test ! -e "/p/.factory/practice-release/fail"',
    'rollback_cmd': "sed '$d' /p/.factory/practice-release/versions > /p/v.new && mv /p/v.new /p/versions",
    'running_cmd': 'tail -n 1 "/p/.factory/practice-release/versions"',
}


class TheReleaseStep(unittest.TestCase):
    def setUp(self):
        self.root = project({'src/a.py': 'x = 1\n'})
        self.cfg = dict(CFG, mode='practice', approval_store=str(self.root.parent / 'records'), owners=['olive'])
        approvals.make_key(self.root.parent / 'records')
        write(self.root, {'.factory/config.json': json.dumps(FIVE)})
        commit_all(self.root, 'the five settings are merged')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')

    def problems(self):
        return common.config_problems(self.cfg, self.root)

    def test_the_page_says_what_the_walk_does(self):
        step = GUIDE[GUIDE.index('### Step `release-rolled-back`') :].split('### Step `rollback-refused`')[0]
        self.assertIn('run set-up again', step)
        self.assertIn(deploysigns.TYPED, step)
        self.assertIn('merge the settings pull request it opens', step)
        self.assertNotRegex(step, r'(?i)cannot')

    def test_after_the_merge_every_command_stops_and_the_words_name_the_cause_and_the_next_step(self):
        said = ' '.join(self.problems())
        self.assertIn('your own settings run a release after a landing', said)
        for key in ('staging_cmd', 'production_cmd', 'rollback_cmd'):
            self.assertIn(key, said)
        self.assertIn('Type your answer in set-up: does a merge here put anything live?', said)
        self.assertNotIn('deploy files', said)
        self.assertNotRegex(said, r'(?i)cannot')
        self.assertNotIn('verify_cmd', said)  # a check is not a release

    def test_the_owner_follows_the_page_and_nothing_stops_then(self):
        words = re.search(r'type `([^`]+)` yourself', GUIDE).group(1)
        body = dict(self.cfg, deploy_goes_live='no', mode='practice')
        with _paths.real_owner_checks(), mock.patch.object(common, 'need_terminal', lambda: None):
            with mock.patch('builtins.input', lambda prompt='': words):  # the owner types the page's words
                out = []
                chatside.settle(body, self.root, out.append)
        self.assertIn('Your words that nothing goes live here are recorded.', out)
        self.cfg['deploy_goes_live'] = 'no'
        self.assertEqual(self.problems(), [])

    def test_the_words_of_the_page_are_the_ones_the_check_wants(self):
        self.assertEqual(re.search(r'type `([^`]+)` yourself', GUIDE).group(1), deploysigns.TYPED)

    def test_another_command_voids_the_answer(self):
        body = dict(self.cfg, deploy_goes_live='no')
        with _paths.real_owner_checks(), mock.patch.object(common, 'need_terminal', lambda: None):
            with mock.patch('builtins.input', lambda prompt='': deploysigns.TYPED):
                chatside.settle(body, self.root, lambda *_: None)
        self.cfg['deploy_goes_live'] = 'no'
        self.assertEqual(self.problems(), [])
        write(self.root, {'.factory/config.json': json.dumps(dict(FIVE, production_cmd='rsync -a . prod:/srv'))})
        commit_all(self.root, 'the production command changed')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        self.assertIn('your own settings run a release after a landing', ' '.join(self.problems()))

    def test_the_answer_typed_in_a_careful_place_stands_three_days_later_and_not_after_a_change(self):
        body = dict(self.cfg, deploy_goes_live='no')
        with _paths.real_owner_checks(), mock.patch.object(common, 'need_terminal', lambda: None):
            with mock.patch('builtins.input', lambda prompt='': deploysigns.TYPED):
                chatside.settle(body, self.root, lambda *_: None)
        self.cfg['deploy_goes_live'] = 'no'
        later = signscan.time.time() + 3 * signscan.DAY
        with mock.patch.object(signscan.time, 'time', lambda: later):
            self.assertTrue(any('run doctor to look again' in x for x in deploysigns.signs(self.root)))
            self.assertEqual(self.problems(), [])  # nothing changed: the answer stands, only the read is old
            write(self.root, {'.factory/config.json': json.dumps(dict(FIVE, staging_cmd='true'))})
            commit_all(self.root, 'a setting changed')
            git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
            self.assertTrue(self.problems())  # a setting's value changed: asked again

    def test_the_sentence_for_other_files_is_the_old_one(self):
        self.assertIn('deploy files', repo.PRACTICE_GOES_LIVE)
        self.assertIn('these files can put the project live', repo.no_needs(['deploy.sh']))
        self.assertIn('your own settings run a release', repo.no_needs(['settings: staging_cmd']))


class TheAnswerOverFilesThatWereNotRead(unittest.TestCase):
    """A typed "no" does not stand over files nobody listed or searched: a damaged, shallow or blob-less clone read
    offline does that with no attacker."""

    def setUp(self):
        self.root = project({'src/a.py': 'x = 1\n'})
        self.cfg = dict(CFG, mode='practice', approval_store=str(self.root.parent / 'records'), owners=['olive'])
        approvals.make_key(self.root.parent / 'records')
        self.settings = {'deploy_goes_live': 'no'}

    def type_no(self):
        body = dict(self.cfg, **self.settings)
        with _paths.real_owner_checks(), mock.patch.object(common, 'need_terminal', lambda: None):
            with mock.patch('builtins.input', lambda prompt='': deploysigns.TYPED):
                out = []
                chatside.settle(body, self.root, out.append)
        self.cfg.update(self.settings)
        return body, out

    def failing(self, *commands):
        real = signscan.common.git

        def git(root, *a, **k):
            if a[:1] and a[0] in commands:
                return subprocess.CompletedProcess(a, 128, '', 'fatal: bad object')
            return real(root, *a, **k)

        signscan.CACHE.clear()  # what was read a moment ago is not what the failing git is asked now
        signscan.TREES.clear()
        return mock.patch.object(signscan.common, 'git', git)

    def said(self):
        return ' '.join(common.config_problems(self.cfg, self.root))

    def test_c_a_tree_that_cannot_be_listed_or_searched_is_not_a_clean_one(self):
        self.type_no()
        self.assertEqual(common.config_problems(self.cfg, self.root), [])
        with self.failing('ls-tree', 'grep'):
            self.assertIn(repo.READ_FAILED, self.said())
        self.assertEqual(common.config_problems(self.cfg, self.root), [])  # read again, the answer stands

    def test_b2_a_search_that_fails_over_a_new_file_does_not_believe_the_answer(self):
        self.type_no()
        write(self.root, {'ship.sh': 'rsync -a . prod:/srv\n'})
        commit_all(self.root, 'a file lands')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        with self.failing('grep'):
            self.assertIn(repo.READ_FAILED, self.said())
        self.assertIn('ship.sh', ' '.join(deploysigns.signs(self.root)))  # read properly, the file is found
        self.assertTrue(common.config_problems(self.cfg, self.root))  # and the answer no longer holds

    def test_f_a_no_is_not_recorded_while_the_read_fails_and_stays_unproven_after(self):
        with self.failing('ls-tree', 'grep'):
            body, out = self.type_no()
        self.assertIn(repo.READ_FAILED, '\n'.join(out))
        self.assertEqual(body['deploy_goes_live'], 'unsure')  # kept as not sure
        self.assertEqual(list(Path(self.cfg['approval_store']).glob('*.json')), [])  # nothing recorded
        with self.failing('ls-tree', 'grep'):
            self.assertIn(repo.READ_FAILED, self.said())

    def test_the_checkout_is_not_the_origins_files_when_no_branch_of_the_origin_was_read(self):
        self.type_no()
        other = Path(tempfile.mkdtemp()) / 'c'
        git_(self.root, 'clone', '-q', str(self.root.parent / 'origin.git'), str(other))
        write(other, {'ship.sh': 'rsync -a . prod:/srv\n'})
        commit_all(other, 'ship lands')
        git_(other, 'push', '-q', 'origin', 'HEAD:main')
        for ref in git_(self.root, 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin').split():
            git_(self.root, 'update-ref', '-d', ref)  # a pruned clone: no tracking refs, and the checkout lacks ship.sh
        self.assertFalse((self.root / 'ship.sh').exists())
        signscan.CACHE.clear()  # a later command: the memo of the minute before is not this read
        signscan.TREES.clear()
        signs = deploysigns.signs(self.root)
        self.assertTrue(any(x.startswith('not read: the files of the origin') for x in signs), signs)
        self.assertIn(repo.FIRST_COMMIT, self.said())  # no tracking ref at all: push the first commit, or fetch

    def test_an_answer_is_not_recorded_while_the_origin_cannot_be_reached(self):
        write(self.root, {'deploy.sh': 'scp a b\n'})
        commit_all(self.root, 'a sign')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        git_(self.root, 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        body, out = self.type_no()
        self.assertIn(repo.UNREACHED, '\n'.join(out))
        self.assertEqual(body['deploy_goes_live'], 'unsure')
        self.assertEqual(list(Path(self.cfg['approval_store']).glob('*.json')), [])

    def test_a_new_project_whose_origin_holds_no_commit_is_told_to_push_the_first_one(self):
        new = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', '--bare', str(new / 'origin.git')], check=True)
        mine = new / 'project'
        mine.mkdir()
        git_(mine, 'init', '-q', '-b', 'main')
        write(mine, {'deploy.sh': 'scp a b\n'})
        git_(mine, 'config', 'user.email', 'a@b.c')
        git_(mine, 'config', 'user.name', 'a')
        commit_all(mine, 'the first commit, not pushed')
        git_(mine, 'remote', 'add', 'origin', str(new / 'origin.git'))
        self.root = mine
        body, out = self.type_no()
        self.assertIn(repo.FIRST_COMMIT, '\n'.join(out))
        self.assertIn('push the first commit to the origin', repo.FIRST_COMMIT)
        self.assertNotIn('run doctor', repo.FIRST_COMMIT)
        self.assertEqual(body['deploy_goes_live'], 'unsure')
        self.assertEqual(list(Path(self.cfg['approval_store']).glob('*.json')), [])
        self.assertIn(repo.FIRST_COMMIT, self.said())

    def test_an_address_that_was_not_confirmed_says_to_confirm_it(self):
        write(self.root, {'deploy.sh': 'scp a b\n'})
        commit_all(self.root, 'a sign')
        git_(self.root, 'push', '-q', 'origin', 'HEAD:main')
        said = 'the address of origin, x, was never confirmed: run set-up again and say yes at its question'
        with mock.patch('freshstart.older.address_problem', lambda root: said):
            signscan.CACHE.clear()
            signscan.TREES.clear()
            body, out = self.type_no()
            self.assertIn(repo.CONFIRM_ADDRESS, '\n'.join(out))
            self.assertIn('confirm the address of origin in set-up', repo.CONFIRM_ADDRESS)
            self.assertIn(repo.CONFIRM_ADDRESS, self.said())
        self.assertEqual(list(Path(self.cfg['approval_store']).glob('*.json')), [])

    def test_a_read_that_only_looks_old_is_not_sure_but_is_not_a_failed_one(self):
        self.type_no()
        later = signscan.time.time() + 3 * signscan.DAY
        with mock.patch.object(signscan.time, 'time', lambda: later):
            said = self.said()
        self.assertIn('run doctor to look again', ' '.join(deploysigns.signs(self.root)) or said)
        self.assertNotIn(repo.READ_FAILED, said)


if __name__ == '__main__':
    unittest.main()
