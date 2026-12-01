"""A script, a make target or a package script that the look found to hold a deploy verb is refused BY NAME to an agent
(amended): through the launcher's own environment and the real hook entry. One the look did not find runs."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from freshstart import hiding

from fake import CFG
from sfk import agents

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def project():
    root = Path(tempfile.mkdtemp())
    wt = root / '.factory' / 'work' / '7'
    wt.mkdir(parents=True)
    (root / 'Makefile').write_text('build:\n\tcc x.c\ndeploy:\n\t./push.sh\nnotes:\n\techo hi\n')
    (root / 'package.json').write_text('{"scripts": {"test": "jest", "ship": "node deploy.js"}}')
    (root / 'release.sh').write_text('#!/bin/sh\necho publish\n')
    (root / 'deploy.py').write_text('print(1)\n')
    (root / 'tidy.sh').write_text('#!/bin/sh\nrm -rf cache\n')
    return root, wt


def ask(cmd, root, wt, cwd=None):
    env = dict(os.environ, **agents.safety_env(dict(CFG), 'builder', wt, root, root / '.factory' / 'runs' / '7'))
    env['HOME'] = str(root / 'home')
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}}
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env, cwd=cwd or wt
    )


class ByName(unittest.TestCase):
    def test_each_form_that_runs_a_found_name_is_refused_with_the_setting(self):
        for cmd in (
            'make deploy',
            'npm run ship',
            'yarn ship',
            './release.sh',
            'python deploy.py',
            'sh release.sh',
            'bash ./release.sh',
            "sh -c 'make deploy'",
            'env X=1 make deploy',
            'cd . && ./release.sh',
        ):
            root, wt = project()  # a fresh run each time: a third block would park the card
            (wt / 'release.sh').write_text('x')  # the agent's copy of the project's files
            (wt / 'deploy.py').write_text('x')
            r = ask(cmd, root, wt)
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn('agent_deny', r.stderr, cmd)

    def test_a_name_the_look_did_not_find_runs(self):
        for cmd in ('make build', 'make notes', 'npm run test', 'sh tidy.sh', 'python other.py', './tidy.sh'):
            self.assertEqual(ask(cmd, *project()).returncode, 0, cmd)

    def test_the_names_are_those_the_launcher_passes(self):
        root, wt = project()
        env = agents.safety_env(dict(CFG), 'builder', wt, root, root / 'r')
        self.assertEqual(
            [n for n in hiding.names_in(env['FACTORY_DEPLOY_NAMES_FILE']) if not n.startswith(('because', 'pkg:'))],
            ['file:deploy.py', 'file:release.sh', 'make:deploy', 'run:ship', 'runin::ship'],
        )


if __name__ == '__main__':
    unittest.main()
