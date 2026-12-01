"""A named command is refused through the wrappers that only carry it (through the real hook entry), and the program's
name is read in lower case. Each case is a work area of its own: the first refusal in a run parks it."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def ask(cmd):
    tmp = Path(tempfile.mkdtemp())
    wt = tmp / '.factory' / 'work' / '7'
    wt.mkdir(parents=True)
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(wt),
        FACTORY_ROOT=str(tmp),
        FACTORY_RUN_DIR=str(tmp / '.factory' / 'runs' / '7' / 'turn-1'),
        FACTORY_HALT_FILE=str(tmp / '.factory' / 'halt'),
        HOME=str(tmp / 'home'),
    )
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}}
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env
    )


FORMS = (
    'bash -lc "kubectl delete pod web"',
    'sh -lc "kubectl delete pod web"',
    'bash -ec "kubectl delete pod web"',
    'sh -ec "kubectl delete pod web"',
    'zsh -c "kubectl delete pod web"',
    'ksh -c "kubectl delete pod web"',
    'timeout 5 kubectl delete pod web',
    'timeout -k 2 5 kubectl delete pod web',
    'stdbuf -oL kubectl delete pod web',
    'ionice -c 2 -n 5 kubectl delete pod web',
    'flock /tmp/f kubectl delete pod web',
    'flock -n /tmp/f kubectl delete pod web',
    'watch -n 5 kubectl delete pod web',
    'env -S "kubectl delete pod web"',
    "$'kubectl' delete pod web",
    "sh -c $'kubectl delete pod web'",
    '{ kubectl delete pod web; }',
    'if true; then kubectl delete pod web; fi',
    'while true; do kubectl delete pod web; done',
    'busybox kubectl delete pod web',
    'chroot /srv kubectl delete pod web',
    'sudo -u root kubectl delete pod web',
    'nice -n 5 kubectl delete pod web',
    '! kubectl delete pod web',
    'AWS s3 rm s3://bucket/key',
    'Kubectl delete pod web',
    'env sh -c "bash -lc \'kubectl delete pod web\'"',
)


class Wrapped(unittest.TestCase):
    def test_each_wrapped_form_is_refused_like_the_plain_one(self):
        for cmd in FORMS:
            r = ask(cmd)
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn('agent_deny', r.stderr, cmd)

    def test_env_that_clears_the_environment_is_refused_in_its_own_words(self):
        self.assertIn('"deny"', ask('env -i kubectl delete pod web').stdout)

    def test_the_same_wrappers_round_a_reading_command_run(self):
        for cmd in ('bash -lc "kubectl get pods"', 'timeout 5 ls', 'flock /tmp/f ls', '{ ls; }', 'env -S "ls -l"'):
            self.assertEqual(ask(cmd).returncode, 0, cmd)


if __name__ == '__main__':
    unittest.main()
