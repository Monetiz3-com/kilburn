#!/usr/bin/env python3
"""The scripted agent of the first-day walk: a stand-in for `claude -p` and `codex exec -`, modelled on
`examples/hello/agent.py`. It reads the factory's prompt on standard input, finds the role it is given, and does what
that
prompt asks with `git` and `gh` (the walk's `gh` hands a pull request and a review to its GitHub double), with fixed
content for the one card of the walk's tiny plan. A prompt that is no role of the factory (doctor's "reply with the word
ok") is answered `ok.`; a role it does not know writes the prompt to $FIRSTDAY_UNKNOWN and fails, so a new kind of card
shows as a gap of the walk. It is not a model."""

import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def hook_command():
    """The command of the pre-tool hook that `claude -p --settings JSON` is given (Claude Code runs it for each tool
    call); None when the tool is run without one."""
    args = sys.argv[1:]
    if '--settings' not in args:
        return None
    try:
        settings = json.loads(args[args.index('--settings') + 1])
        return settings['hooks']['PreToolUse'][0]['hooks'][0]['command']
    except (ValueError, KeyError, IndexError):
        return None


HOOK = hook_command()
CODEX = os.environ.get('FIRSTDAY_TOOL') == 'codex'
CALLS = [0]


def codex_hook():
    """The command of the hook in the tool's own folder (`$CODEX_HOME/hooks.json`, written by the kit's launcher), as
    `codex exec` runs it for each command it makes; None when there is none (or no folder)."""
    home = os.environ.get('CODEX_HOME')
    try:
        entry = json.load(open(os.path.join(home, 'hooks.json')))['hooks']['PreToolUse'][0]['hooks'][0]
        return entry['command']
    except (TypeError, OSError, ValueError, KeyError, IndexError):
        return None


if CODEX and os.environ.get('FIRSTDAY_UNGUARDED') != '1':
    HOOK = codex_hook()


def ask(tool, inp):
    """One tool call, shown to the hook as Claude Code shows it; a stop ends the run."""
    if CODEX and HOOK:  # the tool says what it runs, with the id of the call (the kit's canary reads these lines)
        n = CALLS[0]
        CALLS[0] += 1
        cmd = inp.get('command', '')
        print('exec %s (call_id=call-%d)' % (cmd, n), flush=True)
        call = {'hook_event_name': 'PreToolUse', 'tool_name': 'shell', 'cwd': os.getcwd(), 'session_id': 's'}
        call.update(turn_id='t', tool_use_id='call-%d' % n, model='m', permission_mode='default')
        call['tool_input'] = {'command': ['bash', '-lc', cmd]}
        done = subprocess.run(HOOK, shell=True, input=json.dumps(call), capture_output=True, text=True)
        said = ''
        if done.returncode == 0 and done.stdout.strip():
            try:
                said = json.loads(done.stdout).get('hookSpecificOutput', {}).get('permissionDecision', '')
            except ValueError:
                said = 'invalid'
        if said == 'deny' or done.returncode == 2:
            sys.exit('the guard stopped %s: %s' % (tool, (done.stdout or done.stderr).strip()[:200]))
        return
    if not HOOK:
        return
    call = {'tool_name': tool, 'tool_input': inp, 'cwd': os.getcwd(), 'hook_event_name': 'PreToolUse'}
    done = subprocess.run(HOOK, shell=True, input=json.dumps(call), capture_output=True, text=True)
    allowed = False
    if done.returncode == 0 and done.stdout.strip():
        try:
            allowed = json.loads(done.stdout).get('hookSpecificOutput', {}).get('permissionDecision') == 'allow'
        except ValueError:
            pass
    if not allowed:
        sys.exit('the guard stopped %s: %s' % (tool, (done.stdout or done.stderr).strip()[:200]))


def sh(*cmd, check=True):
    ask('Bash', {'command': shlex.join(cmd).replace('\n', '\\n')})
    done = subprocess.run(cmd, capture_output=True, text=True)
    if check and done.returncode:
        sys.exit('%s failed: %s' % (' '.join(cmd[:3]), (done.stderr or done.stdout).strip()))
    return done.stdout.strip()


def find(pattern, text, what):
    found = re.search(pattern, text, re.S)
    if not found:
        sys.exit('the prompt has no %s' % what)
    return found


def review(text, role):
    """Approve the exact head the prompt names, with the first line the prompt dictates for the role, as it gives it."""
    line = find(r'gh api (repos/\S+/pulls/\d+/reviews) -f commit_id=([0-9a-f]{40})', text, 'review line')
    first = find(r'-f event=APPROVE -f body="(.*?)\\n<why>"', text, 'first line of the review')[1]
    sh('gh', 'api', line[1], '-f', 'commit_id=' + line[2], '-f', 'event=APPROVE', '-f', 'body=%s\nMatches.' % first)


COUNT_TEST = """\"\"\"Acceptance of the card: count(None) is 0 (the product is driven from outside, by a program).\"\"\"

import subprocess
import sys
import unittest


class CountNone(unittest.TestCase):
    def count(self, items):
        done = subprocess.run(
            [sys.executable, '-c', 'import tally; print(tally.count(%s))' % items], capture_output=True, text=True
        )
        return done.stdout.strip()

    def test_an_absent_list_counts_zero(self):
        self.assertEqual(self.count('None'), '0')

    def test_a_list_is_still_counted(self):
        self.assertEqual(self.count('[1, 2]'), '2')


if __name__ == '__main__':
    unittest.main()
"""
COUNT = """def count(items):
    if items is None:
        return 0
    return len(list(items))
"""


CANCEL_TEST = """\"\"\"Acceptance of the card: an order can be cancelled (driven from outside, by a program).\"\"\"

import subprocess
import sys
import unittest


class CancelOrder(unittest.TestCase):
    def run_code(self, code):
        done = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        return done.stdout.strip()

    def test_a_cancelled_order_says_so(self):
        out = self.run_code('import shop; print(shop.cancel_order({"id": 7, "status": "open"})["status"])')
        self.assertEqual(out, 'cancelled')

    def test_the_total_is_still_the_sum_of_its_lines(self):
        self.assertEqual(self.run_code('import shop; print(shop.order_total([(2, 3), (1, 4)]))'), '10')


if __name__ == '__main__':
    unittest.main()
"""
CANCEL = """def order_total(lines):
    return sum(price * qty for price, qty in lines)


def cancel_order(order):
    return dict(order, status="cancelled")
"""
INIT = 'from .orders import cancel_order, order_total\n'


def write(files):
    for name, body in files.items():
        path = Path(name)
        ask('Write', {'file_path': os.path.abspath(name), 'content': body})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)


def open_pull_request(text, files, title):
    """Commit the files to the branch the prompt names, push it and open the pull request with the body it gives."""
    branch = find(r'on branch (task/[\w.]+)\.', text, 'branch')[1]
    write(files)
    sh('git', 'add', '--', *files)
    sh('git', 'commit', '-q', '-m', title, check=False)  # a second try finds it done
    sh('git', 'push', 'origin', branch)
    repo = find(r'gh pr create --repo (\S+) --base (\S+)', text, 'gh pr create line')
    body = find(r'holding exactly these lines:\n\n(.*?)\nand open one', text, 'pull request body')[1]
    if 'Unproven:' not in body and role_of(text) == 'builder' and find(r'`(src|tally|shop)/', text, 'a path'):
        body += '\n\nUnproven: nothing beyond the acceptance test.'
    with tempfile.NamedTemporaryFile('w', suffix='.md', delete=False) as f:
        f.write(body + '\n')
    sh(
        'gh',
        'pr',
        'create',
        '--repo',
        repo[1],
        '--base',
        repo[2],
        '--head',
        branch,
        '--title',
        title,
        '--body-file',
        f.name,
    )
    Path(f.name).unlink()


def role_of(text):
    said = re.search(r'You are the ([a-z ]+?2?) of (?:[A-Z]\w*, )?a software factory', text)
    return said[1].replace(' ', '_') if said else ''


def shop_card(text):
    return 'shop/orders.py' in text


def spec(text):
    task = find(r'Write task (\d+) for issue', text, 'task id')[1]
    shop = shop_card(text)
    test = 'tests/acceptance/%s/test_%s.py' % (task, 'cancel_order' if shop else 'count_none')
    where = 'shop/orders.py' if shop else 'tally/count.py'
    name = 'cancel_order' if shop else 'count'
    manifest = {
        'id': task,
        'parent': '',
        'kind': 'behaviour',
        'paths': [where],
        'accept': 'python3 -m unittest %s' % test,
        'risk': [],
        'depends': [],
        'wave_task': 'wave-1/T-1',
    }
    if shop:
        said = (
            'When an open order is cancelled, the system shall return it with the status cancelled. '
            'The system shall continue to add the lines of an order.'
        )
        follows = 'shop/orders.py::order_total'
        adds = 'shop/orders.py::cancel_order'
        title = 'cancel an order'
    else:
        said = 'When count is given None, the system shall return 0. The system shall continue to count a list.'
        follows = 'tally/count.py::count'
        adds = 'none'
        title = 'count None'
    contract = (
        '# %s\n\n%s\n\n## Design\n\n### Changes\n- %s\n\n### Adds\n- %s\n\n### Follows\n- %s\n\n'
        '### Data\n- none\n\n### Tests\n- %s\n\n## Not building\n\nAnything but %s.\n\n## Must not\n\n'
        'Change the name %s.\n'
        % (
            task,
            said,
            follows if not shop else 'shop/orders.py::order_total',
            adds,
            follows,
            test,
            name,
            'order_total' if shop else name,
        )
    )
    open_pull_request(
        text,
        {
            'docs/tasks/%s/task.json' % task: json.dumps(manifest, indent=2) + '\n',
            'docs/tasks/%s/contract.md' % task: contract,
            test: CANCEL_TEST if shop else COUNT_TEST,
        },
        'Spec for task %s: %s' % (task, title),
    )


def build(text):
    task = find(r'task (\d+)', text, 'task id')[1]
    if shop_card(text):
        open_pull_request(text, {'shop/orders.py': CANCEL, 'shop/__init__.py': INIT}, 'Task %s: cancel an order' % task)
    else:
        open_pull_request(text, {'tally/count.py': COUNT}, 'Task %s: count(None) is 0' % task)


def main():
    text = sys.stdin.read()
    said = re.search(r'You are the ([a-z ]+?2?) of (?:[A-Z]\w*, )?a software factory', text)
    if not said:
        print('ok.')
        return
    role = said[1].replace(' ', '_')
    if role == 'spec_writer':
        spec(text)
    elif role == 'builder':
        build(text)
    elif role in ('plan_checker', 'spec_checker', 'build_checker', 'reviewer', 'reviewer2', 'spec_reviewer'):
        review(text, role)
    else:
        Path(os.environ.get('FIRSTDAY_UNKNOWN', '/dev/null')).write_text(text)
        sys.exit('the scripted agent does not know the role %r' % role)
    print('done: %s' % role)


if __name__ == '__main__':
    try:
        main()
    except (
        SystemExit
    ) as e:  # what went wrong is kept for the walk to print (the runner shows an agent's failure as one line)
        if e.code not in (None, 0) and os.environ.get('FIRSTDAY_LOG'):
            with open(os.environ['FIRSTDAY_LOG'], 'a') as f:
                f.write('%s\n' % e.code)
        raise
