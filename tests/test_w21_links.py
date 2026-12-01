"""A command of the change can leave a symbolic link in the tree, or swap a folder for one, and the kit's own reads,
writes and unlinks after the command would follow it to a host file. The kit refuses a link that leaves the tree after
every command, never unlinks or writes through one, and says nothing of the host path it was pointed at."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from repo_helpers import Project, manifest
from sfk import common, mergejob


class LinksOutOfTheTree(unittest.TestCase):
    def setUp(self):
        self.addCleanup(mock.patch.stopall)
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()

    def host_file(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, 'host-secret.txt')
        Path(path).write_text('HOSTSECRETTEXT')
        return folder, path

    def test_a_command_that_leaves_a_link_out_of_the_tree_is_refused_and_a_link_inside_is_not(self):
        p = Project()
        folder, host = self.host_file()
        conf = json.loads((p.root / '.factory/config.json').read_text())
        conf.update(test_cmd='ln -s %s src/out.txt' % host)
        p.main_commit('cfg', dict(manifest('T1', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        p.pr('T1', {'src/feature.txt': 'x'})
        lines, out = p.run()
        said = ' '.join(lines + out + [c['body'] for c in p.gh.comments(1)])
        self.assertNotIn('merged', said)
        self.assertIn('a link that leaves the work folder: src/out.txt', said)
        self.assertNotIn('HOSTSECRETTEXT', said)
        conf.update(test_cmd='ln -s feature.txt src/in.txt')
        q = Project()
        q.main_commit('cfg', dict(manifest('T1', ['src/**'], 'true'), **{'.factory/config.json': conf}))
        q.pr('T1', {'src/feature.txt': 'x'})
        self.assertIn('merged', ' '.join(q.run()[0]))

    def test_an_acceptance_file_removed_under_a_folder_a_command_made_a_link_is_not_followed_to_the_host(self):
        folder, host = self.host_file()
        with tempfile.TemporaryDirectory() as work:
            os.makedirs(os.path.join(work, 'tests'))
            os.symlink(folder, os.path.join(work, 'tests', 'acceptance'))  # a folder swapped for a link
            cfg = {'acceptance_tests': ['tests/acceptance/**']}
            with mock.patch.object(
                mergejob, 'git', return_value=mock.Mock(stdout='tests/acceptance/host-secret.txt\0')
            ):
                with self.assertRaises(common.TreeLink):
                    mergejob.without_acceptance(work, cfg)
        self.assertEqual(Path(host).read_text(), 'HOSTSECRETTEXT')

    def test_a_test_that_swaps_the_stubbed_file_for_a_link_is_refused_once_on_the_head_and_the_host_file_is_kept(self):
        """Through `process`: the spec's judging command runs each added test with the others replaced by a passing
        stub; the real one swaps the stub for a link to a host file. The restore of the stub's text must not write
        through it, and the refusal is posted on the head once, not an error every pass."""
        from test_mergejob import HEAD

        folder, host = self.host_file()
        a = 'tests/acceptance/T5/test_a.py'
        fail = 'class %s(unittest.TestCase):\n    def test_%s(self):\n        self.assertEqual(1, 2)\n'
        swap = (
            '        import os\n        if "assertEqual" not in open(%r).read():\n'
            '            os.remove(%r)\n            os.symlink(%r, %r)\n' % (a, a, host, a)
        )
        p = Project(
            {
                'acceptance_tests': ['tests/acceptance/**/test_*.py'],
                'acceptance_test_cmd': 'python3 -m unittest {path}',
            }
        )
        files = manifest('T5', ['src/**'], 'python3 -m unittest %s tests/acceptance/T5/test_b.py' % a)
        files[a] = HEAD + fail % ('A', 'a')
        files['tests/acceptance/T5/test_b.py'] = HEAD + (fail % ('B', 'b')).replace(
            '        self.assertEqual', swap + '        self.assertEqual'
        )
        p.pr('T5.s', files)
        first = p.run()[0][0]
        self.assertNotIn('error', first.split(':')[0])
        said = [c['body'] for c in p.gh.comments(1)]
        self.assertEqual(len(said), 1, said)  # the reason is posted on the head
        self.assertIn('link', said[0])
        self.assertEqual(Path(host).read_text(), 'HOSTSECRETTEXT')
        p.run()
        self.assertEqual(len(p.gh.comments(1)), 1)  # and the head is not graded again

    def test_a_link_found_by_the_kits_own_read_is_a_refusal_posted_once_and_not_graded_again(self):
        """The catch alone: `grade_run` raising TreeLink (the finally of a stubbed run replacing a Refusal) is a
        refusal of the head, not an error line every pass."""
        p = Project()
        p.main_commit('cfg', manifest('T1', ['src/**'], 'true'))
        p.pr('T1', {'src/feature.txt': 'x'})
        link = common.TreeLink('a link of the work folder leads out of it: tests/acceptance/test_b.py')
        with mock.patch.object(mergejob, 'grade_run', side_effect=link):
            first = p.run()[0][0]
            p.run()
        self.assertNotIn('error', first.split(':')[0])
        said = [c['body'] for c in p.gh.comments(1)]
        self.assertEqual(len(said), 1, said)
        self.assertIn('leads out of it', said[0])

    def test_a_cache_folder_a_command_made_a_link_is_not_kept_with_its_host_files(self):
        from sfk import gateprofile

        folder, host = self.host_file()
        cache = gateprofile.CACHES[0]
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory() as store:
            os.makedirs(os.path.dirname(os.path.join(home, cache)) or home, exist_ok=True)
            os.symlink(folder, os.path.join(home, cache))
            gateprofile.copy_caches(home, store)
            self.assertFalse(os.path.exists(os.path.join(store, cache)))
            os.unlink(os.path.join(home, cache))
            os.makedirs(os.path.join(home, cache))
            Path(home, cache, 'jar').write_text('real')
            gateprofile.copy_caches(home, store)
            self.assertEqual(Path(store, cache, 'jar').read_text(), 'real')  # a real cache is kept as it was

    def test_a_judging_command_that_names_a_host_path_is_refused_without_the_path(self):
        from sfk import common as c

        folder, host = self.host_file()
        cfg = c.merge(c.DEFAULTS, c.with_gate_profile({'gate_profile': 'python-unittest'}))
        with tempfile.TemporaryDirectory() as work:
            for rel, text in manifest('T5', ['src/**'], 'python3 -m unittest ' + host).items():
                Path(work, rel).parent.mkdir(parents=True, exist_ok=True)
                Path(work, rel).write_text(text if isinstance(text, str) else json.dumps(text))
            said = mergejob.judge_problem(work, {'target': 'T5'}, cfg, [], [])
        self.assertIn('a path outside the tree', said)
        self.assertNotIn(host, said)


if __name__ == '__main__':
    unittest.main()
