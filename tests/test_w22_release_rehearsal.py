"""The release, rehearsed: the guide's own release steps (docs/PUBLISHING.md) run on a scratch copy of the tree, then
the tests the release changes run inside the public copy and pass, and each fails there when its rule is broken. A
stranger who runs the fast set on the public tree gets no red test on the first day, and this cannot come back."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import released

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
ID = ['-c', 'user.name=Publisher', '-c', 'user.email=1+publisher@users.noreply.github.com']
ADDRESS = 'https://github.com/acme/kilburn.git'
RAW = 'https://raw.githubusercontent.com/acme/kilburn'
LEARNINGS = (
    ('(the first trial needed the TypeScript compiler)', "(it needs the project's own compiler)"),
    ('(phase 6, five real issues)', '(the first real project, five real issues)'),
    ('Messages survive a stopped coordinator.', 'Messages survive a stopped agent that routes them.'),
    ('needs no coordinator.', 'needs no routing agent.'),
)
# what each test of the release is run as, in the public copy: (file, the names of its tests, or none for the file)
TESTS = (
    ('test_documents.py', ['ThePublicAddressPlaceholder']),
    ('test_w22_fs_23.py', []),
    (
        'test_publish_check.py',
        [
            'PublishCheck.test_a_copy_that_still_holds_a_listed_figure_is_refused_naming_the_note_and_the_page_command_clears_it'
        ],
    ),
    (
        'test_published_words.py',
        [
            'TheChangeLogIsCleanedAtTheReleaseThatMakesTheFirstPublicVersion',
            'TheReleaseTakesTheFiguresOfThePrivateRunOutOfTheOldNotes',
        ],
    ),
    ('test_suite_split.py', []),
)


def sh(cmd, cwd, **env):
    return subprocess.run(
        ['bash', '-c', cmd], cwd=str(cwd), capture_output=True, text=True, env=dict(os.environ, **env), check=False
    )


def git(root, *args):
    done = subprocess.run(['git', *ID, *args], cwd=str(root), capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout


def block(start):
    """The first fenced shell block of the guide that starts with `start`."""
    return next(b for b in re.findall(r'```sh\n(.*?)```', PAGE, re.S) if b.startswith(start))


def copy_of_the_tree(dest):
    files = subprocess.run(
        ['git', 'ls-files', '-z'], cwd=str(ROOT), capture_output=True, text=True, check=True
    ).stdout.split('\0')
    for rel in filter(None, files):
        if (ROOT / rel).is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dest / rel)
    git(dest, 'init', '-q', '-b', 'main')
    git(dest, 'add', '-A')
    git(dest, 'commit', '-q', '-m', 'working tree')


def replaced_once(text, old, new):
    """The text with `old` replaced by `new`; refuses when `old` is not there, so a moved anchor is not missed."""
    assert old in text, 'the anchor is no longer in the file: %r' % old[:60]
    return text.replace(old, new, 1)


def release(work):
    """The guide's steps for the release, in the working copy; the entry's numbers are made up."""
    for start in ('python3 scripts/releasing/setversion.py', "python3 - <<'EOF'"):
        done = sh(block(start), work)
        assert done.returncode == 0 and 'NOT CHANGED' not in done.stdout, done.stdout + done.stderr
    shutil.copy(work / 'docs' / 'program' / 'CHANGELOG-for-0.9.0.md', work / 'CHANGELOG.md')
    learnings = work / 'docs' / 'LEARNINGS.md'
    text = learnings.read_text()
    for old, new in LEARNINGS:
        assert '"%s" with "%s"' % (old, new) in ' '.join(PAGE.split())
        text = replaced_once(text, old, new)
    learnings.write_text(text)
    log = (work / 'CHANGELOG.md').read_text()
    log = replaced_once(
        log,
        '## [Unreleased]\n',
        '## [Unreleased]\n\n## [0.9.0] - 2026-11-29\n\nFirst public version. Proven: made up.\n',
    )
    (work / 'CHANGELOG.md').write_text(log)
    git(work, 'add', '-A')
    git(work, 'commit', '-q', '-m', 'Version 0.9.0')


def snapshot(work, snap):
    """The guide's own block for the snapshot (step 1), then its block for the public address (step 2): the variables
    each asks for are taken from its text, and the test refuses one it does not set."""
    values = {
        'SOURCE': str(work),
        'SNAPSHOT': str(snap),
        'PUBLISH_NAME': 'Publisher',
        'PUBLISH_EMAIL': '1+publisher@users.noreply.github.com',
        'ADDRESS': ADDRESS,
        'RAW': RAW,
    }
    for start, cwd in ((': "${SOURCE', work), ('cd "$SNAPSHOT"\n: "${ADDRESS', snap)):
        text = block(start)
        wanted = set(re.findall(r'\$\{(\w+):\?', text))
        assert wanted <= set(values), 'the guide asks for a variable not set here: %s' % sorted(wanted - set(values))
        done = sh(text, cwd, **values)
        assert done.returncode == 0, done.stdout + done.stderr
        assert 'cd "$SNAPSHOT"' not in text or done.stdout.strip().endswith('1'), done.stdout + done.stderr


def own_tmp(snap):
    """A temporary folder in the scratch copy's parent: what the tests run there leave is removed with it."""
    folder = snap.parent / 'tmp'
    folder.mkdir(exist_ok=True)
    return folder


def run_tests(snap, file, names):
    return subprocess.run(
        [sys.executable, 'tests/' + file, *names],
        cwd=str(snap),
        capture_output=True,
        text=True,
        env={k: v for k, v in os.environ.items() if k not in ('FACTORY_AGENT_RUN', 'TMPDIR')}
        | {'TMPDIR': str(own_tmp(snap))},
        check=False,
    )


class TheReleaseLeavesNoRedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not released.holding({'README.md': (ROOT / 'README.md').read_text()}) or released.edits_done(ROOT):
            raise unittest.SkipTest('this tree is a released one: the release steps have been run on it already')
        cls.tmp = Path(tempfile.mkdtemp())
        cls.work, cls.snap = cls.tmp / 'work', cls.tmp / 'snap'
        cls.work.mkdir()
        copy_of_the_tree(cls.work)
        release(cls.work)
        snapshot(cls.work, cls.snap)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_release_steps_did_what_the_guide_says(self):
        shown = subprocess.run(
            [sys.executable, 'scripts/factory.py', '--version'], cwd=str(self.snap), capture_output=True, text=True
        )
        given = re.search(r'setversion\.py (\d+\.\d+\.\d+)\n', PAGE).group(1)  # the version the guide's own line sets
        self.assertEqual(shown.stdout.strip(), given)
        log = (self.snap / 'CHANGELOG.md').read_text()
        self.assertEqual(len(re.findall(r'(?m)^## \[Unreleased\]', log)), 1)
        self.assertEqual(
            len(
                subprocess.run(
                    ['git', 'log', '--oneline'], cwd=str(self.snap), capture_output=True, text=True
                ).stdout.splitlines()
            ),
            1,
        )
        for needle in ('`## [Unreleased]` once', '`## [Between 0.1.0 and 0.3.0]`'):
            self.assertIn(needle, ' '.join(PAGE.split()))

    def test_each_test_the_release_changes_passes_in_the_public_copy(self):
        for file, names in TESTS:
            done = run_tests(self.snap, file, names)
            self.assertEqual(done.returncode, 0, '%s %s: %s' % (file, names, (done.stdout + done.stderr)[-1500:]))

    def test_each_of_them_still_fails_there_when_its_rule_is_broken(self):
        broken = (
            (
                'README.md',
                'ThePublicAddressPlaceholder',
                'test_documents.py',
                lambda t: t + '\ngit clone %s k\n' % ('<PUBLIC-' + 'REPOSITORY-ADDRESS>'),
            ),
            (
                'INSTALL-FOR-CHATS.md',
                None,
                'test_w22_fs_23.py',
                lambda t: t.replace('/<commit>/INSTALL-FOR-CHATS.md', '/main/INSTALL-FOR-CHATS.md'),
            ),
            (
                'scripts/maintainers/publishfigures.py',
                'PublishCheck.test_a_copy_that_still_holds_a_listed_figure_is_refused_naming_the_note_and_the_page_command_clears_it',
                'test_publish_check.py',
                lambda t: t.replace('def findings(root, files):', 'def findings(root, files):\n    return []', 1),
            ),
            (
                'CHANGELOG.md',
                'TheChangeLogIsCleanedAtTheReleaseThatMakesTheFirstPublicVersion',
                'test_published_words.py',
                lambda t: t.replace('## [0.9.0]', '## [0.8.0]', 1),
            ),
        )
        for rel, name, file, change in broken:
            path = self.snap / rel
            before = path.read_text()
            self.addCleanup(path.write_text, before)
            path.write_text(change(before))
            names = [name] if name else []
            done = run_tests(self.snap, file, names)
            path.write_text(before)
            self.assertNotEqual(done.returncode, 0, '%s did not fail with %s broken' % (file, rel))


if __name__ == '__main__':
    unittest.main()
