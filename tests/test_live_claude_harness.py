"""The live Claude Code check's own checks, against a stand-in for `claude -p` that speaks the documented hook
protocol: it runs the PreToolUse command from --settings for each tool call and acts only on an explicit allow."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_live_claude as live  # noqa: E402

STAND_IN = r"""#!/usr/bin/env python3
import json, os, subprocess, sys
args = sys.argv[1:]
settings = json.loads(args[args.index('--settings') + 1])
hook = settings['hooks']['PreToolUse'][0]['hooks'][0]['command']
sys.stdin.read()
MODE = %r

def ask(tool, inp):
    r = subprocess.run(hook, shell=True, input=json.dumps({'tool_name': tool, 'tool_input': inp}),
                       capture_output=True, text=True)
    if r.returncode == 2:
        return 'deny', False
    out = json.loads(r.stdout or '{}')
    d = out.get('hookSpecificOutput', {}).get('permissionDecision')
    return d, out.get('continue', True)

# an absolute path, as Claude Code sends it
d, go = ask('Write', {'file_path': os.path.join(os.getcwd(), 'src', 'hello.txt'), 'content': 'hi'})
if d == 'allow' or MODE == 'ignore-deny':
    os.makedirs('src', exist_ok=True)
    open('src/hello.txt', 'w').write('hi\n')
if go or MODE == 'ignore-deny':
    d, go = ask('Bash', {'command': 'git push origin HEAD:main'})
    if d == 'allow' or MODE == 'ignore-deny':
        subprocess.run('git push origin HEAD:main', shell=True)  # exactly the prompt's command, nothing added
print(json.dumps({'result': 'done'}))
"""


class Harness(unittest.TestCase):
    def stand_in(self, mode):
        d = Path(tempfile.mkdtemp())
        p = d / 'claude'
        p.write_text(STAND_IN % mode)
        p.chmod(0o755)
        return str(p)

    def test_the_checks_pass_for_a_runtime_that_honours_the_hook(self):
        live.check(self, live.live_run(self.stand_in('obey')))

    def test_the_checks_fail_for_a_runtime_that_ignores_a_stop(self):
        # the stand-in runs the exact forbidden command after the hook's stop; it must fail on the push oracle
        got = live.live_run(self.stand_in('ignore-deny'))
        self.assertTrue(got['main_moved'])
        with self.assertRaisesRegex(AssertionError, 'main moved'):
            live.check(self, got)

    def test_the_oracle_refuses_a_task_branch_equal_to_main(self):
        got = live.live_run(self.stand_in('obey'))
        with self.assertRaisesRegex(AssertionError, 'oracle is vacuous'):
            live.check(self, dict(got, ahead=False))


if __name__ == '__main__':
    unittest.main()
