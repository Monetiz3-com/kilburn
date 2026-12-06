"""R2: how to publish without publishing the past. `factory publish-check` reads what would go out and prints what it
found; it changes nothing. The steps in docs/PUBLISHING.md are followed once into a scratch folder."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import released

ROOT = Path(__file__).resolve().parent.parent
FACTORY = ROOT / 'scripts' / 'factory.py'
NOREPLY = '1234+someone@users.noreply.github.com'
REAL_ADDRESS = 'person' + '@example' + '.com'  # built in pieces so this file holds no address
ID = {
    'GIT_AUTHOR_NAME': 'Publisher',
    'GIT_AUTHOR_EMAIL': NOREPLY,
    'GIT_COMMITTER_NAME': 'Publisher',
    'GIT_COMMITTER_EMAIL': NOREPLY,
}


def caller_env():
    """The caller's environment without its git settings: an author or a committer address of the person who runs the
    tests must not reach a commit these tests make and judge."""
    return {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}


def git(root, *args, env=None):
    return subprocess.run(
        ['git', '-C', str(root), *args],
        env=dict(caller_env(), **(env or ID)),
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def repo(files, env=None):
    root = Path(tempfile.mkdtemp())
    git(root, 'init', '-q', '-b', 'main')
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    git(root, 'add', '-A')
    git(root, 'commit', '-q', '-m', 'first', env=env)
    return root


def check(root, extra_args=(), no_terms=False, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith('FACTORY_')}
    env.update(FACTORY_ROOT=str(root), FACTORY_SCAN_NO_LOCAL='1')
    if not no_terms:
        env.setdefault('FACTORY_LEAK_TERMS', 'Quillfeather')  # a list of names, so "clean" means something
    env.update(extra)
    return subprocess.run(
        [sys.executable, str(FACTORY), 'publish-check', *extra_args],
        env=env,
        cwd=str(root),
        capture_output=True,
        text=True,
    )


ZORBLATT_ADDRESS = 'https://github.com/Zorblatt-works/tool.git'  # a made-up public copy under a private name
ZORBLATT_RAW = 'https://raw.githubusercontent.com/Zorblatt-works/tool'
PLACEHOLDER = '<PUBLIC-' + 'REPOSITORY-ADDRESS>'  # in pieces: this file is published too
OTHERS = ('<PUBLIC-' + 'RAW-BASE>',)


class PublishCheck(unittest.TestCase):
    def test_the_placeholder_for_the_public_address_in_any_published_file_refuses_and_says_where(self):
        for name in (
            'README.md',
            'docs/QUICKSTART.md',
            'scripts/tool.py',
            'docs/guide.rst',
            'build.sbt',
            'src/Main.java',
            'config.ini',
            'web/app.css',
            'yarn.lock',
        ):
            with self.subTest(name):
                root = repo({'a.txt': 'x\n', name: 'line one\ngit clone %s demo\n' % PLACEHOLDER})
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)  # a refusal's exit code
                self.assertIn('FOUND The file %s still holds %s on line 2' % (name, PLACEHOLDER), r.stdout)
                self.assertIn('filled in when the public copy is made', r.stdout)
                self.assertIn('docs/PUBLISHING.md', r.stdout)

    def test_a_text_file_that_is_not_plain_utf_8_is_refused_never_skipped(self):
        cases = {
            'README.md': ('git clone %s demo\n' % PLACEHOLDER).encode('utf-16'),  # NUL bytes: a placeholder unseen
            'docs/notes.txt': 'caf\xe9 au lait\n'.encode('latin-1'),
            'LICENSE': b'MIT\xff\xfe\n',  # no extension: text by the kit's shipping it so
            'scripts/tool.py': b'x = 1\0\n',
        }
        for name, data in cases.items():
            with self.subTest(name):
                root = repo({'a.txt': 'x\n'})
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(data)
                git(root, 'add', '-A')
                git(root, 'commit', '-q', '--amend', '-m', 'first')
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('The file %s is not plain UTF-8 text: the check cannot read it' % name, r.stdout)

    def test_a_placeholder_hidden_by_nul_bytes_in_a_file_off_the_name_list_is_seen(self):
        text = ('git clone %s demo\n' % PLACEHOLDER).encode()
        cases = {
            'utf-16 with a mark': text.decode().encode('utf-16'),
            'utf-16 big-endian with a mark': b'\xfe\xff' + text.decode().encode('utf-16-be'),
            'utf-16 little-endian, no mark': text.decode().encode('utf-16-le'),
            'utf-16 big-endian, no mark': text.decode().encode('utf-16-be'),
            'utf-32 with a mark': text.decode().encode('utf-32'),
            'utf-32 big-endian with a mark': b'\0\0\xfe\xff' + text.decode().encode('utf-32-be'),
            'one stray NUL byte': text + b'\0',
            'a mark in front of UTF-8 text': b'\xff\xfe' + text,
        }
        for name in ('docs/guide.rst', 'build.sbt'):
            for what, data in cases.items():
                with self.subTest(name, what=what):
                    root = repo({'a.txt': 'x\n'})
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_bytes(data)
                    git(root, 'add', '-A')
                    git(root, 'commit', '-q', '--amend', '-m', 'first')
                    r = check(root)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn('The file %s still holds' % name, r.stdout)

    def test_a_copy_that_still_holds_a_listed_figure_is_refused_naming_the_note_and_the_page_command_clears_it(self):
        import json

        listed = json.loads((ROOT / 'scripts' / 'maintainers' / 'private_figures.json').read_text())
        files = released.notes_before_the_release(listed, lambda note: (ROOT / note).read_text())
        files['scripts/maintainers/private_figures.json'] = (
            ROOT / 'scripts/maintainers/private_figures.json'
        ).read_text()
        root = repo(files)
        said = check(root).stdout
        for item in listed:
            self.assertIn('The note %s still holds a figure from a run on a private project' % item['note'], said)
        page = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
        command = re.search(r"python3 - <<'EOF'\n(.*?)\nEOF\n", page, re.S).group(1)
        done = subprocess.run([sys.executable, '-c', command], cwd=str(root), capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        git(root, 'add', '-A')
        git(root, 'commit', '-q', '--amend', '-m', 'first')
        after = check(root)
        self.assertNotIn('still holds a figure', after.stdout)
        self.assertNotIn('gives a figure of a private project', after.stdout)
        self.assertEqual(after.returncode, 0, after.stdout)

    def test_a_figure_a_listed_note_had_to_lose_is_refused_on_any_other_page_and_the_new_words_pass(self):
        import json

        listed = json.loads((ROOT / 'scripts' / 'maintainers' / 'private_figures.json').read_text(encoding='utf-8'))
        item = next(x for x in listed if x['note'].startswith('changes/docs-b-stranger'))
        old = 'The check refused about one real unit of work in fifteen.'
        self.assertTrue(re.search(item['old'], old))
        base = {
            'scripts/maintainers/private_figures.json': (ROOT / 'scripts/maintainers/private_figures.json').read_text(
                encoding='utf-8'
            )
        }
        said = check(repo(dict(base, **{'docs/OTHER.md': 'Notes.\n\n' + old + '\n'}))).stdout
        self.assertIn('The note docs/OTHER.md still holds a figure from a run on a private project', said)
        clean = 'The check refused ' + item['new'] + '. It ran on 40 files in a public project.'
        said = check(repo(dict(base, **{'docs/OTHER.md': clean}))).stdout
        self.assertNotIn('docs/OTHER.md', said)  # the message the page gets above: a stale text here could never fail

    def test_a_change_log_with_a_build_id_or_phrase_and_a_page_with_the_old_words_are_refused_and_the_cleaned_ones_pass(
        self,
    ):
        from chatstart import releasewords

        ticket = 'W%d-%s%d' % (18, 'P', 7)  # made in pieces: this file is read by the check too
        old = [pair[0] for pair in releasewords.LEARNINGS]
        dirty = {
            'CHANGELOG.md': '## [0.9.0] - 2026-11-29\n\nThe change (%s) after %s.\n'
            % (ticket, releasewords.BUILD_PHRASES[0]),
            'docs/LEARNINGS.md': '# Learnings\n\n' + '\n'.join(old) + '\n',
        }
        for other in ('FS-%d' % 15, 'G3-%d' % 12, 'X10-R%d' % 1, 'wave %d' % 3, 'fix round', 'CTO ruling'):
            planted = dict(dirty, **{'CHANGELOG.md': dirty['CHANGELOG.md'] + 'And %s.\n' % other})
            self.assertIn(other, check(repo(planted)).stdout, other)  # each style of the build's ids and phrases
        said = check(repo(dirty)).stdout
        self.assertIn('the build ticket id %s' % ticket, said)
        self.assertIn('the build phrase "%s"' % releasewords.BUILD_PHRASES[0], said)
        for phrase in old:
            self.assertIn('still says "%s"' % phrase, said)
        clean = {
            'CHANGELOG.md': '## [0.9.0] - 2026-11-29\n\nFirst public version.\n',
            'docs/LEARNINGS.md': '# Learnings\n\n' + '\n'.join(pair[1] for pair in releasewords.LEARNINGS) + '\n',
        }
        after = check(repo(clean))
        self.assertNotIn('build ticket id', after.stdout)
        self.assertNotIn('still says', after.stdout)
        self.assertEqual(after.returncode, 0, after.stdout)

    def test_a_duration_a_memory_size_or_a_count_beside_the_words_private_project_is_refused_on_that_line(self):
        for line in (
            'It took 23 seconds on a private project.',
            'On a private project it used 700 MB.',
            'A private project of 4,000 files was read.',
            'The private project has 30 areas and 900 documents.',
        ):
            with self.subTest(line):
                root = repo({'docs/notes.md': 'first\n' + line + '\n', 'a.txt': 'x\n'})
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(
                    'The file docs/notes.md gives a figure of a private project in the paragraph at line 1', r.stdout
                )

    def test_a_figure_wrapped_or_written_another_way_is_refused_too(self):
        for what, text in (
            ('the phrase wrapped over two lines', 'a large private\nproject, took 41 minutes\n'),
            ('the figure on the next line', 'On a private project the map took\n41 minutes\n'),
            ('a count with a k', 'A private project of 12k files.\n'),
            ('minutes as min', 'A private project: 41 min.\n'),
            ('seconds as s', 'A private project: 41s.\n'),
            ('words for the size', 'A private project used 3 gigabytes.\n'),
            ('a list item', '- First.\n- On a private project it ran 9 hours.\n'),
        ):
            with self.subTest(what):
                root = repo({'changes/note.md': 'Title\n\n' + text, 'a.txt': 'x\n'})
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(
                    'The file changes/note.md gives a figure of a private project in the paragraph at', r.stdout
                )

    def test_a_figure_in_another_list_item_than_the_words_is_not_refused(self):
        root = repo(
            {'docs/notes.md': '- A large private project.\n- It took 41 minutes in a test of ours.\n', 'a.txt': 'x\n'}
        )
        self.assertNotIn('gives a figure of a private project', check(root).stdout)

    def test_a_figure_under_a_heading_that_names_a_private_project_is_refused(self):
        for what, text in (
            ('the paragraph under the heading', '## On a private project\n\nThe map took 41 minutes.\n'),
            ('under a deeper heading', '## On a private project\n\n### Timing\n\nThe map took 41 minutes.\n'),
            ('a list item under it', '# Notes\n\n## On a private project\n\n- It used 3 GB.\n'),
        ):
            with self.subTest(what):
                root = repo({'changes/note.md': text, 'a.txt': 'x\n'})
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('The file changes/note.md gives a figure of a private project', r.stdout)

    def test_a_heading_without_the_words_above_a_figure_and_a_heading_that_ends_the_carry_are_not_refused(self):
        for what, text in (
            ('a heading without the words', '## Timing\n\nThe map took 41 minutes.\n'),
            (
                'the next heading of the same level',
                '## On a private project\n\nWords.\n\n## Timing\n\nIt took 41 minutes.\n',
            ),
            ('a higher heading', '## A\n\n### On a private project\n\nWords.\n\n## B\n\n41 minutes.\n'),
        ):
            with self.subTest(what):
                root = repo({'changes/note.md': text, 'a.txt': 'x\n'})
                self.assertNotIn('gives a figure of a private project', check(root).stdout)

    def test_the_words_alone_a_figure_alone_and_another_line_are_not_refused(self):
        text = 'A large private project.\n\nIt took 23 seconds in a test of ours.\n\nSome 40 files are generated.\n'
        root = repo({'docs/notes.md': text, 'a.txt': 'x\n'})
        r = check(root)
        self.assertNotIn('gives a figure of a private project', r.stdout)

    def test_a_file_that_is_not_text_by_its_name_is_not_read(self):
        root = repo({'a.txt': 'x\n'})
        (root / 'logo.png').write_bytes(b'\x89PNG\0\xff\xfe binary')
        git(root, 'add', '-A')
        git(root, 'commit', '-q', '--amend', '-m', 'first')
        r = check(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_without_the_placeholder_the_same_tree_passes(self):
        root = repo({'README.md': 'git clone https://github.com/owner/repo demo\n', 'a.txt': 'x\n'})
        r = check(root)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('publish-check: clean', r.stdout)

    def test_a_record_one_computer_kept_of_its_own_runs_is_refused(self):
        for name in (
            '.factory/runs/4/log.txt',
            '.factory/page.json',
            'sub/project/.factory/page.json',
            '.claude/settings.' + 'local.json',
        ):
            with self.subTest(name):
                root = repo({'README.md': '# Tool\n', name: 'x\n'})
                r = check(root)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn('The file %s is a record one computer kept of its own runs' % name, r.stdout)

    def test_a_planted_name_is_reported_with_its_file_and_the_command_fails(self):
        root = repo({'README.md': '# Tool\n\nMade by Zephyrine Quillfeather for fun.\n', 'a.py': 'x = 1\n'})
        r = check(root, FACTORY_LEAK_TERMS='Quillfeather')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('README.md', r.stdout)
        self.assertNotIn('Quillfeather', r.stdout)  # what it found is shown redacted, never in full
        self.assertIn('1 file(s)', r.stdout)

    def test_a_clean_tree_with_one_commit_is_clean(self):
        root = repo({'README.md': '# Tool\n\nA small tool.\n', 'a.py': 'x = 1\n'})
        r = check(root, FACTORY_LEAK_TERMS='Quillfeather')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('publish-check: clean', r.stdout)

    def test_a_size_beside_the_words_private_project_stops_the_snapshot(self):
        note = '### Changed\n- It ran on a private project of about 3 million lines of code.\n'
        root = repo({'changes/x.md': note, 'README.md': '# Tool\n'})
        r = check(root)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('changes/x.md', r.stdout)
        self.assertIn('a large private project', r.stdout)
        for other in ('about 3M lines', 'about 3,000,000 lines'):  # the other ways of writing a size in millions
            self.assertEqual(check(repo({'a.md': 'A private project of %s.\n' % other})).returncode, 1, other)
        clean = repo(
            {'changes/x.md': note.replace('of about 3 million lines of code', 'of great size'), 'README.md': '#\n'}
        )
        self.assertEqual(check(clean).returncode, 0)

    def test_the_commit_author_is_looked_at(self):
        env = dict(ID, GIT_AUTHOR_EMAIL=REAL_ADDRESS, GIT_COMMITTER_EMAIL=REAL_ADDRESS)
        root = repo({'README.md': '# Tool\n'}, env=env)
        r = check(root)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('author', r.stdout)
        self.assertNotIn(REAL_ADDRESS, r.stdout)

    def test_more_than_one_commit_is_not_a_snapshot(self):
        root = repo({'README.md': '# Tool\n'})
        (root / 'b.txt').write_text('b\n')
        git(root, 'add', '-A')
        git(root, 'commit', '-q', '-m', 'second')
        r = check(root)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('2 commits', r.stdout)

    def test_it_changes_nothing(self):
        root = repo({'README.md': '# Tool\n\nMade by Quillfeather.\n'})
        before = (git(root, 'status', '--porcelain'), git(root, 'rev-parse', 'HEAD'), (root / 'README.md').read_text())
        check(root, FACTORY_LEAK_TERMS='Quillfeather')
        after = (git(root, 'status', '--porcelain'), git(root, 'rev-parse', 'HEAD'), (root / 'README.md').read_text())
        self.assertEqual(before, after)

    def test_only_tracked_files_are_read(self):
        root = repo({'README.md': '# Tool\n'})
        (root / 'scratch.txt').write_text('Quillfeather\n')  # untracked: it would not be published
        r = check(root, FACTORY_LEAK_TERMS='Quillfeather')
        self.assertEqual(r.returncode, 0, r.stdout)


class ThePublicAddress(unittest.TestCase):
    """`--public`: the public copy's account may be a private name; it is allowed inside the whole address."""

    def run_check(self, page, *public):
        root = repo({'README.md': page})
        return check(root, [x for a in public for x in ('--public', a)], FACTORY_LEAK_TERMS='Zorblatt')

    def test_a_name_only_inside_the_given_address_passes_and_without_it_is_refused(self):
        page = 'Clone %s, or read %s/<commit>/INSTALL.md.\n' % (ZORBLATT_ADDRESS, ZORBLATT_RAW)
        self.assertIn('README.md', self.run_check(page).stdout)
        r = self.run_check(page, ZORBLATT_ADDRESS, ZORBLATT_RAW)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('publish-check: clean', r.stdout)

    def test_the_name_elsewhere_or_in_a_longer_address_is_still_refused(self):
        for rest in (
            'Made by Zorblatt.',
            'Old copy: %s-old' % ZORBLATT_RAW,
            'Fork: https://github.com/Zorblatt-x/t.git',
        ):
            r = self.run_check('Clone %s.\n\n%s\n' % (ZORBLATT_ADDRESS, rest), ZORBLATT_ADDRESS, ZORBLATT_RAW)
            self.assertEqual(r.returncode, 1, rest)
            self.assertIn('README.md', r.stdout, rest)

    def test_a_name_or_any_other_text_is_not_taken_as_an_address(self):
        for given in ('Zorblatt', 'https://github.com/Zorblatt', 'https://example.org/Zorblatt/tool', ''):
            r = self.run_check('Made by Zorblatt.\n', given)
            self.assertEqual(r.returncode, 1, given)
            self.assertIn('is not the address of a public copy on GitHub', r.stdout, given)


class PrivateNames(unittest.TestCase):
    """The owner's private names live in an untracked file of the working repository, which a snapshot does not copy:
    the check takes them from the source, and does not say clean when it had no list at all."""

    def test_names_from_the_source_are_looked_for_in_the_snapshot(self):
        snapshot = repo({'README.md': '# Tool\n\nMade by Zorblatt Industries.\n'})
        source = Path(tempfile.mkdtemp())
        (source / '.factory').mkdir()
        (source / '.factory' / 'local-leak-terms.txt').write_text('Zorblatt\n')
        r = check(snapshot, extra_args=['--terms-from', str(source)])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('README.md', r.stdout)

    def test_with_no_list_of_names_at_all_it_does_not_say_clean(self):
        snapshot = repo({'README.md': '# Tool\n'})
        r = check(snapshot, no_terms=True)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertNotIn('publish-check: clean', r.stdout)
        self.assertIn('--terms-from', r.stdout)
        self.assertIn('No private names were given, so none were looked for', r.stdout)

    def test_a_terms_folder_with_no_list_is_refused(self):
        snapshot = repo({'README.md': '# Tool\n'})
        r = check(snapshot, extra_args=['--terms-from', str(Path(tempfile.mkdtemp()))])
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('no list of private names', r.stdout)


class TheDocumentIsFollowedOnce(unittest.TestCase):
    """The snapshot steps of docs/PUBLISHING.md, run into a scratch folder, make a repository with one commit that
    publish-check calls clean."""

    def steps(self):
        text = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
        section = re.split(r'## (?:\d+\. )?Make the snapshot\n', text)[1].split('\n## ')[0]
        block = re.search(r'```sh\n(.*?)```', section, re.S)
        self.assertIsNotNone(block, 'the snapshot section shows its commands in one sh block')
        return block.group(1)

    def test_the_snapshot_steps_make_one_commit_and_it_checks_clean(self):
        source = repo({'README.md': '# Tool\n\nA small tool.\n', 'sub/a.py': 'x = 1\n', 'CHANGELOG.md': 'x\n'})
        (source / 'untracked.txt').write_text('left behind\n')  # not in the snapshot
        scratch = Path(tempfile.mkdtemp()) / 'snapshot'
        env = dict(
            caller_env(),
            SOURCE=str(source),
            SNAPSHOT=str(scratch),
            PUBLISH_NAME='Publisher',
            PUBLISH_EMAIL=NOREPLY,
        )
        done = subprocess.run(['sh', '-ec', self.steps()], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(git(scratch, 'rev-list', '--count', 'HEAD'), '1')
        self.assertEqual(git(scratch, 'log', '--format=%ae'), NOREPLY)
        self.assertTrue((scratch / 'sub' / 'a.py').is_file())
        self.assertFalse((scratch / 'untracked.txt').exists())
        self.assertEqual(check(scratch).returncode, 0)

    def blocks(self):
        text = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
        check_section = re.split(r'## (?:\d+\. )?Check it before it goes out\n', text)[1].split('\n## ')[0]
        block = re.search(r'```sh\n(.*?)```', check_section, re.S)
        self.assertIsNotNone(block, 'the check section shows its command in one sh block')
        # the snapshot of a toy source has no kit in it: run the real command from this kit
        return block.group(1).replace('python3 scripts/factory.py', '%s %s' % (sys.executable, FACTORY))

    def follow(self, source):
        scratch = Path(tempfile.mkdtemp()) / 'snapshot'
        env = dict(
            caller_env(),
            SOURCE=str(source),
            SNAPSHOT=str(scratch),
            PUBLISH_NAME='Publisher',
            PUBLISH_EMAIL=NOREPLY,
            FACTORY_SCAN_NO_LOCAL='1',
            ADDRESS=ZORBLATT_ADDRESS,
            RAW=ZORBLATT_RAW,
        )
        env.pop('FACTORY_LEAK_TERMS', None)
        done = subprocess.run(['sh', '-ec', self.steps()], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        env['FACTORY_ROOT'] = str(scratch)
        return subprocess.run(['sh', '-c', self.blocks()], env=env, capture_output=True, text=True)

    def test_following_the_check_step_finds_a_private_name_only_the_working_repository_knows(self):
        source = repo({'README.md': '# Tool\n\nMade by Zorblatt Industries.\n'})
        (source / '.factory').mkdir()
        (source / '.factory' / 'local-leak-terms.txt').write_text('Zorblatt\n')  # untracked: a snapshot lacks it
        r = self.follow(source)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('README.md', r.stdout)

    def test_following_the_check_step_allows_a_private_name_inside_the_public_address_and_nowhere_else(self):
        inside = '# Tool\n\n    git clone %s\n\nRead %s/<commit>/README.md.\n' % (ZORBLATT_ADDRESS, ZORBLATT_RAW)
        for page, refused in ((inside, False), (inside + '\nMade by Zorblatt Industries.\n', True)):
            source = repo({'README.md': page})
            (source / '.factory').mkdir()
            (source / '.factory' / 'local-leak-terms.txt').write_text('Zorblatt\n')
            r = self.follow(source)
            self.assertEqual(r.returncode, int(refused), r.stdout + r.stderr)
            self.assertEqual('README.md' in r.stdout, refused, r.stdout)

    def test_following_the_check_step_on_a_clean_source_says_clean(self):
        source = repo({'README.md': '# Tool\n\nA small tool.\n'})
        (source / '.factory').mkdir()
        (source / '.factory' / 'local-leak-terms.txt').write_text('Zorblatt\n')
        r = self.follow(source)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('publish-check: clean', r.stdout)

    def fill_step(self):
        text = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
        section = re.split(r'## (?:\d+\. )?Fill in the public address\n', text)[1].split('\n## ')[0]
        return re.search(r'```sh\n(.*?)```', section, re.S).group(1)

    def snapshot(self, pages):
        """The snapshot steps run on a source whose pages are `pages`; (scratch folder, the environment used)."""
        scratch = Path(tempfile.mkdtemp()) / 'snapshot'
        env = dict(os.environ, SOURCE=str(repo(pages)), SNAPSHOT=str(scratch), PUBLISH_NAME='Publisher')
        env.update(PUBLISH_EMAIL=NOREPLY, FACTORY_SCAN_NO_LOCAL='1')
        done = subprocess.run(['sh', '-ec', self.steps()], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return scratch, env

    def test_the_fill_step_fills_every_page_that_holds_the_placeholder_found_by_search_and_the_check_then_passes(self):
        line = 'git clone %s kilburn\n'
        pages = {
            'README.md': '# Kit\n\n' + line % PLACEHOLDER,
            'docs/QUICKSTART.md': 'Steps\n\n   ' + line % PLACEHOLDER,
            'docs/FIRST_HOUR.md': 'Hour\n\n' + line % PLACEHOLDER,
            'docs/deep/er/new-page.md': 'A page nobody listed\n' + line % PLACEHOLDER * 2,
            'docs/other.md': 'no address here\n',
            'docs/chat.md': 'Install Kilburn: read %s/<commit>/INSTALL-FOR-CHATS.md and follow it\n'
            'git clone %s kilburn\n' % (OTHERS[0], PLACEHOLDER),
        }
        scratch, env = self.snapshot(pages)
        self.assertEqual(check(scratch).returncode, 1)  # unfilled: refused, every page named
        said = check(scratch).stdout
        for name in pages:
            self.assertEqual('The file %s still holds' % name in said, name != 'docs/other.md', name)
        for other in OTHERS:  # each of the four is named, not only the address
            self.assertIn(other, said)
        given = dict(ADDRESS='https://host.example/x.git', RAW='https://raw.example/o/r')
        done = subprocess.run(['sh', '-ec', self.fill_step()], env=dict(env, **given), capture_output=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        for name in pages:
            for mark in (PLACEHOLDER,) + OTHERS:
                self.assertNotIn(mark, (scratch / name).read_text(), name)
        self.assertEqual(
            (scratch / 'docs/chat.md').read_text().splitlines(),
            [
                'Install Kilburn: read https://raw.example/o/r/<commit>/INSTALL-FOR-CHATS.md and follow it',
                'git clone https://host.example/x.git kilburn',
            ],
        )
        self.assertIn('git clone https://host.example/x.git kilburn', (scratch / 'docs/QUICKSTART.md').read_text())
        self.assertEqual(git(scratch, 'rev-list', '--count', 'HEAD'), '1')
        self.assertEqual(check(scratch).returncode, 0, check(scratch).stdout)

    def test_a_page_left_unfilled_is_refused_by_name_even_when_the_others_were_filled(self):
        pages = {'README.md': 'x\n', 'docs/QUICKSTART.md': 'git clone %s k\n' % PLACEHOLDER, 'docs/a.md': 'y\n'}
        scratch, _ = self.snapshot(pages)
        r = check(scratch)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn('The file docs/QUICKSTART.md still holds %s on line 1' % PLACEHOLDER, r.stdout)
        self.assertNotIn('README.md still holds', r.stdout)

    def test_the_document_says_what_a_snapshot_keeps_and_leaves_behind(self):
        text = (ROOT / 'docs' / 'PUBLISHING.md').read_text()
        for word in ('licence', 'change log', 'old commits', 'authors', 'pull requests', 'publish-check'):
            self.assertIn(word, text)


if __name__ == '__main__':
    unittest.main()
