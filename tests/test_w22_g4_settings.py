"""A pull request that changes `deploy_files_ok` (or shortens `agent_deny`) in the project's settings lands only on the
owner's record, through the merge job, like every change that lowers a guard: an agent's branch cannot carry the
settings file at all, and the kit's settings branch waits for the owner's approval of that exact version."""

import json
import unittest
from pathlib import Path

import test_mergejob as mj
import test_w18_cutover as base

CONFIG = base.CONFIG


class OnlyOnTheOwnersRecord(unittest.TestCase):
    setUp = base.SettingsChange.setUp
    open_change = base.SettingsChange.open_change
    item = base.SettingsChange.item
    approve = base.SettingsChange.approve

    def answer(self, pr, value, hour, version=''):
        """An owner's answer at its own time: the newest answer decides, so no two may share a time."""
        from sfk import approvals

        approvals.Store(self.store).put(
            {
                'item': self.item(pr),
                'version': version or pr['head']['sha'],
                'value': value,
                'who': 'the-owner',
                'at': '2030-01-01T%02d:00:00Z' % hour,
                'via': 'test',
            }
        )

    machine = base.SettingsChange.machine
    main_settings = base.SettingsChange.main_settings

    def give_main(self, **keys):
        body = dict(json.loads((Path(self.p.root) / CONFIG).read_text()), **keys)
        self.p.main_commit('keys', {CONFIG: body})

    def test_a_path_added_to_the_list_lands_only_on_the_owners_approval_of_that_version(self):
        pr = self.open_change(deploy_files_ok=['tests/helper.sh'])
        self.machine()
        self.assertEqual(self.p.gh.merges, [], 'nothing lands without the owner')
        self.assertEqual(self.p.gh.status_of(pr['head']['sha'], 'factory/review')['state'], 'pending')
        self.answer(pr, 'approve', 10, version='0' * 40)  # an approval of another version
        self.machine()
        self.assertEqual(self.p.gh.merges, [])
        self.answer(pr, 'hold', 11)
        self.machine()
        self.assertEqual(self.p.gh.merges, [])
        self.answer(pr, 'approve', 12)
        self.machine()
        self.assertEqual(self.main_settings()['deploy_files_ok'], ['tests/helper.sh'])

    def test_a_shorter_deny_list_lands_only_on_the_owners_approval_too(self):
        self.give_main(agent_deny=['make deploy', 'ssh *'])
        pr = self.open_change(agent_deny=['make deploy'])
        self.machine()
        self.assertEqual(self.p.gh.merges, [])
        self.approve(pr)
        self.machine()
        self.assertEqual(self.main_settings()['agent_deny'], ['make deploy'])

    def test_the_key_is_a_guard_the_owner_is_told_lowers(self):
        from reporting import settingswords

        said = settingswords.words({}, {'deploy_files_ok': ['tests/helper.sh']}, {'deploy_files_ok': []})
        self.assertIn('Turns a guard off or widens what runs', said)
        self.assertIn('(lowers)', said)


class AnAgentsBranch(unittest.TestCase):
    def test_a_task_branch_that_carries_the_settings_file_is_refused_whatever_it_changes(self):
        from repo_helpers import Project, manifest

        for key, value in (('deploy_files_ok', ['tests/helper.sh']), ('agent_deny', [])):
            p = Project(files=mj.FEATURE)
            p.main_commit('wide', manifest('T2', ['**'], 'true'))  # even a task that may change every path
            body = json.loads((Path(p.root) / CONFIG).read_text())
            pr = p.pr('T2', {CONFIG: dict(body, **{key: value})}, msg=key)
            lines, _ = p.run()
            self.assertIn('%s is not changeable by a behaviour task' % CONFIG, lines[-1], key)
            self.assertEqual(p.gh.merges, [], key)
            self.assertEqual(p.gh.status_of(pr['head']['sha'], 'factory/grader')['state'], 'failure', key)


if __name__ == '__main__':
    unittest.main()
