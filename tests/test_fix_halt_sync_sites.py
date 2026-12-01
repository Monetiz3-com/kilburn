"""A halt that is only a page press or a mark on GitHub (no file here yet) is read just before the branch update and
just before the machine gives its approval of a small manifest, not only before the merge."""

from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_mergejob
import test_short_manifest

from sfk import halts, mergejob


def raise_the_halt(root):
    """What `halts.sync` does for a halt that GitHub holds and this computer has no file for yet."""

    def sync(*a, **k):
        mergejob.merge_halt_file(root).parent.mkdir(parents=True, exist_ok=True)
        mergejob.merge_halt_file(root).write_text('the owner halted the factory\n')
        return ['lander']

    return mock.patch.object(halts, 'sync', sync)


class BeforeTheBranchUpdate(test_mergejob.MergeJob):
    def test_a_remote_halt_stops_the_update_of_a_branch_behind_main(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.p.main_commit('main moves on', {'src/other.txt': 'o\n'})  # protection requires an up-to-date branch
        with raise_the_halt(self.p.root):
            lines, _ = self.p.run()
        self.assertEqual((self.p.gh.updates, self.p.gh.merges), ([], []))
        self.assertIn('halted before landing', lines[0])


class BeforeTheSmallManifestsApproval(test_short_manifest.MergeJob):
    def test_a_remote_halt_stops_the_machines_approval_of_a_small_manifest(self):
        self.card(kind='small')
        pr = self.spec()
        with raise_the_halt(self.p.root):
            lines, _ = self.p.run()
        given = [r for r in self.p.gh.reviews(pr['number']) if r['user']['login'] == 'bot-merge']
        self.assertEqual((given, self.p.gh.merges), ([], []))
        self.assertIn('halted before landing', lines[0])


for _cls, _base, _own in (
    (BeforeTheBranchUpdate, test_mergejob.MergeJob, 'test_a_remote_halt_stops_the_update_of_a_branch_behind_main'),
    (
        BeforeTheSmallManifestsApproval,
        test_short_manifest.MergeJob,
        'test_a_remote_halt_stops_the_machines_approval_of_a_small_manifest',
    ),
):
    for _name in [n for n in dir(_base) if n.startswith('test_') and n != _own]:
        setattr(_cls, _name, None)  # the base class's own tests are not this file's

del _cls, _base, _own, _name
