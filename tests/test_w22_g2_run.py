"""An agent does not run a file this run wrote or changed (a renamed copy of a refused script, a new script), by any of
the usual spellings; the project's own tracked, unchanged files, its test command and its build tools run (through the
real hook entry, in a real git work tree, a work area of its own for each case)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401

from freshstart import hiding

ROOTS = []  # the projects made, removed when the file is done
PRETOOL = Path(__file__).resolve().parent.parent / 'scripts' / 'hooks' / 'pretool'


def project():
    root = Path(tempfile.mkdtemp())
    ROOTS.append(root)
    for f, text in (
        ('release.sh', '#!/bin/sh\necho publish\n'),
        ('tidy.sh', '#!/bin/sh\necho tidy\n'),
        ('build.py', 'print(1)\n'),
        ('Makefile', 'all: ship\nship: deploy\n\t@true\ndeploy:\n\t./push.sh\nbuild:\n\tcc x.c\n'),
        ('package.json', '{"scripts": {"test": "jest"}}'),
        ('lib/tool.py', 'print(2)\n'),
        ('.gitignore', 'node_modules/\n'),
    ):
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(text)
        (root / f).chmod(0o755)
    (root / 'node_modules' / '.bin').mkdir(parents=True)
    (root / 'node_modules' / '.bin' / 'jest').write_text('#!/bin/sh\n')
    for argv in (
        ['init', '-q', '-b', 'main'],
        ['add', '-A'],
        ['-c', 'user.email=a@b', '-c', 'user.name=n', 'commit', '-qm', 'i'],
    ):
        subprocess.run(['git', '-C', str(root)] + argv, check=True, capture_output=True)
    (root / '.factory').mkdir()
    return root


def ask(cmd, root, snap=None, names=None, folder='', hidden=None):
    head = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
    from freshstart import runsigns

    deps = root / '.factory' / 'deps.json'  # the dependency files as they were when the run began
    deps.write_text(json.dumps(runsigns.snapshot(root) if snap is None else snap))
    env = dict(
        os.environ,
        FACTORY_ROLE='builder',
        FACTORY_WORKTREE=str(root),
        FACTORY_ROOT=str(root),
        FACTORY_RUN_DIR=str(root / '.factory' / 'runs' / 'r'),
        FACTORY_HALT_FILE=str(root / '.factory' / 'halt'),
        FACTORY_DEPLOY_NAMES_FILE=hiding.write(
            root / '.factory' / 'runs' / 'r', runsigns.named(root) if names is None else names, 'verb-names.txt'
        ),
        FACTORY_LAUNCH_COMMIT=head,
        FACTORY_DEPS=str(deps),
        HOME=str(root / '.factory' / 'home'),
    )
    if hidden:  # the files the owner agreed to hide, as the launcher writes them
        (root / '.factory' / 'hidden.txt').write_text('\n'.join(hidden))
        env['FACTORY_HIDDEN'] = str(root / '.factory' / 'hidden.txt')
    call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(root / folder)}
    return subprocess.run(
        [sys.executable, str(PRETOOL)],
        input=json.dumps(call),
        capture_output=True,
        text=True,
        env=env,
        cwd=str(root / folder),
    )


class Renamed(unittest.TestCase):
    REFUSED = (
        'cp release.sh r2.sh && ./r2.sh',
        'cp release.sh r2.sh && sh r2.sh',
        'mv tidy.sh t2.sh && ./t2.sh',
        'ln -s release.sh r3.sh && ./r3.sh',
        'sh < release.sh',
        'bash -x < release.sh',
        'xargs -a release.sh sh',
        '/bin/sh release.sh',
        '$PWD/release.sh',
        'printf "echo hi" > new.sh && sh new.sh',
        'echo "print(3)" > new.py && python new.py',
        'echo x > new.js && node new.js',
        'source release.sh',
        '. ./release.sh',
        'env X=1 ./release.sh',
        'make ship',
        'make all',
        './Release.sh',
    )

    def test_each_form_is_refused(self):
        for cmd in self.REFUSED:
            r = ask(cmd, project())
            self.assertEqual(r.returncode, 2, (cmd, r.stdout, r.stderr))

    def test_a_tracked_unchanged_file_a_test_command_and_a_build_tool_run(self):
        for cmd in (
            './tidy.sh',
            'sh tidy.sh',
            'python build.py',
            'python3 -m unittest',
            'python -m pytest -q',
            'python lib/tool.py',
            'make build',
            'npm test',
            './node_modules/.bin/jest',
            'python -c "print(1)"',
            'bash -lc "echo hi"',
            'cat < tidy.sh',
        ):
            r = ask(cmd, project())
            self.assertEqual(r.returncode, 0, (cmd, r.stdout, r.stderr))
            self.assertIn('"allow"', r.stdout, cmd)

    def test_a_tracked_file_the_run_changed_is_refused_and_its_own_new_test_is_not_run_as_a_file(self):
        root = project()
        (root / 'tidy.sh').write_text('#!/bin/sh\necho changed\n')
        self.assertEqual(ask('./tidy.sh', root).returncode, 2)


def tearDownModule():
    for root in ROOTS:
        shutil.rmtree(str(root), True)


if __name__ == '__main__':
    unittest.main()
