"""docs/COMMANDS.md is held to the command line: every command, option and allowed word that factory.py defines is in
the document, nothing is in it that factory.py does not define, each command's section has the same parts, and the
examples that need no network show what the command really prints."""

import argparse
import io
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'COMMANDS.md').read_text()
OFFLINE = (
    'factory init',
    'factory scan leak.md',
    'factory records verify',
    'factory task-lint',
    'factory review-run run-1',
    'factory hidden sync',
    'factory plan check',
    'factory fragments table rows',
)  # the examples this file runs; every other example says it is not checked
PARTS = ('**What it does.**', '**Who and when.**', '**Arguments', '**What it prints', '**What can go wrong.**')


class Captured(Exception):
    pass


def parser():
    """The root parser, taken from the call that factory.main makes, before anything runs."""
    real = argparse.ArgumentParser.parse_args

    def take(self, args=None, namespace=None):
        raise Captured(self)

    with mock.patch.object(argparse.ArgumentParser, 'parse_args', take):
        try:
            factory.main(['doctor'])
        except Captured as c:
            return c.args[0]
    raise AssertionError('the parser was not reached %r' % real)


def commands():
    root = parser()
    sub = next(a for a in root._actions if isinstance(a, argparse._SubParsersAction))
    return dict(sub.choices)


def sections():
    """{command: its text}: each `### `NAME`` heading to the next heading (a `#` line inside a code block is
    not a heading)."""
    out, name, fenced = {}, None, False
    for line in TEXT.splitlines():
        if line.startswith('```'):
            fenced = not fenced
        m = None if fenced else re.match(r'### `([\w-]+)`$', line)
        if m:
            name = m[1]
            out[name] = ''
        elif not fenced and re.match(r'#{1,3} ', line):
            name = None
        elif name:
            out[name] += line + '\n'
    return out


def options_of(p):
    """(the names a document must give, {name: choices}) for one command's parser."""
    names, choices = [], {}
    for a in p._actions:
        if isinstance(a, argparse._HelpAction):
            continue
        name = a.option_strings[0] if a.option_strings else a.dest
        names.append(name)
        if a.choices:
            choices[name] = [str(c) for c in a.choices]
    return names, choices


def option_rows(section):
    """{name: the row's text} of the Options table: the first word of the first cell, in backticks."""
    block = section.split('**Arguments', 1)[1].split('**What it prints', 1)[0] if '**Arguments' in section else ''
    rows = {}
    for line in block.splitlines():
        m = re.match(r'\|\s*`([^`\s]+)[^`]*`\s*\|(.*)\|\s*$', line)
        if m:
            rows[m[1]] = m[2]
    return rows


class EveryCommandIsHere(unittest.TestCase):
    def test_every_command_has_a_section_and_every_section_is_a_command(self):
        self.assertEqual(sorted(sections()), sorted(commands()))

    def test_the_table_at_a_glance_lists_every_command_once(self):
        glance = TEXT.split('## The commands at a glance', 1)[1].split('\n---', 1)[0]
        listed = re.findall(r'^\| `([\w-]+)` \|', glance, re.M)
        self.assertEqual(sorted(listed), sorted(commands()))

    def test_every_section_has_the_same_parts(self):
        for name, text in sections().items():
            for part in PARTS:
                self.assertIn(part, text, '%s has no %s' % (name, part))
            self.assertIn('Exit status: ', text, '%s says nothing of its exit status' % name)
            order = [text.index(part) for part in PARTS]
            self.assertEqual(order, sorted(order), '%s has its parts out of order' % name)


class TheGlanceAndTheRules(unittest.TestCase):
    def glance(self):
        text = TEXT.split('## The commands at a glance', 1)[1].split('\n---', 1)[0]
        return {m[1]: m[3] for m in re.finditer(r'^\| `([\w-]+)` \| ([^|]*) \| ([^|]*) \|$', text, re.M)}

    def test_the_owners_commands_are_the_ones_the_guard_refuses_to_agents(self):
        from sfk.hook import OWNER_ONLY

        said = re.search(r'\*\*The owner\'s commands\*\* are (.*?)\. They refuse', TEXT, re.S)[1]
        self.assertEqual(sorted(re.findall(r'`([\w-]+)`', said)), sorted(OWNER_ONLY))
        who = self.glance()
        for name in OWNER_ONLY:
            self.assertTrue(who[name].startswith('the owner'), "%s is the owner's command: %s" % (name, who[name]))

    def test_an_example_is_marked_as_one_unless_this_file_runs_it(self):
        ran = {c.split()[1] for c in OFFLINE}
        for name, text in sections().items():
            line = next(x for x in text.splitlines() if x.startswith('**What it prints'))
            self.assertEqual('the wording can differ' in line, name not in ran, '%s: %s' % (name, line))


def sample_args(p, skip=None):
    """A command line that gives every option and argument of the parser `p` a value (one of each exclusive group),
    except `skip`: what a person who typed everything would have typed."""
    chosen = set()
    for g in p._mutually_exclusive_groups:
        chosen.update(g._group_actions[:1])
    flags, positionals, gone = [], [], False
    for a in p._actions:
        if isinstance(a, argparse._HelpAction):
            continue
        gone = gone or a is skip  # a positional left out lets the next one take its place, so the later ones go too
        if a is skip or (gone and not a.option_strings):
            continue
        if any(a in g._group_actions for g in p._mutually_exclusive_groups) and a not in chosen:
            continue
        value = a.choices and [sorted(a.choices)[0]] or (['1'] if a.type is int else ['x'])
        if a.option_strings:
            flags += [a.option_strings[0]] + ([] if a.nargs == 0 else value)
        else:
            positionals += value
    return flags + positionals


def refuses_without(p, action):
    """True when the real parser refuses the command line that has everything but `action`; Python's own `required`
    flag is not read, since it differs between versions for an argument that takes the rest of the line."""

    def accepts(argv):
        with redirect_stderr(io.StringIO()):
            try:
                p.parse_args(argv)
            except SystemExit:
                return False
        return True

    assert accepts(sample_args(p)), 'the sample command line for %s is not accepted' % p.prog
    return not accepts(sample_args(p, skip=action))


class EveryOptionIsHere(unittest.TestCase):
    def test_each_option_and_argument_is_in_its_commands_table_and_nothing_else_is(self):
        secs = sections()
        for name, p in commands().items():
            want, choices = options_of(p)
            if not want:
                self.assertIn(
                    '**Arguments.** None.', secs[name], '%s takes nothing, and the document must say so' % name
                )
                self.assertEqual(option_rows(secs[name]), {}, name)
                continue
            self.assertNotIn('**Arguments.** None', secs[name], '%s takes options' % name)
            rows = option_rows(secs[name])
            self.assertEqual(sorted(rows), sorted(want), 'the options of `%s`' % name)
            for opt, words in choices.items():
                for w in words:
                    self.assertIn('`%s`' % w, rows[opt], 'the allowed word %s of %s %s' % (w, name, opt))

    def test_a_required_one_is_called_required_and_an_optional_one_is_not(self):
        secs = sections()
        for name, p in commands().items():
            rows = option_rows(secs[name])
            required_groups = [g for g in p._mutually_exclusive_groups if g.required]
            for a in p._actions:
                if isinstance(a, argparse._HelpAction):
                    continue
                key = a.option_strings[0] if a.option_strings else a.dest
                if required_groups and any(a in g._group_actions for g in required_groups):
                    continue  # "exactly one is required" is said above the table
                needed = refuses_without(p, a)  # what the parser does, not its own flag: Python 3.9 flags `map`'s rest
                says = 'Required' in rows[key]  # of the line as required, later versions do not
                self.assertEqual(
                    says,
                    needed,
                    '%s %s: the parser refuses without it=%s, the document says %s' % (name, key, needed, says),
                )

    def test_a_default_the_parser_gives_is_the_one_the_document_gives(self):
        for name, key, default in (('scan-diff', 'head', 'HEAD'), ('fragments', '--head', 'HEAD')):
            row = option_rows(sections()[name])[key]
            self.assertIn('`%s`' % default, row)
            action = next(a for a in commands()[name]._actions if (a.option_strings or [a.dest])[0] == key)
            self.assertEqual(action.default, default)

    def test_the_commands_that_take_one_of_two_flags_say_so(self):
        for name in ('machine', 'flow-table'):
            groups = commands()[name]._mutually_exclusive_groups
            self.assertTrue(groups, name)
            self.assertIn('exactly one' if groups[0].required else 'at most one', sections()[name].lower())


class Exits(unittest.TestCase):
    def run_cli(self, argv, cwd):
        out, err = io.StringIO(), io.StringIO()
        env = {'FACTORY_ROOT': str(cwd)}
        with mock.patch.dict(os.environ, env), redirect_stdout(out), redirect_stderr(err):
            try:
                code = factory.main(argv)
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()

    def test_the_three_exit_codes_the_document_opens_with(self):
        cwd = Path(tempfile.mkdtemp())
        self.assertEqual(self.run_cli(['bogus'], cwd)[0], 2)
        self.assertEqual(self.run_cli(['install', '--tool', 'nope'], cwd)[0], 1)
        self.assertEqual(self.run_cli(['records', 'verify'], cwd)[0], 0)
        self.assertIn('`0`: it did its work', TEXT)
        self.assertIn('`2`: the command line itself is wrong', TEXT)

    def test_scan_says_two_for_unread_paths_and_lists_two_hundred_files_at_most(self):
        cwd = Path(tempfile.mkdtemp())
        folder = cwd / 'docs'
        folder.mkdir()
        (folder / 'ok.md').write_text('clean\n')
        (folder / 'broken.md').symlink_to(cwd / 'nowhere')  # a link to nowhere cannot be read
        code, out = self.run_cli(['scan', str(folder)], cwd)
        self.assertEqual(code, 2)
        self.assertIn('not scanned', out)
        self.assertEqual(self.run_cli(['scan', str(cwd / 'missing')], cwd)[0], 1)  # a path that is not there: refused
        many = []
        for i in range(205):
            f = cwd / ('mail%d.txt' % i)
            f.write_text('mail: %s\n' % '@'.join(('x%d' % i, 'example.com')))  # an address, not written out here
            many.append(str(f))
        code, out = self.run_cli(['scan'] + many, cwd)
        self.assertEqual(code, 1)
        self.assertIn('5 more file(s) with hits are not listed (secrets come first)', out)
        section = sections()['scan']
        for said in ('`2` with no', 'at most `200`', 'the ones with a secret first'):
            self.assertIn(said, ' '.join(section.split()))


class ScanSaysWhatItFoundAndGoesOn(unittest.TestCase):
    def test_a_long_list_gets_a_hits_by_kind_line_and_a_resumed_scan_ends_as_an_unbroken_one(self):
        import itertools

        from test_w19_scan import TOKEN, project, scan

        from sfk import leaks

        said = ' '.join(sections()['scan'].split())
        self.assertIn('with more than `20` files with hits, a "hits by kind" line comes above the list', said)
        self.assertIn('ends with the same exit status and closing line as an unbroken scan', said)
        few = project(**{'f%02d.md' % i: 'key %s %d\n' % (TOKEN, i) for i in range(20)})
        many = project(**{'f%02d.md' % i: 'key %s %d\n' % (TOKEN, i) for i in range(21)})
        self.assertNotIn('hits by kind', scan(few)[1])
        self.assertIn('scan: hits by kind: ', scan(many)[1])
        files = {'a%02d.md' % i: 'key %s %d\n' % (TOKEN, i) if i % 7 == 0 else 'fine %d\n' % i for i in range(30)}
        whole = scan(project(**files))
        root = project(**files)
        real, calls = leaks.scan_text, []

        def stopping(*a, **k):
            calls.append(1)
            if len(calls) == 12:
                raise KeyboardInterrupt
            return real(*a, **k)

        with (
            mock.patch.object(leaks, 'scan_text', stopping),
            mock.patch.object(leaks.time, 'monotonic', itertools.count(0, 6).__next__),
        ):
            self.assertEqual(scan(root)[0], 1)  # stopped: exit 1
        resumed = scan(root, '--resume')
        self.assertEqual(resumed[0], whole[0])
        closing = lambda out: [x for x in out.splitlines() if x.startswith('scan: ') and 'file(s) with hits' in x]  # noqa: E731
        self.assertEqual(closing(resumed[1]), closing(whole[1]))


class ChooseSaysWhatItNeedsAndWhatToType(unittest.TestCase):
    def test_the_words_the_argument_and_the_refusal_are_the_codes(self):
        import inspect

        from onboarding import choose, firstrun

        said = ' '.join(sections()['choose'].split())
        self.assertEqual(choose.CONFIRM, 'this computer')
        self.assertIn(
            'the place is written `this-computer`, with a hyphen; the words you type back are `this computer`', said
        )
        self.assertIn('with a space', said)
        self.assertIn("run set-up and answer real, in the project's folder with `gh` signed in", said)
        self.assertIn('set-up and `choose` take either spelling', said)
        for taken in ('this computer', 'this-computer', ' THIS Computer ', 'This-Computer'):
            self.assertTrue(choose.typed(taken), taken)
        self.assertFalse(choose.typed('this computers'))
        self.assertIn('Run set-up and answer real (in the project', inspect.getsource(choose.run))
        self.assertIn("'gh', 'auth', 'status'", inspect.getsource(firstrun.github_problem))  # set-up needs gh signed in
        self.assertIn('a git remote named origin', inspect.getsource(firstrun))  # and proposes the repository from it
        self.assertIn('it needs `gh` signed in, and proposes the repository from the git remote named `origin`', said)

    def test_three_wrong_answers_in_setups_question_stop_setup(self):
        import inspect

        from onboarding import wizard

        said = ' '.join(sections()['choose'].split())
        self.assertIn(
            "in set-up's question wrong answers are asked again, and when its tries run out set-up stops, says it has "
            'no usable answer and writes nothing',
            said,
        )
        self.assertIn('no usable answer to', inspect.getsource(wizard))
        self.assertNotIn('count as pressing Enter', said)


class MapShowMatchReadsAPatternFromTheRoot(unittest.TestCase):
    def test_the_sentence_is_what_glob_match_does(self):
        from codemap import query

        said = ' '.join(sections()['map'].split())
        self.assertIn("a pattern is read from the project's root", said)
        path = 'superset/models/dashboard.py'.split('/')
        self.assertTrue(query.glob_match('superset/models/dash*', path))
        self.assertTrue(query.glob_match('**/dash*', path))
        self.assertTrue(query.glob_match('superset/models', path))  # a folder keeps everything under it
        self.assertFalse(query.glob_match('dash*', path))  # a bare name is a file at the top


class DemoWalksThreeProjects(unittest.TestCase):
    def test_the_page_names_the_walks_and_writes_no_step_count(self):
        import inspect
        import re
        import sys

        from maintainers import demo

        said = ' '.join(sections()['demo'].split())
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        try:
            titles = [t for t, _ in demo.walks()]
        finally:
            sys.path.remove(str(Path(__file__).resolve().parent))
        self.assertEqual(len(titles), 3)
        self.assertIn('Walks three projects', said)
        self.assertIn('a new one, a half-built one and a mature one with a JVM build', said)
        self.assertIn('step 1 of M', said)
        self.assertIn('It takes a few minutes', inspect.getsource(demo.run))
        self.assertIn('It takes a few minutes', said)
        self.assertIsNone(re.search(r'step \d+ of \d+', said), 'the step count is not written as a number')
        self.assertIn('the demo needs openssl', inspect.getsource(demo.run))
        self.assertIn('No `openssl`', said)
        self.assertIn('(its build tool is a stand-in, so no JVM is needed)', said)
        self.assertIn('stand-ins', (Path(__file__).parent / 'walk_jvm.py').read_text()[:600])


class DoctorSaysWhatAWrapperMounts(unittest.TestCase):
    def test_the_wrapper_line_the_replace_and_hook_notes_and_the_reason_for_mounting_only_the_work_folder(self):
        import subprocess

        from reporting import gitfolder

        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        mine = lambda wrapper: [x for x in gitfolder.notes(root, {'FACTORY_GRADE_WRAPPER': wrapper}) if 'WRAPPER' in x]  # noqa: E731
        self.assertEqual(mine(''), [])  # nothing is printed about the wrapper when it is not set
        self.assertTrue(mine('["docker", "run", "-v", "{work}:/w"]')[0].startswith('note    '))  # never "ok": text only
        for bad in (
            '["docker", "-v", "%s:/p", "{work}"]' % root,
            '["docker", "-v", "{work}/.git:/g"]',
            '["docker", "run", "--privileged"]',
        ):
            self.assertTrue(mine(bad)[0].startswith('PROBLEM '), bad)
        hooks = root / '.git' / 'hooks'
        (hooks / 'pre-commit').write_text('#!/bin/sh\n')
        (hooks / 'pre-commit').chmod(0o755)
        (said_hook,) = [x for x in gitfolder.notes(root, {}) if 'the hook pre-commit was not put there by the kit' in x]
        self.assertIn("the kit's agents do not run it, and it stays", said_hook)
        self.assertNotIn('rm ', said_hook)  # the owner is never told to remove a hook that only runs their own tests
        subprocess.run(['git', '-C', str(root), 'config', '--local', 'core.fsmonitor', 'x'], check=True)
        self.assertTrue(any('core.fsmonitor can run a program' in x for x in gitfolder.notes(root, {})))
        said = ' '.join(sections()['doctor'].split())
        for part in (
            'a replace ref, a hook the kit did not put there or a local git setting that can run a program '
            'or change what git reads',
            "a `note` that it reads the wrapper's text here and that the grading check has not yet been run through "
            'a real container tool, '
            'and a `PROBLEM` when that text shows a mount wider than `{work}`',
        ):
            self.assertIn(part, said)
        settings = ' '.join((Path(__file__).resolve().parent.parent / 'docs' / 'SETTINGS.md').read_text().split())
        reason = "the graded tree's `.git` is only a pointer into the project's shared git folder"
        self.assertIn('never the project folder or its `.git`: ' + reason, settings)

    def test_a_mount_of_the_project_named_through_a_link_is_wider_than_the_work_folder(self):
        """On a Mac a temporary folder is named /var/... and is a link to /private/var/...: a mount that names the
        project by the name it was given is the project all the same."""
        from reporting import gitfolder

        real = Path(tempfile.mkdtemp()).resolve()
        link = real.parent / (real.name + '-link')
        link.symlink_to(real)
        self.addCleanup(link.unlink)
        subprocess.run(['git', 'init', '-q', str(real)], check=True)
        wrapper = '["docker", "-v", "%s:/p", "{work}"]' % link
        notes = gitfolder.notes(link, {'FACTORY_GRADE_WRAPPER': wrapper})
        self.assertTrue(any(x.startswith('PROBLEM ') for x in notes), notes)

    def test_a_linked_worktrees_git_is_a_pointer_into_the_shared_git_folder(self):
        import subprocess

        root = Path(tempfile.mkdtemp())
        env = dict(
            os.environ,
            GIT_AUTHOR_NAME='a',
            GIT_AUTHOR_EMAIL='a@' + 'b.c',
            GIT_COMMITTER_NAME='a',
            GIT_COMMITTER_EMAIL='a@' + 'b.c',
        )
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'f').write_text('x')
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        subprocess.run(['git', '-C', str(root), 'commit', '-q', '-m', 'one'], check=True, env=env)
        work = Path(tempfile.mkdtemp()) / 'w'
        subprocess.run(['git', '-C', str(root), 'worktree', 'add', '-q', '--detach', str(work)], check=True)
        self.assertTrue((work / '.git').is_file())
        self.assertTrue(
            (work / '.git').read_text().startswith('gitdir: ' + os.path.realpath(root))
        )  # git says the real path


class InstallFormatsWhatItWrites(unittest.TestCase):
    def test_every_file_goes_through_the_formatter_and_a_skill_is_stamped_after_it_was_formatted(self):
        import inspect

        from onboarding import install

        source = inspect.getsource(install)
        self.assertIn("cfg.get('format_cmd')", source)
        self.assertIn('a skill is formatted first and stamped after', source)
        said = ' '.join(sections()['install'].split())
        self.assertIn(
            "goes through the project's formatter (`format_cmd`), a skill formatted first and stamped after", said
        )


class ExamplesAreReal(unittest.TestCase):
    """The commands that need no network are run in a scratch project; their output is the document's, line by line."""

    def setUp(self):
        self.cwd = Path(tempfile.mkdtemp())
        env = dict(
            os.environ,
            GIT_AUTHOR_NAME='k',
            GIT_AUTHOR_EMAIL='k@users.noreply.github.com',
            GIT_COMMITTER_NAME='k',
            GIT_COMMITTER_EMAIL='k@users.noreply.github.com',
        )
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(self.cwd)], check=True, env=env)
        (self.cwd / 'README.md').write_text('hi\n')
        (self.cwd / 'leak.md').write_text('see ' + '/Us' + 'ers/jane/x\n')
        (self.cwd / 'rows').mkdir()
        (self.cwd / 'rows' / 'a.md').write_text('id: R-1\ntitle: Greet\n')
        (self.cwd / 'rows' / 'b.md').write_text('id: R-2\ntitle: Farewell\n')
        self.patch = mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.cwd)})
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def shown(self, command):
        """The lines the document prints under `$ <command>`."""
        for block in re.findall(r'```\n(.*?)```', TEXT, re.S):
            lines = block.splitlines()
            if lines and lines[0] == '$ ' + command:
                return lines[1:]
        raise AssertionError('the document has no example for %s' % command)

    def real(self, command):
        out, err = io.StringIO(), io.StringIO()
        here = os.getcwd()
        os.chdir(str(self.cwd))
        try:
            with redirect_stdout(out), redirect_stderr(err):
                factory.main(command.split()[1:])
        finally:
            os.chdir(here)
        return (out.getvalue() + err.getvalue()).splitlines()

    def test_the_examples_that_run_offline_print_what_the_document_shows(self):
        for command in OFFLINE:
            self.assertEqual(self.real(command), self.shown(command), command)


if __name__ == '__main__':
    unittest.main()
