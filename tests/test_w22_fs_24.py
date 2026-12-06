"""The check of the computer before set-up: each cause has its own sentence and remedy and none gives another's, it
runs with no settings, and what a tool prints that looks like a secret is withheld. The tools are stand-ins on a PATH
of their own; the network answer and the platform are stood in for."""

import argparse
import contextlib
import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import answers, command, precheck
from hostos import host, procs

from helpers import precheck_online

ROOT = Path(__file__).resolve().parent.parent
GOOD = {
    'git': 'echo "git version 2.43.0"',
    'gh': 'echo "Logged in to github.com account octo-owner (keyring)"',
    'claude': 'echo "logged in"',
    'codex': 'echo "Logged in using ChatGPT"',
    'openssl': 'echo "OpenSSL 3"',
}
# the words of each cause that no other cause's sentence holds
ONLY = {
    'git missing': 'git is not installed',
    'git old': 'git is older than 2.31',
    'gh missing': 'The GitHub tool `gh` is not installed',
    'gh signed out': 'gh is not signed in',
    'gh network': 'gh could not reach GitHub',
    'variable': 'wins over your login',
    'sandbox': "The network is off in this chat's sandbox",
    'offline': 'github.com does not answer',
    'claude out': 'Claude Code is installed but not signed in',
    'codex missing': 'Codex is not installed',
}


def stand_ins(base, **tools):
    """A folder of stand-in tools; a tool given as None is left out."""
    d = Path(base) / 'bin'
    d.mkdir()
    for name, body in dict(GOOD, **tools).items():
        if body is None:
            continue
        f = d / name
        f.write_text('#!/bin/sh\n%s\n' % body)
        f.chmod(f.stat().st_mode | stat.S_IXUSR)
    return d


def check(tools=None, env=None, online=True, platform=None, windows=False):
    """(exit code, printed text) of the real command, with stand-in tools first and alone on the path."""
    with tempfile.TemporaryDirectory() as t:
        d = stand_ins(t, **(tools or {}))
        proj = Path(t) / 'empty'
        proj.mkdir()
        out = io.StringIO()
        patches = [
            mock.patch.dict(
                os.environ, dict({'PATH': str(d), 'HOME': str(Path(t) / 'home')}, **(env or {})), clear=True
            ),
            mock.patch.object(precheck, 'reach', lambda: online),
            mock.patch('os.getcwd', lambda: str(proj)),
        ]
        # a Mac says more of a tool whose sign-in is in the Keychain (it has tests of its own): not a Mac unless said
        patches.append(mock.patch.object(sys, 'platform', platform or 'linux'))
        if windows:  # the one seam that says which computer this is; this one still runs the POSIX stand-in tools
            patches += [
                mock.patch.object(host, 'is_windows', lambda: True),
                mock.patch.object(procs, 'new_group', lambda: {'start_new_session': True}),
                mock.patch.object(procs, 'adopt', lambda proc: None),
                mock.patch.object(procs, 'host', mock.Mock(is_windows=lambda: False)),
            ]
        with contextlib.ExitStack() as stack, contextlib.redirect_stdout(out):
            for p in patches:
                stack.enter_context(p)
            code = command.run(argparse.Namespace(cmd='precheck'), proj, None, None, None, None)
    return code, out.getvalue()


def problems(text):
    return [x for x in text.splitlines() if x.startswith('PROBLEM')]


class EachCauseHasItsOwnSentence(unittest.TestCase):
    CASES = {
        'git missing': {'tools': {'git': None}},
        'git old': {'tools': {'git': 'echo "git version 2.20.1"'}},
        'gh missing': {'tools': {'gh': None}},
        'gh signed out': {'tools': {'gh': 'echo "You are not logged into any GitHub hosts" >&2; exit 1'}},
        'gh network': {'tools': {'gh': 'echo "error connecting to api.github.com" >&2; exit 1'}},
        'variable': {'env': {precheck.TOKEN_VARIABLES[0]: 'x'}},
        'sandbox': {'online': False, 'env': {'CODEX_SANDBOX_NETWORK_DISABLED': '1'}},
        'offline': {'online': False},
        'claude out': {'tools': {'claude': 'echo "not logged in"; exit 1'}},
        'codex missing': {'tools': {'codex': None}},
    }

    def test_a_computer_with_everything_is_ready(self):
        code, text = check()
        self.assertEqual((code, problems(text)), (0, []), text)
        self.assertIn('gh is signed in as octo-owner.', text)
        self.assertIn('This computer is ready for set-up.', text)

    def test_each_failure_gives_its_own_sentence_and_no_other(self):
        for name, case in self.CASES.items():
            code, text = check(**case)
            found = problems(text)
            self.assertEqual(code, 1, name)
            self.assertEqual(len(found), 1, (name, text))
            self.assertIn(ONLY[name], found[0], name)
            for other, words in ONLY.items():
                if other != name:
                    self.assertNotIn(words, found[0], (name, other))

    def test_the_token_value_is_never_shown(self):
        _, text = check(env={precheck.TOKEN_VARIABLES[0]: 'sekret-value-1234'})
        self.assertNotIn('sekret-value-1234', text)

    def test_windows_is_checked_like_any_computer_and_says_no_agent_starts(self):
        code, text = check(windows=True)
        self.assertEqual((code, problems(text)), (0, []), text)  # what works there is checked, and nothing is a problem
        self.assertIn('ok: This is Windows. The kit starts no agent on Windows itself yet', text)
        self.assertIn('run the kit inside WSL', text)
        self.assertIn('gh is signed in as octo-owner.', text)  # the other rows are there
        self.assertNotIn('Windows', check()[1])  # and no other computer says it
        broken = check(windows=True, tools={'gh': None})
        self.assertEqual(broken[0], 1)  # a missing tool is still a problem on Windows
        self.assertIn(precheck.SAY['gh missing'], broken[1])

    def test_no_two_causes_share_a_sentence(self):
        said = [v for k, v in precheck.SAY.items() if k not in ('gh in', 'net ok', 'tool in')]
        self.assertEqual(len(said), len(set(said)))


class TheAccountIsNamedFromWhatGhPrints(unittest.TestCase):
    def test_the_name_is_read_from_any_line_and_never_guessed(self):
        said = (
            'echo github.com; echo "  ✓ Logged in to github.com account other-name (keyring)"; echo "  - Active: true"'
        )
        self.assertIn('gh is signed in as other-name.', check(tools={'gh': said})[1])
        two = (
            'echo "Logged in to github.com account one (keyring)"; echo "Logged in to github.com account two (keyring)"'
        )
        text = check(tools={'gh': two})[1]
        self.assertIn('more than one account (one, two)', text)
        self.assertNotIn('signed in as one', text)
        none = check(tools={'gh': 'echo "all good"'})[1]
        self.assertIn('does not name the account', none)
        self.assertNotIn('signed in as all', none)


class ATimeoutAndAWithheldAnswerHaveTheirOwnSentences(unittest.TestCase):
    def test_a_tool_that_does_not_answer_in_time_is_not_the_network_or_a_signed_out_account(self):
        with mock.patch.object(precheck, 'LIMIT', 1):
            code, text = check(tools={'gh': '%s 5' % shutil.which('sleep')})
        found = problems(text)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, text)
        self.assertIn('gh did not answer in 1 seconds', found[0])
        for words in (ONLY['gh network'], ONLY['gh signed out'], ONLY['offline']):
            self.assertNotIn(words, found[0])

    def test_a_withheld_answer_is_said_to_be_withheld_and_not_to_be_signed_out(self):
        token = 'ghp_' + 'aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3fG5'
        for tool in ('gh', 'claude'):
            _, text = check(tools={tool: 'echo "failed with %s" >&2; exit 1' % token})
            found = problems(text)
            self.assertEqual(len(found), 1, text)
            self.assertIn('answered; the text was withheld', found[0])
            self.assertNotIn('not signed in', found[0])
            self.assertNotIn(token, text)

    def test_the_two_sentences_are_not_in_the_list_of_one_cause_each_twice(self):
        self.assertNotEqual(precheck.SAY['timeout'], precheck.SAY['withheld'])


class WhatAToolPrintsIsCut(unittest.TestCase):
    def test_a_secret_in_an_error_is_withheld(self):
        token = 'ghp_' + 'aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3fG5'
        _, text = check(tools={'gh': 'echo "error connecting to api.github.com with %s" >&2; exit 1' % token})
        self.assertNotIn(token, text)
        self.assertNotIn(token[:12], text)


class ItRunsWithNoSettings(unittest.TestCase):
    def test_the_command_in_a_folder_with_nothing_in_it(self):
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run(
                precheck_online(),
                cwd=t,
                capture_output=True,
                text=True,
                env=dict(os.environ, HOME=t),
                check=False,
            )
        self.assertNotIn('Traceback', r.stderr)
        self.assertIn('instruction file(s)', r.stdout)
        self.assertNotIn('no settings', r.stdout + r.stderr)


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class TheOwnerWithNoTerminalAndTheOneAccountAreToldBeforeAccountsAreMade(unittest.TestCase):
    """One wording, the kit's own: `chatstart.answers.opening`; the page quotes it and the skill holds its key words."""

    def spoken(self):
        return answers.opening(2, False)

    def test_the_page_quotes_the_words_the_kit_says_and_before_anything_is_fetched(self):
        page = flat('INSTALL-FOR-CHATS.md')
        accounts, terminal = self.spoken()
        self.assertIn(accounts.replace('and you have 2;', 'and you have N;'), page)
        self.assertIn(terminal, page)
        self.assertLess(page.index(terminal), page.index('## 2.'))  # said in the first step

    def test_the_skill_holds_the_key_words_in_its_first_questions(self):
        skill = flat('skills/flow/setup.md')
        said = ' '.join(self.spoken())
        for words in (answers.ONE_ACCOUNT.rstrip('.'), answers.NO_LEAVE):
            self.assertIn(words.lower(), said.lower())
            self.assertIn(words.lower(), skill.lower())
        self.assertIn('`factory demo` is the path that needs none', skill)
        self.assertLess(skill.index(answers.NO_LEAVE), skill.index('the repository (new or existing'))

    def test_a_sentence_changed_in_the_page_or_the_skill_is_seen(self):
        page, skill = flat('INSTALL-FOR-CHATS.md'), flat('skills/flow/setup.md')
        self.assertNotIn(self.spoken()[1], page.replace('the demo needs none', 'the demo needs one'))
        self.assertNotIn(answers.NO_LEAVE, skill.replace('is not left', 'is left'))
        self.assertNotIn(answers.ONE_ACCOUNT.lower().rstrip('.'), skill.replace('refused by design', 'allowed'))

    def test_the_key_for_a_merge_that_goes_live_is_deploy_goes_live(self):
        self.assertIn('deploy_goes_live', answers.TYPED)
        self.assertNotIn('deploy_live', answers.TYPED)

    def test_the_page_and_the_skill_say_where_the_project_is_and_where_commands_run(self):
        page = flat('INSTALL-FOR-CHATS.md')
        for words in (
            'Ask the owner for the project\'s folder, or "there is none yet"',
            'with that folder as the working folder',
            'this conversation stays in the folder you started in',
            'which setting does that a real run will show',
        ):
            self.assertIn(words, page)
        self.assertIn('**Ask where the project is.**', flat('skills/flow/setup.md'))


if __name__ == '__main__':
    unittest.main()
