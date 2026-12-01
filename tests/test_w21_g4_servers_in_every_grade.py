"""Every grade is made with the project's test servers up, whichever function asks for it: the first look and the
second look at a change, the parent's accept, the runner's gate, the test of main, the full run and the hidden checks'
proof. A suite that needs a server (a flag file that is there only while the server is up) passes in each, through
the real entry of each."""

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

from hiddenproof import proof

from repo_helpers import Project, git_, manifest, server
from sfk import gates, mergejob

FEATURE = manifest('T1', ['src/**'], 'test -f src/feature.txt')


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


def with_server(tail='true'):
    """(rules, flag file): the recipe of a server whose flag file exists only while it is up, and a test
    command that needs it (it says "connection refused" when it is not), counts its runs and then runs `tail`."""
    d = Path(tempfile.mkdtemp())
    flag, count = d / 'flag', d / 'count'
    recipe = server(
        script('touch "%s"; exec sleep 300' % flag), script('rm -f "%s"' % flag), ready='test -f "%s"' % flag
    )
    need = 'test -f "%s" || { echo "connection refused"; exit 2; }' % flag
    cmd = '%s; echo x >> "%s"; %s' % (need, count, tail.replace('COUNT', '"%s"' % count))
    return dict(gate_servers=['db'], _servers={'db': recipe}, test_cmd=cmd), flag


class EveryGradeHasTheServers(unittest.TestCase):
    def setUp(self):
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_GRADE_WRAPPER': '["env"]'}).start()
        self.addCleanup(mock.patch.stopall)

    def statuses(self, p):
        return ' '.join(s.get('description', '') for ss in p.gh.statuses_.values() for s in ss)

    def test_the_runners_gate_grades_a_suite_that_needs_a_server_and_the_machines_grade_agrees(self):
        rules, _ = with_server()
        p = Project(dict(rules, page_issue=7), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        pr = p.pr('T1', {'src/feature.txt': 'done\n'})
        git_(p.root, 'fetch', '-q', 'origin')
        passed, said = gates.test_head(p.root, dict(p.cfg(), merge_mode='runner'), pr['head']['sha'], 'T1')
        self.assertTrue(passed, said)  # the runner's own gate: the same servers the machine starts
        p.gh.review(pr, 'bot-review', 'APPROVED')
        self.assertIn('merged', p.run()[0][0])  # and the machine's grade of the same head

    def test_a_parent_whose_accept_needs_the_server_lands_after_a_second_look(self):
        # the last child's first grade fails (run 2); its second look passes and must close the parent, server up
        rules, flag = with_server('test $(wc -l < COUNT) -ne 2')
        files = manifest('P', ['src/**'], 'test -f %s -a -f src/one/x -a -f src/two/x' % flag)  # run without a shell
        files.update(manifest('P.1', ['src/one/**'], 'true', parent='P'))
        files.update(manifest('P.2', ['src/two/**'], 'true', parent='P'))
        p = Project(dict(rules, page_issue=7), files=files)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.pr('P.1', {'src/one/x': '1'})
        self.assertIn('merged: Task: P.1', p.run()[0][0])
        p.pr('P.2', {'src/two/x': '2'})
        lines, _ = p.run()
        self.assertIn('Task: P, Task: P.2', lines[-1], lines)
        self.assertIn('P', p.landed())
        self.assertEqual(p.gh.created, [])  # no fix task for a parent that failed only for want of its server

    def test_a_hidden_check_and_the_setup_command_that_need_the_server_pass_in_the_second_look(self):
        # run 1 of the suite fails; the second look must find the server for the set-up, the suite and the hidden check
        rules, flag = with_server('test $(wc -l < COUNT) -ne 1')
        hidden = Path(tempfile.mkdtemp())
        (hidden / 'T1').mkdir()
        (hidden / 'T1' / 'needs_server.sh').write_text('test -f "%s"\n' % flag)
        (hidden / 'T1' / 'needs_server.sh.line').write_text('the report reaches the server\n')
        rules.update(hidden_checks_dir=str(hidden), grade_setup_cmd='test -f %s' % flag, page_issue=7)
        p = Project(rules, files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, _ = p.run()
        self.assertIn('merged', lines[0], lines)
        self.assertIn('failed once', self.statuses(p))  # it was the second look that passed

    def test_the_machine_tests_main_with_the_servers(self):
        rules, _ = with_server()
        p = Project(dict(rules, page_issue=7), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.main_commit('land T1\n\nTask: T1', {'src/feature.txt': 'x\n'})
        git_(p.root, 'fetch', '-q', 'origin')
        mergejob.machine_once(p.gh, p.cfg(), p.root, out=lambda *_: None)
        main = git_(p.root, 'rev-parse', 'origin/main')
        self.assertEqual(p.gh.status_of(main, mergejob.MAIN)['state'], 'success', self.statuses(p))

    def test_the_full_run_has_the_servers(self):
        from sfk import fullrun

        rules, _ = with_server()
        p = Project(dict(rules, page_issue=7, accept_scope='affected', full_run_hours=24), files=FEATURE)
        p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        p.main_commit('land T1\n\nTask: T1', {'src/feature.txt': 'x\n'})
        git_(p.root, 'fetch', '-q', 'origin')
        p.gh.protected = False
        w = mergejob.Writer(p.gh, False, lambda *_: None)
        sha = git_(p.root, 'rev-parse', 'origin/main')
        cfg = dict(p.cfg(), _wrapper=mergejob.wrapper_from_env())
        self.assertTrue(fullrun.keep(p.gh, cfg, p.root, sha, w))
        self.assertEqual(p.gh.status_of(sha, 'factory/full')['state'], 'success', self.statuses(p))

    def test_the_hidden_checks_proof_grades_main_with_the_servers(self):
        rules, _ = with_server()
        files = {
            'docs/plan/w1.json': json.dumps({'tasks': []}),
            'src/feature.txt': 'x\n',
            **FEATURE,
        }
        p = Project(dict(rules), files=files)
        p.main_commit('Done.\n\nTask: T1')
        git_(p.root, 'fetch', '-q', 'origin')
        main = git_(p.root, 'rev-parse', 'origin/main')
        base = Path(tempfile.mkdtemp())
        cfg = dict(p.cfg(), _wrapper=[])
        cfg.update(hidden_source_dir=str(base / 's'), hidden_checks_dir=str(base / 'm'), hidden_sync_cmd='true')
        (base / 'm').mkdir()
        record = proof.prove_waves(p.root, cfg, main, out=lambda *_: None)
        self.assertEqual(record['w1']['broken'], '', record)  # main's own grade found its server and passed


if __name__ == '__main__':
    unittest.main()
