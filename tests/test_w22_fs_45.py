"""The documents of the first day: doctor says which kit this is (version, commit, a checksum of the core files); the
version is the same in the code, the package file, `--version` and the README; the FAQ's list of what a finished
set-up writes is the list set-up and the going-back command work from; the README links the first-day page; every
command and setting a page names exists and every command has its section; each thing only a real run shows is in the
real-run page."""

import glob
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_16 as going
from chatstart import kitid
from freshstart import outside, uninstall

from sfk import __version__
from sfk.common import DEFAULTS

ROOT = Path(__file__).resolve().parent.parent
FACTORY = [sys.executable, str(ROOT / 'scripts' / 'factory.py')]


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


def pages():
    return (
        [
            str(ROOT / n)
            for n in ('README.md', 'INSTALL-FOR-CHATS.md', 'THREAT_MODEL.md', 'CONTRIBUTING.md', 'SECURITY.md')
        ]
        + sorted(glob.glob(str(ROOT / 'docs' / '*.md')))
        + sorted(glob.glob(str(ROOT / 'skills' / 'flow' / '*.md')))
    )


def fake_kit(root, files=None):
    root = Path(root)
    for rel, body in (files or {'scripts/factory.py': b'a = 1\n', 'scripts/sfk/guard.py': b'refuse = True\n'}).items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(body)
    return root


def git_kit(root, commit=True):
    kit = fake_kit(root)
    for cmd in [['init', '-q'], ['add', '.']] + ([['commit', '-q', '-m', 'x']] if commit else []):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=noreply', *cmd], cwd=str(kit), check=True)
    return kit


class DoctorSaysWhichKit(unittest.TestCase):
    def test_the_line_has_the_version_the_commit_and_the_checksum_and_doctor_prints_it(self):
        lines = []
        with tempfile.TemporaryDirectory() as t:
            from chatstart import credwords

            credwords.records_gone({}, t, lines.append)  # the call doctor makes (`setup.doctor`)
        self.assertEqual(len(lines), 1)
        digest, n = kitid.checksum()
        self.assertTrue(lines[0].startswith('info    kit: Kilburn version %s, commit ' % __version__))
        self.assertIn('checksum of the %d kit files under scripts/ %s' % (n, digest), lines[0])
        self.assertIn('records_gone', ' '.join((ROOT / 'scripts' / 'onboarding' / 'setup.py').read_text().split()))

    def test_it_is_printed_when_there_are_no_settings_too_after_the_problem(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            r = subprocess.run(FACTORY + ['doctor'], cwd=t, capture_output=True, text=True, check=False)
        out = r.stdout.splitlines()
        self.assertEqual(r.returncode, 1)
        self.assertTrue(out[0].startswith('PROBLEM '))
        self.assertTrue(out[1].startswith('info    kit: Kilburn version '))

    def test_every_py_file_under_scripts_is_covered_at_any_depth_and_a_shadowing_file_too(self):
        with tempfile.TemporaryDirectory() as t:
            kit = fake_kit(t)
            before = kitid.checksum(kit)
            self.assertEqual(before[1], 2)
            (kit / 'scripts' / 'sfk' / 'guard.py').write_bytes(b'refuse = False\n')
            self.assertNotEqual(kitid.checksum(kit)[0], before[0])  # a changed file
            (kit / 'scripts' / 'sfk' / 'guard.py').write_bytes(b'refuse = True\n')
            self.assertEqual(kitid.checksum(kit), before)
            fake_kit(t, {'scripts/a/b/c/deep.py': b'x = 1\n'})
            self.assertNotEqual(kitid.checksum(kit)[0], before[0])  # a file added at depth
            (kit / 'scripts' / 'a' / 'b' / 'c' / 'deep.py').unlink()
            fake_kit(t, {'scripts/json.py': b'x = 1\n'})
            self.assertNotEqual(kitid.checksum(kit)[0], before[0])  # a file that shadows a standard module
            (kit / 'scripts' / 'json.py').unlink()
            self.assertEqual(kitid.checksum(kit), before)

    def test_a_rename_that_keeps_the_bytes_changes_the_checksum(self):
        with tempfile.TemporaryDirectory() as t:
            kit = fake_kit(t)
            before = kitid.checksum(kit)
            (kit / 'scripts' / 'sfk' / 'guard.py').rename(kit / 'scripts' / 'sfk' / 'other.py')
            self.assertNotEqual(kitid.checksum(kit)[0], before[0])  # the names are in it, not only the bytes
            self.assertEqual(kitid.checksum(kit)[1], before[1])

    def test_line_endings_and_modes_do_not_change_it_and_what_is_outside_scripts_is_not_covered(self):
        with tempfile.TemporaryDirectory() as t:
            kit = fake_kit(t)
            before = kitid.checksum(kit)
            (kit / 'scripts' / 'factory.py').write_bytes(b'a = 1\r\n')
            self.assertEqual(kitid.checksum(kit), before)  # CRLF
            (kit / 'scripts' / 'factory.py').chmod(0o755)
            self.assertEqual(kitid.checksum(kit), before)  # a mode
            fake_kit(t, {'skills/x.md': b'text', 'tests/test_x.py': b'x = 1\n', 'scripts/notes.txt': b'x'})
            self.assertEqual(kitid.checksum(kit), before)  # skills, tests and non-.py files are not read

    def test_the_commit_is_said_only_as_far_as_it_is_true(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIn('not a git folder', kitid.commit(fake_kit(t)))
        with tempfile.TemporaryDirectory() as t:
            kit = git_kit(t, commit=False)
            self.assertIn('git has no commit here', kitid.commit(kit))
            self.assertNotIn('HEAD', kitid.line(kit))
        with tempfile.TemporaryDirectory() as t:
            kit = git_kit(t)
            clean = kitid.commit(kit)
            self.assertRegex(clean, r'^[0-9a-f]{12}$')
            (kit / 'scripts' / 'sfk' / 'guard.py').write_bytes(b'refuse = False\n')
            self.assertEqual(kitid.commit(kit), clean + ' with local changes')

    def test_the_publishing_page_says_where_the_value_goes_and_what_is_covered_and_not(self):
        page = flat('docs/PUBLISHING.md')
        self.assertTrue(kitid.line().startswith('info    kit:'))
        self.assertIn('Write that line in the release notes', page)
        self.assertIn('does not stop a forger', page)
        for said in (
            'every `.py` file under `scripts/`',
            'skills, pages, templates, tests',
            'compiled files are not read',
        ):
            self.assertIn(said, page)

    def test_the_removed_checksum_line_is_seen(self):
        self.assertNotIn('checksum', flat('docs/PUBLISHING.md').replace('checksum', ''))


class DoctorsWordsAboutCredentials(unittest.TestCase):
    """docs/COMMANDS.md says each cause of a token that does not work in the words `credwords.cause` prints."""

    CASES = (
        ('saml enforcement', 'has not been authorised for single sign-on'),
        ('forbids access via a fine-grained personal access token', "is waiting for an organisation's approval"),
        ('Bad credentials', 'was not accepted'),
        ('Resource not accessible by personal access token', 'is missing a permission'),
        ('Not Found', 'sees no such repository'),
    )

    def test_each_cause_is_said_by_the_code_and_named_on_the_page(self):
        from chatstart import credwords

        page = flat('docs/COMMANDS.md')
        for raw, words in self.CASES:
            what = 'read the repository' if raw == 'Not Found' else 'log in'
            self.assertIn(words, credwords.cause('builder', 'FACTORY_BUILDER_TOKEN', raw, what), raw)
            self.assertIn(words, page)
        self.assertIn('The records folder is missing', page)

    def test_a_cause_removed_from_the_page_is_seen(self):
        self.assertNotIn('sees no such repository', flat('docs/COMMANDS.md').replace('sees no such repository', ''))


class PracticeAndSetUpWordsAreTheCodesConstants(unittest.TestCase):
    def test_the_practice_page_says_the_typed_words_the_code_asks_for(self):
        from freshstart import deploysigns

        self.assertIn(deploysigns.TYPED, flat('docs/PRACTICE.md'))
        self.assertNotIn(deploysigns.TYPED, flat('docs/PRACTICE.md').replace(deploysigns.TYPED, ''))


class TheLookWithNoTerminal(unittest.TestCase):
    """The first-day page and the set-up skill give the look with an answers file, because a chat has no terminal."""

    def test_the_pages_exact_line_run_with_no_terminal_gives_the_what_i_found_list(self):
        line = re.search(r'`factory (fresh --look --answers FILE)`', flat('docs/FIRST-DAY.md'))
        self.assertTrue(line)
        self.assertIn('factory fresh --look --answers FILE', flat('skills/flow/setup.md'))
        self.assertIn('`new_repo`', flat('docs/FIRST-DAY.md'))
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            subprocess.run(['git', 'init', '-q', t], check=True)
            (root / 'a.py').write_text('print(1)\n')
            subprocess.run(['git', '-C', t, 'add', '.'], check=True)
            subprocess.run(
                ['git', '-C', t, '-c', 'user.name=t', '-c', 'user.email=noreply', 'commit', '-q', '-m', 'x'],
                check=True,
            )
            (root / 'answers.json').write_text('{"new_repo": "no"}')
            argv = line[1].replace('FILE', str(root / 'answers.json')).split()
            r = subprocess.run(
                FACTORY + argv, cwd=t, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
            )
            self.assertIn('What I found', r.stdout)
            self.assertEqual(
                sorted(p.name for p in root.iterdir()), ['.git', 'a.py', 'answers.json']
            )  # it wrote nothing

    def test_without_the_file_it_stops_at_its_first_question(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            r = subprocess.run(
                FACTORY + ['fresh', '--look'],
                cwd=t,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertIn('input ended before', r.stdout + r.stderr)
        self.assertIn('the look asks its question at a terminal and a chat has none', flat('docs/FIRST-DAY.md'))


class TheNewestWordsAreTheCodesConstants(unittest.TestCase):
    """The first-day page and the commands page say what the code says: the constants are read from the code."""

    def test_the_first_day_page_holds_the_sentences_of_the_look_the_address_the_refusal_and_the_read_failure(self):
        from freshstart import chatside, repo, runsigns

        page = flat('docs/FIRST-DAY.md')
        self.assertIn(chatside.NOT_GITHUB.split('.')[0] + '.', page)
        self.assertIn(' '.join(repo.READ_FAILED.split()), page)
        self.assertIn(
            runsigns.WAY_OUT[2:].replace('the settings (deploy_files_ok)', 'the settings (`deploy_files_ok`)'), page
        )
        self.assertIn('no hosted workflow comes along', page)
        self.assertIn('deploy_files_ok', DEFAULTS)

    def test_the_look_says_it_in_the_code_when_no_workflow_is_kept(self):
        self.assertIn(
            'no hosted workflow comes along; an engineer adds what the new home needs',
            (ROOT / 'scripts' / 'freshstart' / 'looking.py').read_text(),
        )

    def test_the_commands_page_says_what_the_plan_check_says_of_a_line_it_does_not_read(self):
        from freshstart import planmeaning

        planmeaning.UNREAD.append('x')
        said = planmeaning.drain()
        self.assertEqual(said, ['I do not read this language: a person reads this line'])
        self.assertIn('is never counted as traced', flat('docs/COMMANDS.md'))
        self.assertIn('What this check reads is English', flat('docs/COMMANDS.md'))

    def test_the_two_accounts_page_has_the_sentence_that_names_the_way_out(self):
        from projectasks import projectqs

        self.assertIn(' '.join(projectqs.POOL_SAYS.split()), flat('docs/TWO-ACCOUNTS.md'))


class TheOtherNewWords(unittest.TestCase):
    def test_a_wrong_key_in_the_looks_answers_file_stops_it_and_says_which(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            (Path(t) / 'answers.json').write_text('{"new_repoo": "no"}')
            r = subprocess.run(
                FACTORY + ['fresh', '--look', '--answers', str(Path(t) / 'answers.json')],
                cwd=t,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('the answers file holds a key I do not know: new_repoo', r.stdout + r.stderr)
        self.assertNotIn('What I found', r.stdout)

    def test_the_install_page_says_what_the_map_line_says_on_another_clone(self):
        from onboarding import install

        page = flat('docs/INSTALL.md')
        self.assertEqual(install.KIT_FILE, '.factory/kit')
        self.assertIn('.factory/kit', page)
        self.assertIn(
            'On another clone the file is missing and the line says to run `factory install --tool NAME`', page
        )
        self.assertIn(
            'run factory install --tool NAME in this folder first', (ROOT / 'scripts/onboarding/install.py').read_text()
        )

    def test_the_plan_checks_line_limit_and_its_sentence_are_the_codes(self):
        from freshstart import planmeaning

        from sfk import plan

        said = plan.unseen('x' * (planmeaning.MOST_LINE + 1))
        self.assertEqual(said, 'is too long to be read: cut it into shorter lines')
        self.assertIn(said, flat('docs/COMMANDS.md'))
        self.assertEqual(plan.unseen('x' * planmeaning.MOST_LINE) == said, False)

    def test_the_typed_understood_words_and_the_cloud_pointer_are_on_the_first_day_page(self):
        from chatstart import answers, warning

        page = flat('docs/FIRST-DAY.md')
        self.assertIn(warning.UNDERSTOOD, page)
        self.assertIn('understood', answers.TYPED)
        self.assertIn('(INFRA.md#what-an-agent-may-run-of-the-cloud-and-cluster-programs)', page)
        self.assertIn(
            '## What an agent may run of the cloud and cluster programs', (ROOT / 'docs' / 'INFRA.md').read_text()
        )


class OneVersionAndOneName(unittest.TestCase):
    def test_the_code_the_package_file_the_flag_and_the_readme_agree(self):
        pyproject = re.search(r'(?m)^version = "([^"]+)"', (ROOT / 'pyproject.toml').read_text())[1]
        shown = subprocess.run(FACTORY + ['--version'], capture_output=True, text=True, check=False)
        self.assertEqual(pyproject, __version__)
        self.assertIn(__version__, shown.stdout + shown.stderr)
        self.assertIn('Version %s.' % __version__, flat('README.md'))

    def test_the_publishing_page_names_the_version_files_and_the_name(self):
        page = flat('docs/PUBLISHING.md')
        self.assertIn('`pyproject.toml` and `scripts/sfk/__init__.py`', page)
        self.assertIn('The name, the version and the checksum.', page)


class TheFaqListIsTheListsTheKitWorksFrom(unittest.TestCase):
    """What a finished set-up writes: each kind the going-back command lists, and each place set-up names before it
    writes, is in the FAQ's list, and each line of the FAQ's list is a kind one of them has."""

    KINDS = (  # (a test on an item of `uninstall.listing`, the FAQ's words for it)
        (lambda i: i.what == '.factory/config.json', '`.factory/config.json`'),
        (lambda i: '.github/ISSUE_TEMPLATE' in i.what, '`.github/ISSUE_TEMPLATE`'),
        (
            lambda i: i.what.startswith('docs/plan') or i.what.startswith('docs/program'),
            '`docs/plan` and `docs/program`',
        ),
        (lambda i: i.what == '.factory/lessons.md', '`.factory/lessons.md`'),
        (lambda i: i.what == '.factory/kit', '`.factory/kit`'),
        (lambda i: '.factory/work/handover' in i.what, '`.factory/work/handover`'),
        (
            lambda i: i.what.startswith(('.factory/packs/project', 'the rules you said yes to')),
            '`.factory/packs/project`',
        ),
        (lambda i: i.what == '.factory/local-leak-terms.txt', '`.factory/local-leak-terms.txt`'),
        (lambda i: i.what == '.gitignore', 'your `.gitignore`'),
        (lambda i: i.what.startswith('.git/info/exclude'), '`.git/info/exclude`'),
        (lambda i: i.what.startswith('your records of what you approved'), 'a records folder beside the project'),
        (lambda i: i.what == '.factory/', 'the `.factory` folder itself'),
        (lambda i: i.what.startswith('the open cards'), 'the open cards and the task branches'),
        (lambda i: i.what.startswith('the task branches'), 'the open cards and the task branches'),
        (lambda i: i.what.startswith('GitHub was not looked at'), 'GitHub was not looked at'),
        (lambda i: i.what.startswith(("the kit's own working files", 'the work areas with')), '`.factory/work`'),
        (lambda i: i.what.startswith('the notes a push left'), '`.factory/state`'),
        (lambda i: i.what.startswith('folders left empty'), 'the `.factory` folder itself'),
        (lambda i: i.look == 'kept', 'Where the kit kept no record'),
        (lambda i: 'factory-flow-' in i.what, '`factory-flow-`'),
        (lambda i: i.where == 'github' and 'page issue' in i.what, 'pinned page issue'),
        (lambda i: i.where == 'github' and i.what.startswith('the label'), 'the labels'),
        (lambda i: i.where == 'github' and i.what.startswith('the protection'), 'the protection of `main`'),
        (lambda i: i.where == 'github' and i.what.startswith('the ref'), 'two refs the kit keeps'),
    )

    def faq(self):
        text = (ROOT / 'docs' / 'FAQ.md').read_text()
        return ' '.join(text.split('## What does a finished set-up write?')[1].split('\n## ')[0].split())

    @staticmethod
    def walk(case):
        """The listing after set-up has also written what the owner said yes to: one rule and one private name, by the
        functions set-up writes them with."""
        from chatstart import names
        from freshstart import grade

        for path, text, _ in grade.files(case.root, {'CLAUDE.md': ['Use two spaces to indent.']}):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        names.store(case.root, ['Zorblat Industries'])
        return uninstall.listing(case.root, case.cfg, case.home, None)

    def test_the_going_back_list_loses_nothing_set_up_wrote(self):
        class Case(unittest.TestCase):
            setUp = going.Going.setUp
            tree = going.Going.tree

            def runTest(self):
                pass

        case = Case()
        case.setUp()
        items = self.walk(case)
        seen = lambda one: [i.what + ' ' + i.undo for i in one if i.what != '.factory/']  # noqa: E731
        written = [w for w in case.written if not w.startswith('.git/')]
        written += ['.factory/packs/project/pack.json', '.factory/local-leak-terms.txt']
        lost = [w for w in written if not any(w in x for x in seen(items))]
        self.assertEqual(lost, [])
        for gone in ('.factory/packs/project/pack.json', '.factory/config.json'):  # one item each: take it out, see it
            left = seen([i for i in items if i.what != gone])
            self.assertTrue([w for w in written if not any(w in x for x in left)], 'removing %s is not seen' % gone)

    def test_every_item_the_going_back_command_lists_is_a_kind_the_faq_names(self):
        class Case(unittest.TestCase):
            setUp = going.Going.setUp
            tree = going.Going.tree

            def runTest(self):
                pass

        case = Case()
        case.setUp()
        items = self.walk(case)
        faq = self.faq()
        self.assertTrue(items)
        for item in items:
            kind = [words for test, words in self.KINDS if test(item)]
            self.assertTrue(kind, 'the FAQ has no kind for %s %s' % (item.where, item.what))
            self.assertIn(kind[0], faq)
        for _, words in self.KINDS:
            self.assertIn(words, faq)

    def test_the_places_set_up_names_before_it_writes_are_in_the_faq(self):
        with tempfile.TemporaryDirectory() as t:
            lines = ' '.join(outside.lines_beside(Path(t) / 'project', {'approval_store': '../approvals'}))
            sets = ' '.join(outside.touch_lines(Path(t) / 'project', [], {}))
        faq = self.faq()
        self.assertIn('records folder', lines)
        self.assertIn('records folder', faq)
        self.assertIn('configuration folder', lines)
        self.assertIn('your key to approve and the address of the project you confirmed', faq)
        self.assertIn('.factory/local-leak-terms.txt', sets)  # set-up names the private names' list before it writes
        for place in ('.git/info/exclude', '.git/kit-setup-digest'):
            self.assertIn(place, sets)
            self.assertIn('`%s`' % place, faq)

    def test_the_faq_does_not_promise_a_full_undo(self):
        text = flat('docs/FAQ.md')
        self.assertIn('the list is not a full undo', text)
        self.assertNotIn('There is no uninstall command', text)


class EveryCommandAndSettingNamedExists(unittest.TestCase):
    NOT_COMMANDS = {'COMMAND'}  # `factory COMMAND` is the short form the pages explain
    SETTING_FORMS = re.compile(
        r'(?:\bsettings?|\bthe setting)\s+`([a-z][a-z0-9_]*)`|`([a-z][a-z0-9_]*)`\s+setting\b'
        r'|[Tt]he `([a-z][a-z0-9_]*)` key\b|[Tt]he key `([a-z][a-z0-9_]*)`|[Aa]dd `([a-z][a-z0-9_]*)` to your settings'
        r'|`([a-z][a-z0-9]*(?:_[a-z0-9]+)*): (?:true|false|two|three|none|runner|machine|"[^"]*"|\d+)`'
    )
    NOT_SETTINGS = {'wave_sizes', 'runtime'}  # a typo the faults page shows; a sub-key of `sandbox`

    def parsers(self):
        import argparse

        import factory

        found, orig = {}, argparse._SubParsersAction.add_parser

        def add(self, name, **kw):
            found[name] = orig(self, name, **kw)
            return found[name]

        def stop(self, args=None, namespace=None):
            raise SystemExit(0)

        real = argparse.ArgumentParser.parse_args
        argparse._SubParsersAction.add_parser, argparse.ArgumentParser.parse_args = add, stop
        try:
            try:
                factory.main(['x'])
            except SystemExit:
                pass
        finally:
            argparse._SubParsersAction.add_parser, argparse.ArgumentParser.parse_args = orig, real
        return found

    def commands(self):
        return set(self.parsers())

    @staticmethod
    def flags(parser):
        import argparse

        out = set()
        for a in parser._actions:
            out |= set(a.option_strings)
            if isinstance(a, argparse._SubParsersAction):
                for sub in a.choices.values():
                    out |= EveryCommandAndSettingNamedExists.flags(sub)
        return out

    SHOWN = re.compile(r'(?:python3 \S*scripts/)?factory(?:\.py)? ([a-z][a-z-]*)((?: [^\s`]+)*)')
    OWN_PARSER = {'map'}  # its flags are read by the code map's own parser, not the kit's

    def shown_commands(self, text):
        """(command, the rest of the line): each `factory ...` in a code span and each in a fenced block."""
        out, fenced = [], False
        for line in text.splitlines():
            if line.strip().startswith('```'):
                fenced = not fenced
            elif fenced and (m := self.SHOWN.match(line.strip().lstrip('$ ').strip())):
                out.append((m[1], m[2]))
        out += [(m[1], m[2]) for m in re.finditer('`' + self.SHOWN.pattern + '`?', text)]
        return out

    def test_every_command_and_flag_a_page_shows_exists_in_a_span_and_in_a_fence(self):
        parsers = self.parsers()
        bad = []
        for p in pages():
            for name, rest in self.shown_commands(Path(p).read_text()):
                if name in self.NOT_COMMANDS:
                    continue
                if name not in parsers:
                    bad.append('%s: factory %s' % (Path(p).name, name))
                    continue
                known = self.flags(parsers[name]) | {'--help', '--version'}
                bad += [
                    '%s: factory %s %s' % (Path(p).name, name, f)
                    for f in re.findall(r'(?<![\w-])(--[a-z][a-z-]*)', rest)
                    if f not in known and name not in self.OWN_PARSER
                ]
        self.assertEqual(sorted(set(bad)), [])

    def test_an_invented_flag_and_a_command_in_a_fence_are_seen(self):
        parsers = self.parsers()
        got = self.shown_commands('```bash\nfactory doctor --nonesuch\n```\n')
        self.assertEqual(got[0][0], 'doctor')
        self.assertNotIn('--nonesuch', self.flags(parsers['doctor']))
        self.assertIn('--nonesuch', re.findall(r'(--[a-z][a-z-]*)', got[0][1]))

    def test_every_command_in_the_code_has_its_section_in_the_commands_page(self):
        sections = set(re.findall(r'^### `([a-z-]+)`', (ROOT / 'docs' / 'COMMANDS.md').read_text(), re.M))
        self.assertEqual(sorted(self.commands() - sections), [])

    def test_every_setting_a_page_names_exists_and_has_its_row(self):
        pat = self.SETTING_FORMS
        bad = [
            '%s: %s' % (Path(p).name, n)
            for p in pages()
            for m in pat.finditer(Path(p).read_text())
            for n in [next(g for g in m.groups() if g)]
            if n not in DEFAULTS and n not in self.NOT_SETTINGS
        ]
        self.assertEqual(sorted(set(bad)), [])
        rows = set(re.findall(r'^\| `([a-z_0-9]+)` \|', (ROOT / 'docs' / 'SETTINGS.md').read_text(), re.M))
        self.assertEqual(sorted(set(DEFAULTS) - rows), [])

    def test_each_form_of_naming_a_setting_is_read(self):
        pat = self.SETTING_FORMS
        for said in (
            'the `nonesuch` key',
            'The `nonesuch` key',
            'the key `nonesuch`',
            'Add `nonesuch` to your settings',
            'the setting `nonesuch`',
        ):
            found = [next(g for g in m.groups() if g) for m in pat.finditer(said)]
            self.assertEqual(found, ['nonesuch'], said)

    def test_a_setting_row_removed_from_the_page_fails(self):
        text = (ROOT / 'docs' / 'SETTINGS.md').read_text()
        rows = set(re.findall(r'^\| `([a-z_0-9]+)` \|', re.sub(r'^\| `chat_family` .*$', '', text, flags=re.M), re.M))
        self.assertNotEqual(sorted(set(DEFAULTS) - rows), [])

    def test_an_invented_command_is_seen(self):
        self.assertNotIn('nonesuch', self.commands())


class TheFirstDayPageAndTheRealRunList(unittest.TestCase):
    def test_the_readme_count_of_real_run_items_is_the_pages_numbered_items(self):
        items = re.findall(r'(?m)^(\d+)\. \*\*', (ROOT / 'docs' / 'REAL-RUN.md').read_text())
        self.assertEqual([int(x) for x in items], list(range(1, len(items) + 1)))
        self.assertIn('lists the %d things' % len(items), flat('README.md'))

    def test_the_readme_links_the_first_day_page(self):
        self.assertIn('(docs/FIRST-DAY.md)', flat('README.md'))

    REAL_RUN = (  # what only a real run shows, one phrase each, from the plan's list: each is in the page
        'CLAUDE_CONFIG_DIR',
        'keychain',
        'whether either tool searches the parent folders',
        'status command shows of the account',
        'writes its sessions into the folder its variable names',
        'sandbox setting',
        'always allow',
        'instruction files, hooks and allow rules',
        'shadow',
        'truthfully',
        'a very large one',
        'one account and with all the accounts',
        'under WSL',
        'bring back hidden old instruction files',
        'three consequences',
        "a fork's address",
    )

    def test_each_real_run_sentence_is_in_the_page(self):
        text = flat('docs/REAL-RUN.md').lower()
        missing = [p for p in self.REAL_RUN if p.lower() not in text]
        self.assertEqual(missing, [])

    def test_a_removed_item_is_seen(self):
        text = flat('docs/REAL-RUN.md').lower().replace('whether either tool searches the parent folders', '')
        self.assertNotIn('whether either tool searches the parent folders', text)


if __name__ == '__main__':
    unittest.main()
