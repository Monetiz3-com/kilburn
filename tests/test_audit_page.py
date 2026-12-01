"""The lines about the page, each proved through the real entry (the machine pass, the runner's tick)
and each seen to fail when the guarded line is removed (the report says which line)."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake import CFG  # noqa: F401  (puts scripts/ on the path)
from sfk import mergejob


class A8PageFromAMachinePass(unittest.TestCase):
    """A8 (T16): the page opens with no network, proved on the page a machine pass wrote."""

    def setUp(self):
        from test_w13_page import waiting_card

        self.dir = Path(tempfile.mkdtemp()) / 'site'
        self.addCleanup(mock.patch.stopall)
        # one card waits for the owner: the page the pass writes has an item with its buttons
        self.p, _ = waiting_card({'page_dir': str(self.dir), 'approve_url': 'https://approve.example.org/x'})
        mock.patch.dict(
            os.environ, {'FACTORY_NOW': '2030-01-01T09:00:00Z'}
        ).start()  # its own clock, never an earlier test's

    def test_the_machine_pass_writes_the_page_file_and_it_needs_nothing_from_the_network(self):
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        html = (self.dir / 'index.html').read_text()
        self.assertIn('Card 1', html + (self.dir / 'page.json').read_text())  # the card the pass found is on the page
        self.assertIn('Waiting for you', html)
        self.assertIn('<form method="post" action="https://approve.example.org/x">', html)
        for bad in ('http://', '<script', '<link', '<img', '@import', 'url('):
            self.assertNotIn(bad, html)
        # the one address on the page is the button's own, in a form the person's browser posts: nothing is fetched
        self.assertEqual(html.count('https://'), html.count('action="https://approve.example.org/x"'))

    def test_a_pass_that_finds_nothing_new_leaves_the_files_as_they_were(self):
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        before = {f.name: f.stat().st_mtime_ns for f in self.dir.iterdir()}
        mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=lambda *_: None)
        self.assertEqual({f.name: f.stat().st_mtime_ns for f in self.dir.iterdir()}, before)


def script(body):
    import stat

    path = Path(tempfile.mkdtemp()) / 'cmd.sh'
    path.write_text('#!/bin/sh\n' + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


class A10TheWholeOrderThroughMachinePasses(unittest.TestCase):
    """A10 (T22, G3, H6): the page's first items in the ruled order, produced by real machine passes: a secret found,
    then main failing its own tests or staging failed, then nothing checked since a time (the runner has gone quiet).
    A red main is not staged and a failed staging pauses the test of main, so the two never stand together
    on a real page: each has its own pass here, and the order test of test_page_order states all five kinds."""

    def project(self, **more):
        from test_mergejob import FEATURE, Project

        p = Project(
            dict({'test_cmd': 'true', 'page_issue': 7, 'adoption': 'observe', 'checks_on': 'machine'}, **more),
            files=FEATURE,
        )
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.gh.add_issue(1, 'x', labels=('factory',), title='A card was opened')  # a runner is expected to run
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]', 'FACTORY_NOW': '2030-01-01T09:00:00Z'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        token = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'
        pr = p.pr('T1', {'src/feature.txt': 'done\n', 'src/config.txt': 'token = %s\n' % token})
        p.gh.review(pr, 'bot-review', 'APPROVED')
        for ctx in ('factory/scan', 'factory/test'):
            p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)  # the scan finds a secret while observing
        runner_gh = __import__('copy').copy(p.gh)  # the runner ran once, long ago
        runner_gh.me = p.cfg()['accounts']['runner']
        with mock.patch.dict(os.environ, {'FACTORY_NOW': '2030-01-01T08:00:00Z'}):
            from reporting import heartbeat

            heartbeat.beat(runner_gh, p.cfg(), p.root, 'runner')
        return p

    def kinds(self, p, wanted):
        from sfk import page

        body, data = page.compute(p.root, p.cfg(), p.gh, {'failing': [], 'ok': True})
        seen = [(i, k) for i, (needle, k) in enumerate(wanted) for n in data['notes'] if needle in n]
        self.assertEqual([k for _, k in seen], [k for _, k in wanted], data['notes'])
        places = [min(i for i, n in enumerate(data['notes']) if needle in n) for needle, _ in wanted]
        self.assertEqual(places, sorted(places))
        order = [body.index(needle) for needle, _ in wanted]
        self.assertEqual(order, sorted(order))  # the page's own text keeps the order too

    def test_a_secret_then_a_red_main_then_a_quiet_runner(self):
        import json

        from repo_helpers import write

        p = self.project(staging_cmd=script('true'), verify_cmd=script('true'))
        p.main_commit(
            'main goes red',
            {'.factory/config.json': dict(json.loads((p.root / '.factory/config.json').read_text()), test_cmd='false')},
        )
        write(p.root, {})
        for _ in range(2):  # red on the first run, red again on the second
            mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.kinds(
            p,
            [
                ('looks like a secret', 'secret'),
                ('Main is failing its own tests', 'main'),
                ('nothing has been checked since', 'quiet'),
            ],
        )

    def test_a_secret_then_a_failed_staging_then_a_quiet_runner(self):
        flag = Path(tempfile.mkdtemp()) / 'broken'
        p = self.project(staging_cmd=script('true'), verify_cmd=script('test ! -f "%s"' % flag))
        flag.write_text('')  # from now on staging fails
        p.main_commit('a green change', {'src/more.txt': 'x\n'})
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        self.kinds(
            p,
            [
                ('looks like a secret', 'secret'),
                ('staging failed', 'staging'),
                ('nothing has been checked since', 'quiet'),
            ],
        )


if __name__ == '__main__':
    unittest.main()
