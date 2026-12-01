#!/usr/bin/env python3
"""A scripted stand-in for a model CLI, for the hello example only. It reads the factory's prompt on standard input,
finds which role it is playing, and does exactly what that prompt asks, with fixed content for the example's one
issue: the spec writer adds the manifest, contract and a failing acceptance test; the builder adds `src/greet.py`;
the reviewers approve the exact head they were given. It uses `git` and `gh` like a real agent, so the same loop
runs against GitHub, or against a local stand-in in the kit's tests. It is not a model: any other issue fails."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ACCEPT_TEST = """# fails until src/greet.py says hello
test -f src/greet.py || exit 1
out=$(python3 src/greet.py World) || exit 1
test "$out" = "Hello, World!"
"""
GREET = '''def greet(name):
    """The greeting the hello example's issue asks for."""
    return 'Hello, %s!' % name


if __name__ == '__main__':
    import sys

    print(greet(sys.argv[1]))
'''


def sh(*cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit('%s failed: %s' % (' '.join(cmd[:3]), (r.stderr or r.stdout).strip()))
    return r.stdout.strip()


def need(pattern, text, what):
    m = re.search(pattern, text, re.S)
    if not m:
        sys.exit('the prompt has no %s; this scripted agent only knows the hello example' % what)
    return m


def write(files):
    for name, body in files.items():
        p = Path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)


def commit_push_open(text, files, title):
    branch = need(r'on branch (task/[\w.]+)\.', text, 'branch')[1]
    write(files)
    sh('git', 'add', '--', *files)
    sh('git', 'commit', '-q', '-m', title)
    sh('git', 'push', '-q', '-f', 'origin', 'HEAD:refs/heads/' + branch)
    body = need(r'exactly these lines:\n\n(.*?)\nand open one', text, 'pull request body')[1]
    repo = need(r'gh pr create --repo (\S+) --base (\S+)', text, 'gh pr create line')
    with tempfile.NamedTemporaryFile('w', suffix='.md', delete=False) as f:
        f.write(body)
    # a pull request already open for the branch (a retry) keeps its body; gh then refuses, which is fine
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
        check=False,
    )
    Path(f.name).unlink()


def main():
    text = sys.stdin.read()
    role = need(r'You are the ([a-z ]+?2?) of (?:Kilburn, )?a software factory', text, 'role')[1].replace(' ', '_')
    task = need(r'\btask (\d+)\b', text, 'task id')[1]
    need(r'`greet\("World"\)` returns `Hello, World!`', text, "hello issue's acceptance line")
    if role == 'spec_writer':
        manifest = {
            'id': task,
            'parent': '',
            'kind': 'behaviour',
            'paths': ['src/**'],
            'accept': 'sh tests/acceptance/%s/test_greet.sh' % task,
            'risk': [],
            'depends': [],
        }
        commit_push_open(
            text,
            {
                'docs/tasks/%s/task.json' % task: json.dumps(manifest, indent=2) + '\n',
                'docs/tasks/%s/contract.md' % task: '# %s\n\n- `greet("World")` returns `Hello, World!`.\n' % task,
                'tests/acceptance/%s/test_greet.sh' % task: ACCEPT_TEST,
            },
            'Spec for task %s: greet' % task,
        )
    elif role == 'builder':
        commit_push_open(text, {'src/greet.py': GREET}, 'Task %s: greet says hello' % task)
    elif role.rstrip('2') in ('reviewer', 'spec_reviewer', 'spec_checker', 'build_checker'):
        m = need(r'gh api (repos/\S+/pulls/\d+/reviews) -f commit_id=([0-9a-f]{40})', text, 'review line')
        marker = 'Factory check' if role.endswith('checker') else 'Factory review'  # the first line says which it is
        body = '%s: %s\nMatches the card.' % (marker, role)
        sh('gh', 'api', m[1], '-f', 'commit_id=' + m[2], '-f', 'event=APPROVE', '-f', 'body=' + body)
    else:
        sys.exit('unknown role %r' % role)
    print('done: %s for task %s' % (role, task))


if __name__ == '__main__':
    main()
