"""The page a chat installs from: one address, one tag and one commit written in one block and repeated exactly, the
owner's one sentence the same in three places, the order of its steps the same as the set-up skill's, nothing fetched
by searching the name or from a moving branch, and a fetch that lands on another commit refused."""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import precheck

from helpers import precheck_online

ROOT = Path(__file__).resolve().parent.parent
PAGES = ['README.md', 'docs/QUICKSTART.md', 'docs/FIRST_HOUR.md', 'docs/INSTALL.md']
HOME = 'docs/PUBLISHING.md'
LEAD = re.compile(r'\*\*([^*]+?)\.\*\*')


def text(rel):
    return (ROOT / rel).read_text()


def constant(page=None, name='ADDRESS'):
    """One line of the block: `KIT-ADDRESS` or `KIT-SENTENCE` of the publishing guide."""
    found = re.findall(r'^KIT-%s: (.+)$' % re.escape(name), page if page is not None else text(HOME), re.M)
    return found[0] if len(found) == 1 else None


def clone_addresses(body):
    return re.findall(r'git clone (\S+)', body)


def sentence_in(body):
    """The addresses written in the owner's sentence `Install Kilburn: read <address> and follow it`."""
    return re.findall(r'Install Kilburn: read (\S+) and follow it', body)


def branch_names(body):
    return re.findall(r'\b(?:main|master|trunk|develop|HEAD~\d|origin/\S+)\b', body)


def wrong_addresses(pages, address):
    return ['%s: %s' % (rel, a) for rel, body in pages.items() for a in clone_addresses(body) if a != address]


def leads(body):
    return LEAD.findall(' '.join(body.split()))


class TheAddressIsWrittenOnceAndRepeatedExactly(unittest.TestCase):
    def test_the_constant_exists_once(self):
        self.assertIsNotNone(constant())

    def test_every_page_that_clones_the_kit_holds_the_constant(self):
        pages = {rel: text(rel) for rel in PAGES}
        self.assertEqual(wrong_addresses(pages, constant()), [])
        self.assertEqual(sentence_in(text('INSTALL-FOR-CHATS.md').split('```text')[1]), [form()])  # the sentence

    def test_a_restored_placeholder_fails(self):
        pages = {rel: text(rel) for rel in PAGES}
        pages['docs/QUICKSTART.md'] = pages['docs/QUICKSTART.md'].replace(constant(), '<your-address-here>')
        self.assertEqual(len(wrong_addresses(pages, constant())), len(clone_addresses(text('docs/QUICKSTART.md'))))
        self.assertTrue(wrong_addresses(pages, constant()))

    def test_no_page_has_a_placeholder_of_its_own_for_the_kit(self):
        for rel in PAGES:
            for a in clone_addresses(text(rel)):
                self.assertEqual(a, constant(), rel)

    def test_a_constant_written_twice_is_no_constant(self):
        self.assertIsNone(constant(text(HOME) + '\nKIT-ADDRESS: other\n'))


def form():
    """The address in the sentence's form, as the constant block writes it."""
    sentence = constant(name='SENTENCE')
    found = sentence_in(sentence or '')
    return found[0] if len(found) == 1 else None


RELEASED_FORM = re.compile(r'https://[^<>\s]+/<commit>/INSTALL-FOR-CHATS\.md')


def form_is_released(found):
    """A released tree has the address filled in: the form no longer holds the placeholder."""
    return found is not None and '<PUBLIC-' not in found


def form_is_right(found, released):
    """Before the release the form holds the placeholder base; after it, the real raw base: and in each state the commit
    is still left to the owner's sentence."""
    if released:
        return RELEASED_FORM.fullmatch(found or '') is not None
    return found == '<PUBLIC-' + 'RAW-BASE>/<commit>/INSTALL-FOR-CHATS.md'


class TheFormInEachState(unittest.TestCase):
    def test_a_wrong_form_fails_in_each_state(self):
        for found, released in (
            ('<PUBLIC-' + 'RAW-BASE>/main/INSTALL-FOR-CHATS.md', False),
            ('https://x.example/o/r/main/INSTALL-FOR-CHATS.md', True),
            ('<PUBLIC-' + 'RAW-BASE>/<commit>/INSTALL-FOR-CHATS.md', True),
            ('https://x.example/o/r/<commit>/INSTALL-FOR-CHATS.md', False),
            (None, True),
        ):
            self.assertFalse(form_is_right(found, released), (found, released))
        self.assertTrue(form_is_right('https://x.example/o/r/<commit>/INSTALL-FOR-CHATS.md', True))
        self.assertTrue(form_is_right('<PUBLIC-' + 'RAW-BASE>/<commit>/INSTALL-FOR-CHATS.md', False))


class TheOneSentenceAndWhatIsFetched(unittest.TestCase):
    def test_the_form_of_the_sentence_is_the_same_in_the_readme_the_page_and_the_constant(self):
        self.assertTrue(form_is_right(form(), form_is_released(form())), form())
        self.assertEqual(sentence_in(text('README.md')), [form()])
        self.assertEqual(sentence_in(text('INSTALL-FOR-CHATS.md')), [form()])

    def test_the_commit_travels_in_the_address_and_no_page_pins_a_tag_or_a_commit_of_its_own(self):
        for rel in ('README.md', 'INSTALL-FOR-CHATS.md', HOME):
            body = text(rel)
            self.assertIsNone(
                re.search(r'\b[0-9a-f]{40}\b|PUBLIC-COMMIT|PUBLIC-TAG|KIT-TAG|KIT-COMMIT|--branch', body), rel
            )
            self.assertEqual(branch_names(body) if rel == 'INSTALL-FOR-CHATS.md' else [], [], rel)
        page = ' '.join(text('INSTALL-FOR-CHATS.md').split())
        self.assertNotIn('this page names a commit', page.lower())
        self.assertIn('The address you were given names a repository and a commit', page)
        self.assertIn('git -C kilburn checkout --detach COMMIT', page)
        self.assertIn('git -C kilburn rev-parse HEAD', page)
        self.assertIn('precheck --kit ADDRESS', page)
        self.assertIn('exactly 40 lowercase letters and digits', page)
        self.assertEqual(clone_addresses(text('INSTALL-FOR-CHATS.md')), ['https://github.com/OWNER/REPOSITORY.git'])
        self.assertNotIn('PUBLIC-REPOSITORY-ADDRESS', text('INSTALL-FOR-CHATS.md'))  # no address of its own to clone
        self.assertIn('the check that matters', page)

    def test_a_restored_old_sentence_fails(self):
        old = 'Install Kilburn for me: fetch it from %s into a folder called kilburn.' % constant()
        for rel in ('README.md', 'INSTALL-FOR-CHATS.md'):
            body = text(rel).replace('Install Kilburn: read %s and follow it' % form(), old)
            self.assertNotEqual(sentence_in(body), [form()], rel)

    def test_a_branch_or_a_tag_in_place_of_the_commit_fails(self):
        page = text('INSTALL-FOR-CHATS.md').replace('checkout --detach COMMIT', 'checkout main')
        self.assertTrue(branch_names(page))
        self.assertIsNotNone(
            re.search(r'--branch', text('INSTALL-FOR-CHATS.md').replace('kilburn\n', 'kilburn --branch v1\n'))
        )

    def test_the_two_lines_are_each_written_once(self):
        for name in ('ADDRESS', 'SENTENCE'):
            self.assertIsNotNone(constant(name=name), name)
        self.assertIsNone(constant(text(HOME) + '\nKIT-ADDRESS: other\n', 'ADDRESS'))

    def test_the_page_is_read_before_anything_is_fetched(self):
        page = ' '.join(text('INSTALL-FOR-CHATS.md').split())
        self.assertLess(
            page.index('You read this page first and fetch nothing else until step 3'), page.index('git clone')
        )
        self.assertLess(page.index('**Say it first.**'), page.index('git clone'))
        self.assertLess(page.index('**Check the conversation.**'), page.index('git clone'))

    def test_later_steps_say_the_folder_you_started_in(self):
        page = ' '.join(text('INSTALL-FOR-CHATS.md').split())
        self.assertIn('in the folder you started in', page)
        self.assertNotIn('in the empty folder this conversation', page)
        self.assertIn('the folder you started in', ' '.join(text('skills/flow/setup.md').split()))


OWNER, NAME = 'Some-Owner', 'kilburn'


def address(commit, owner=OWNER, name=NAME):
    return 'https://raw.githubusercontent.com/%s/%s/%s/INSTALL-FOR-CHATS.md' % (owner, name, commit)


def git(d, *argv):
    return subprocess.run(
        ['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@users.noreply.github.com', *argv],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def repo(base, origin='https://github.com/%s/%s.git' % (OWNER, NAME)):
    """A folder that is its own git clone of `origin`, with two commits; (folder, first commit, second commit)."""
    d = Path(base) / 'kilburn'
    d.mkdir()
    subprocess.run(['git', '-C', str(d), 'init', '-q'], check=True)
    if origin:
        git(d, 'remote', 'add', 'origin', origin)
    names = []
    for n in range(2):
        (d / 'f.txt').write_text('v%d\n' % n)
        git(d, 'add', '-A')
        git(d, 'commit', '-q', '-m', 'c%d' % n)
        names.append(git(d, 'rev-parse', 'HEAD'))
    return d, names[0], names[1]


class AFetchOfAnotherCommitOrRepositoryIsRefused(unittest.TestCase):
    def test_the_address_the_commit_and_the_origin_agree_and_it_passes(self):
        with tempfile.TemporaryDirectory() as t:
            d, first, second = repo(t)
            said, bad = precheck.kit_lines(address(second), d)
            self.assertEqual(bad, 0, said)
            self.assertIn('at the commit you were given', said[0])
            self.assertIn('checking itself', said[0])
            self.assertNotIn('permissions', said[0])

    def test_the_same_repository_in_another_spelling_passes(self):
        for origin in (
            'git' + '@github.com:some-owner/KILBURN',
            'ssh://git' + '@GitHub.com/Some-Owner/kilburn.git',
            'https://github.com/some-owner/kilburn/',
            'https://user' + '@github.com/Some-Owner/Kilburn.git',
        ):
            with tempfile.TemporaryDirectory() as t:
                d, _, second = repo(t, origin)
                self.assertEqual(precheck.kit_lines(address(second), d)[1], 0, origin)

    def test_a_fork_another_owner_another_host_and_a_look_alike_are_refused_at_the_check(self):
        for origin, why in (
            ('https://github.com/Fork-Owner/kilburn.git', 'a fork under another owner'),
            ('https://github.com/Some-Owner/kilburn-fork.git', 'a look-alike name'),
            ('https://github.com/Some-Owner/kilbum.git', 'a look-alike letter'),
            ('https://gitlab.com/Some-Owner/kilburn.git', 'another host'),
            ('https://github.com.evil.example/Some-Owner/kilburn.git', 'a host that begins like it'),
            (None, 'no origin at all'),
        ):
            with tempfile.TemporaryDirectory() as t:
                d, _, second = repo(t, origin)
                said, bad = precheck.kit_lines(address(second), d)
                self.assertEqual(bad, 1, why)
                self.assertIn('cloned from', said[0], why)
                self.assertIn('Stop', said[0], why)

    def test_a_second_remote_a_different_push_address_alternates_a_hook_and_plain_http_are_refused(self):
        def second_remote(d):
            git(d, 'remote', 'add', 'extra', 'https://github.com/Some-Owner/other.git')

        def push_address(d):
            git(d, 'remote', 'set-url', '--push', 'origin', 'https://github.com/Fork-Owner/kilburn.git')

        def alternates(d):
            info = d / '.git' / 'objects' / 'info'
            info.mkdir(parents=True, exist_ok=True)
            (info / 'alternates').write_text('/somewhere/objects\n')

        def hook(d):
            (d / '.git' / 'hooks' / 'post-checkout').write_text('#!/bin/sh\n')

        for plant, words, origin in (
            (second_remote, 'a second remote (extra)', None),
            (push_address, 'pushes to', None),
            (alternates, 'borrows objects', None),
            (hook, 'hook files', None),
            (lambda d: None, 'plain http', 'http://github.com/%s/%s.git' % (OWNER, NAME)),
        ):
            with tempfile.TemporaryDirectory() as t:
                d, _, second = repo(t, origin) if origin else repo(t)
                plant(d)
                said, bad = precheck.kit_lines(address(second), d)
                self.assertEqual(bad, 1, words)
                self.assertIn(words, said[0])

    def test_a_key_in_the_clones_own_configuration_outside_the_short_list_is_refused_and_named(self):
        for key, value in (
            ('core.hooksPath', '/elsewhere'),
            ('core.fsmonitor', 'x'),
            ('core.sshCommand', 'x'),
            ('alias.co', '!x'),
            ('include.path', '../x'),
            ('filter.lfs.clean', 'x'),
            ('core.attributesFile', 'x'),
            ('remote.extra.url', 'https://github.com/Some-Owner/kilburn.git'),
        ):
            with tempfile.TemporaryDirectory() as t:
                d, _, second = repo(t)
                git(d, 'config', '--local', key, value)
                said, bad = precheck.kit_lines(address(second), d)
                self.assertEqual(bad, 1, key)
                if key != 'remote.extra.url':  # a second remote is refused first, by its own sentence
                    self.assertIn(key.lower(), said[0].lower(), key)

    def test_keys_git_or_an_installer_writes_are_refused_with_the_cause_and_the_way_out(self):
        for key, value, words in (
            ('remote.origin.promisor', 'true', 'clone without `--filter`'),
            ('remote.origin.partialclonefilter', 'blob:none', 'clone without `--filter`'),
            ('core.sparseCheckout', 'true', 'clone without `--sparse`'),
            ('submodule.active', '.', 'clone without `--recurse-submodules`'),
            ('core.autocrlf', 'true', 'clone with `git clone -c core.autocrlf=false`'),
        ):
            with tempfile.TemporaryDirectory() as t:
                d, _, second = repo(t)
                git(d, 'config', '--local', key, value)
                said, bad = precheck.kit_lines(address(second), d)
                self.assertEqual(bad, 1, key)
                self.assertIn('your own git settings may add', said[0].lower(), key)
                self.assertIn(words, said[0], key)

    def test_a_missing_or_unreadable_configuration_file_and_a_git_file_are_refused(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            (d / '.git' / 'config').unlink()
            said, bad = precheck.kit_lines(address(second), d)
            self.assertEqual(bad, 1)
            self.assertIn('configuration file could not be read', said[0])
            (d / '.git' / 'config').write_bytes(b'\xff\xfe\x00[core\n')
            self.assertEqual(precheck.kit_lines(address(second), d)[1], 1)
            (d / '.git' / 'config').unlink()
            (d / '.git' / 'config').mkdir()
            self.assertIn('configuration file could not be read', precheck.kit_lines(address(second), d)[0][0])
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            import shutil

            shutil.move(str(d / '.git'), str(Path(t) / 'elsewhere'))
            (d / '.git').write_text('gitdir: ../elsewhere\n')
            self.assertIn('not a clone', precheck.kit_lines(address(second), d)[0][0])

    def test_the_line_ending_value_that_leaves_the_files_alone_is_accepted(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            git(d, 'config', '--local', 'core.autocrlf', 'false')
            self.assertEqual(precheck.kit_lines(address(second), d)[1], 0)

    def test_the_configuration_is_read_as_a_file_before_any_git_command_runs(self):
        from unittest import mock

        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            git(d, 'config', '--local', 'remote.origin.promisor', 'true')
            with mock.patch('sfk.common.run', side_effect=AssertionError('a git command ran')):
                said, bad = precheck.kit_lines(address(second), d)
            self.assertEqual(bad, 1)
            self.assertIn('remote.origin.promisor', said[0])

    def test_a_plain_clones_own_keys_pass(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            git(d, 'config', '--local', 'branch.main.remote', 'origin')
            git(d, 'config', '--local', 'branch.main.merge', 'refs/heads/main')
            git(d, 'config', '--local', 'core.ignorecase', 'false')
            self.assertEqual(precheck.kit_lines(address(second), d)[1], 0)

    def test_the_same_sentence_names_what_is_left_unlooked_at(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            said = precheck.kit_lines(address(second), d)[0][0]
            self.assertIn("git's configuration outside this clone's own file", said)

    def test_a_sample_hook_is_no_refusal(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            (d / '.git' / 'hooks').mkdir(exist_ok=True)
            (d / '.git' / 'hooks' / 'pre-commit.sample').write_text('#!/bin/sh\n')
            self.assertEqual(precheck.kit_lines(address(second), d)[1], 0)

    def test_kit_together_with_kit_dev_is_refused_and_kit_dev_says_not_verified_first(self):
        with tempfile.TemporaryDirectory() as t:

            def run(*argv):
                return subprocess.run(
                    precheck_online(*argv),
                    cwd=t,
                    capture_output=True,
                    text=True,
                )

            both = run('--kit', address('0' * 40), '--kit-dev')
            self.assertEqual(both.returncode, 1)
            self.assertIn('not both', both.stdout)
            self.assertTrue(run('--kit-dev').stdout.startswith('NOT VERIFIED'))

    def test_another_commit_is_refused_in_words(self):
        with tempfile.TemporaryDirectory() as t:
            d, first, second = repo(t)
            said, bad = precheck.kit_lines(address(first), d)  # the stand-in fetch landed on the second
            self.assertEqual(bad, 1)
            self.assertIn('not the commit you were given, %s' % first, said[0])

    def test_a_branch_a_short_commit_an_upper_case_commit_and_no_clone_are_refused_before_git_runs(self):
        with tempfile.TemporaryDirectory() as t:
            d, _, second = repo(t)
            for bad_address in (
                'https://raw.githubusercontent.com/%s/%s/main/INSTALL-FOR-CHATS.md' % (OWNER, NAME),
                address(second[:12]),
                address(second.upper()),
                'main',
                '',
            ):
                said, bad = precheck.kit_lines(bad_address, d)
                self.assertEqual(bad, 1, bad_address)
                self.assertIn('is not of the form', said[0])
            inside = d / 'sub'
            inside.mkdir()
            self.assertIn('not a clone', precheck.kit_lines(address(second), inside)[0][0])

    def test_a_form_or_any_text_with_angle_brackets_is_refused_for_everyone(self):
        for text_ in ('<commit>', '<PUBLIC-' + 'RAW-BASE>/<commit>/INSTALL-FOR-CHATS.md', 'x<y'):
            said, bad = precheck.kit_lines(text_)
            self.assertEqual(bad, 1, text_)
            self.assertIn('still holds its form', said[0])

    def test_working_on_the_kit_itself_is_a_separate_explicit_option(self):
        said, bad = precheck.kit_lines(None, dev=True)
        self.assertEqual(bad, 0)
        self.assertIn('not a published version', said[0])

    def test_the_command_runs_it_and_its_exit_status_follows(self):
        with tempfile.TemporaryDirectory() as t:

            def run(*argv):
                return subprocess.run(
                    precheck_online(*argv),
                    cwd=t,
                    capture_output=True,
                    text=True,
                )

            self.assertEqual(run('--kit', '<commit>').returncode, 1)
            self.assertEqual(run('--kit', address('0' * 40)).returncode, 1)
            self.assertEqual(run('--kit-dev').returncode, 0)


class WhatGitsOwnCheckDoesNotSeeIsNamedAndRefused(unittest.TestCase):
    def planted(self, t):
        d, _, second = repo(t)
        (d / '.gitignore').write_text('.venv/\n__pycache__/\n')
        git(d, 'add', '-A')
        git(d, 'commit', '-q', '-m', 'ignore')
        return d, git(d, 'rev-parse', 'HEAD')

    def test_a_clean_clone_passes_and_each_repro_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            d, head = self.planted(t)
            self.assertEqual(precheck.kit_lines(address(head), d)[1], 0)
            (d / '.venv').mkdir()
            (d / '.venv' / 'planted.py').write_text('x\n')
            said, bad = precheck.kit_lines(address(head), d)
            self.assertEqual(bad, 1)
            self.assertIn('.venv', said[0])
            self.assertIn('ignored by git', said[0])

    def test_a_file_marked_assume_unchanged_or_skip_worktree_and_then_edited_is_named(self):
        for flag in ('--assume-unchanged', '--skip-worktree'):
            with tempfile.TemporaryDirectory() as t:
                d, head = self.planted(t)
                git(d, 'update-index', flag, 'f.txt')
                (d / 'f.txt').write_text('edited in secret\n')
                self.assertEqual(git(d, 'status', '--porcelain'), '')  # git's own check does not see it
                said, bad = precheck.kit_lines(address(head), d)
                self.assertEqual(bad, 1, flag)
                self.assertIn('hidden from the check git does on its own', said[0])
                self.assertIn('f.txt', said[0])

    def test_the_content_of_each_tracked_file_is_compared_to_the_commit_not_only_git_status(self):
        from sfk.common import run

        with tempfile.TemporaryDirectory() as t:
            d, head = self.planted(t)
            self.assertEqual(precheck.tracked_differences(d.resolve(), run)[0], [])
            git(d, 'update-index', '--assume-unchanged', 'f.txt')
            (d / 'f.txt').write_text('edited in secret\n')
            self.assertEqual(git(d, 'status', '--porcelain'), '')
            self.assertEqual(precheck.tracked_differences(d.resolve(), run)[0], ['f.txt'])

    def test_an_edited_and_an_added_file_are_named(self):
        with tempfile.TemporaryDirectory() as t:
            d, head = self.planted(t)
            (d / 'f.txt').write_text('changed\n')
            (d / 'planted.py').write_text('x\n')
            said, bad = precheck.kit_lines(address(head), d)
            self.assertEqual(bad, 1)
            self.assertIn('f.txt', said[0])
            self.assertIn('planted.py', said[0])


class TheOrderOfTheStepsIsTheSkills(unittest.TestCase):
    def test_the_page_and_the_set_up_skill_name_the_same_steps_in_the_same_order(self):
        page = leads(text('INSTALL-FOR-CHATS.md'))
        skill = leads(text('skills/flow/setup.md').split('## Do')[1].split('1. Fix the scope')[0])
        self.assertEqual(page[:7], skill)
        self.assertEqual(len(skill), 7)
        self.assertEqual(skill[0], 'Say it first')
        self.assertEqual(skill[-1], 'Read the set-up skill')

    def test_a_step_moved_in_the_skill_is_seen(self):
        body = text('skills/flow/setup.md').split('## Do')[1].split('1. Fix the scope')[0]
        one, two = '**Say it first.**', '**Check the conversation.**'
        swapped = body.replace(one, '@@').replace(two, one).replace('@@', two)
        self.assertNotEqual(leads(swapped), leads(text('INSTALL-FOR-CHATS.md'))[:7])


class WhatTheChatIsToldFirst(unittest.TestCase):
    def setUp(self):
        self.page = ' '.join(text('INSTALL-FOR-CHATS.md').split())

    def test_it_never_clones_what_a_search_found(self):
        self.assertIn('Never fetch a repository you found by searching for the name Kilburn', self.page)

    def test_it_asks_for_a_new_conversation_in_an_empty_folder_and_gives_the_full_path(self):
        self.assertIn('brand-new conversation, opened in an empty folder', self.page)
        self.assertIn('use that full path in every command', self.page)

    def test_it_names_both_tools_and_the_refusal_rule(self):
        sandbox = "A real run will show what each tool's default sandbox allows"
        for word in ('Claude Code', 'Codex', 'never choose "always allow"', sandbox):
            self.assertIn(word, self.page)

    def test_the_front_page_says_where_it_runs(self):
        readme = ' '.join(text('README.md').split())
        self.assertIn('runs inside Claude Code or Codex opened in a folder', readme)
        self.assertIn('a plain Claude or ChatGPT page has no folder and no terminal for it to work in', readme)


if __name__ == '__main__':
    unittest.main()
