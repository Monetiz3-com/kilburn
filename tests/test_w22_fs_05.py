"""The guard refuses the commands on the one list of commands an agent does not run (with the data a later piece of
work adds), through the real hook entry: the default list, the project's own additions (`agent_deny`), the wrapped
forms, and the reading commands that stay allowed."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from fake import CFG
from sfk import agents

PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def ask(cmd, deny=''):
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
        FACTORY_AGENT_DENY=deny,
    )
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}}
    return subprocess.run(
        [sys.executable, str(PRETOOL)], input=json.dumps(call), capture_output=True, text=True, env=env
    )


class TheDenyList(unittest.TestCase):
    REFUSED = (
        'aws s3 rm s3://bucket/key',
        'aws ec2 run-instances --image-id x',
        'aws configure export-credentials',
        'gcloud compute instances create vm',
        'gcloud auth print-access-token',
        'az group delete --name g',
        'kubectl apply -f x.yaml',
        'kubectl delete pod web',
        'kubectl exec -it web -- sh',
        'helm upgrade web ./chart',
        'terraform apply',
        'tofu destroy',
        'docker push registry.example/app',
        'ssh deploy@host ls',
        'scp build.tar host:/srv',
        'rsync -a build/ host:/srv/app',
        'dropdb production',
        'HOME=/srv/other ls',
        'codex exec --dangerously-bypass-approvals-and-sandbox go',
    )

    def test_each_default_is_refused_with_a_sentence_that_names_the_setting(self):
        for cmd in self.REFUSED:
            r = ask(cmd)
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn('agent_deny', r.stderr, cmd)

    def test_reading_commands_stay_allowed(self):
        for cmd in (
            'aws ec2 describe-instances',
            'aws s3 ls',
            'gcloud compute instances list',
            'kubectl get pods',
            'kubectl describe pod web',
            'terraform plan',
            'rsync -a src/ build/',
            'HOME=/tmp/scratch python3 -m unittest',
            'ls',
        ):
            self.assertEqual(ask(cmd).returncode, 0, cmd)

    def test_a_reading_word_does_not_hide_a_change(self):
        for cmd in ('aws s3 rm s3://b/x ls', 'aws ec2 describe-instances terminate-instances'):
            self.assertEqual(ask(cmd).returncode, 2, cmd)

    def test_a_project_addition_is_refused_and_reaches_the_hook_through_the_launch(self):
        self.assertEqual(ask('mytool push x').returncode, 0)
        self.assertEqual(ask('mytool push x', 'mytool push').returncode, 2)
        self.assertEqual(ask('mytool pull', 'mytool push').returncode, 0)
        cfg = dict(json.loads(json.dumps(CFG)), agent_deny=['mytool push'])
        scratch = Path(tempfile.mkdtemp())  # a folder of its own: never the machine's temp folder, which holds anything
        self.addCleanup(shutil.rmtree, str(scratch), True)
        env = agents.safety_env(cfg, 'builder', scratch, scratch, scratch, {})
        self.assertEqual(env['FACTORY_AGENT_DENY'], 'mytool push')

    def test_wrapped_and_quoted_forms_are_refused(self):
        for cmd in (
            'sh -c "kubectl delete pod web"',
            'env X=1 kubectl apply -f x.yaml',
            'sudo terraform destroy',
            'cd src && docker push app',
            "bash -c 'ssh host ls'",
        ):
            self.assertEqual(ask(cmd).returncode, 2, cmd)


if __name__ == '__main__':
    unittest.main()
