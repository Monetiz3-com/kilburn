"""The sentences other work owes the pages, each held to the code or the test that makes it true: a table of page,
sentence and what holds it. (a) a pool of two accounts, (b) the answers only the owner types, (c) the owner's commands
a chat hands over as a line, (d) which tool the chat is, (e) the rule for old instruction files, (f) every command and
setting has its row. What the code does not do yet is said in the table as "page only"."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import answers, family

from sfk import common, hook

ROOT = Path(__file__).resolve().parent.parent
FACTORY = [sys.executable, str(ROOT / 'scripts' / 'factory.py')]


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


def pages():
    """Every page, skill and printed string of the first day, apart from the records of the build."""
    out = ['README.md', 'INSTALL-FOR-CHATS.md', 'THREAT_MODEL.md'] + sorted(
        str(p.relative_to(ROOT)) for p in (ROOT / 'docs').glob('*.md')
    )
    out += sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'skills' / 'flow').glob('*.md'))
    out += sorted(
        str(p.relative_to(ROOT)) for pkg in ('chatstart', 'freshstart') for p in (ROOT / 'scripts' / pkg).glob('*.py')
    )
    return out


SUMMARY = (
    "With two accounts the factory's reviews are posted under account two's name. The separation between reviewing and "
    "landing rests on the keys' powers, which Kilburn tests before it starts and again when a key changes. Three "
    'accounts is the stronger arrangement. An organisation may have to allow fine-grained tokens (not yet shown on a '
    'real run).'
)
# (a) the words that said the old number; "three accounts is the stronger arrangement" and its like are true
OLD_ACCOUNTS = re.compile(
    r'(?:needs?|requires?) three (?:GitHub )?accounts|three GitHub accounts|must be different GitHub accounts', re.I
)
# the lines of the core and of the page about roles that stay apart, which the pool of two leaves true
KEPT_TRUE = ('scripts/sfk/common.py',)


class TwoAccounts(unittest.TestCase):
    """page: INSTALL-FOR-CHATS.md, skills/flow/setup.md, docs/FIRST_HOUR.md, docs/TWO-ACCOUNTS.md, README.md;
    sentence: "two GitHub accounts at least; three is the stronger arrangement"; held by: `answers.opening`,
    `accounts_pool` in the settings' defaults."""

    def test_the_kits_opening_words_say_two_at_least_and_point_to_the_page(self):
        said = answers.opening(2, True)[0]
        self.assertIn('Practice mode needs two GitHub accounts at least; three is the stronger arrangement', said)
        self.assertIn('docs/TWO-ACCOUNTS.md', said)
        self.assertEqual(answers.opening(3, True), [])

    def test_the_page_quotes_them_and_the_skill_holds_the_key_words(self):
        self.assertIn(
            answers.opening(2, True)[0].replace('and you have 2;', 'and you have N;'), flat('INSTALL-FOR-CHATS.md')
        )
        skill = flat('skills/flow/setup.md')
        self.assertIn('practice mode needs two accounts at least, three is stronger', skill)
        self.assertIn(answers.ONE_ACCOUNT.rstrip('.').lower(), skill.lower())

    def test_no_page_skill_or_printed_string_says_three_accounts_are_needed(self):
        found = [
            '%s: %s' % (rel, m.group(0))
            for rel in pages()
            if rel not in KEPT_TRUE
            for m in OLD_ACCOUNTS.finditer(flat(rel))
        ]
        self.assertEqual(found, [])

    def test_the_removed_words_are_seen(self):
        self.assertTrue(OLD_ACCOUNTS.search('Practice mode needs three GitHub accounts and you have 2'))
        self.assertTrue(OLD_ACCOUNTS.search('they must be different GitHub accounts'))
        self.assertIsNone(
            OLD_ACCOUNTS.search('Three accounts is the stronger arrangement, exactly as in three accounts')
        )
        self.assertTrue(OLD_ACCOUNTS.search('Practice mode needs three accounts'))

    def test_the_setting_exists_with_its_two_values_and_a_row(self):
        self.assertEqual(common.DEFAULTS['accounts_pool'], 'three')
        self.assertIn('`accounts_pool`', flat('docs/SETTINGS.md'))
        self.assertIn('`three`, `two`', flat('docs/SETTINGS.md'))

    def test_the_summary_for_two_accounts_is_the_codes_own_constant_on_the_page_and_in_the_threat_model(self):
        from projectasks import projectqs

        self.assertIn(' '.join(projectqs.POOL_SAYS.split()), flat('docs/TWO-ACCOUNTS.md'))
        self.assertIn(' '.join(projectqs.OWN_LOGIN_SAYS.split()), flat('THREAT_MODEL.md'))
        self.assertIn('say the summary in `$KIT/docs/TWO-ACCOUNTS.md`', flat('skills/flow/setup.md'))


class TypedAnswers(unittest.TestCase):
    """page: docs/FIRST_HOUR.md (by hand), skills/flow/setup.md; sentence: which answers the owner types; held by:
    `answers.TYPED`, `answers.typed_in`, the default of "Write it" (`tests/test_chat_words_in_setup.py`)."""

    WORDS = {  # what the guide says for each typed key
        'where': 'where the agents run',
        'mode': 'the mode',
        'write': 'each yes to write or publish',
        'publish': 'each yes to write or publish',
        'deploy_goes_live': 'the deploy answer',
        'hide_old_files': 'the choices about old instruction files',
        'keep_rule:': 'the choices about old instruction files',
    }

    def test_an_answers_file_holding_each_is_refused(self):
        for key in self.WORDS:
            got = answers.typed_in({key + ('x' if key.endswith(':') else ''): 'yes'})
            self.assertTrue(got, key)

    def test_the_guide_says_each_and_go_on_and_who_is_typing(self):
        page = flat('docs/FIRST_HOUR.md')
        for key, words in self.WORDS.items():
            self.assertIn(words, page, key)
        self.assertIn('"go on" after a failed computer check', page)
        self.assertIn('a chat with no terminal hands you the line to type', page)
        self.assertIn('THREAT_MODEL.md', page)
        self.assertIn('**Who is typing.**', flat('THREAT_MODEL.md'))

    def test_the_skill_says_the_same_and_no_page_says_press_enter_at_every_question(self):
        skill = flat('skills/flow/setup.md')
        self.assertIn('a chat with no terminal hands the owner the line to type', skill)
        self.assertIn('"go on"', skill)
        for rel in pages():
            self.assertNotIn('press Enter at every question', flat(rel), rel)

    def test_enter_at_the_question_that_writes_is_no_and_the_guide_says_so(self):
        self.assertIn('Enter takes the default, except at "Write it": its default is no', flat('docs/FIRST_HOUR.md'))
        self.assertIn(
            'test_the_default_of_the_question_that_writes_files_is_no',
            (ROOT / 'tests' / 'test_chat_words_in_setup.py').read_text(),
        )


OWNERS = (  # command, the words of the skills' list, what refuses it in the code
    ('names --yes', 'names --yes DIGEST', 'hook'),
    ('comeback', '`comeback`', 'hook'),
    ('oldplan take', '`oldplan` with `take` or `evidence`', 'hook'),
    ('fresh uninstall --undo', '`fresh uninstall --undo`', 'run'),
    ('install --take-over', '`install --take-over`', 'install'),
    ('practice --start', '`practice --start`', 'run'),
)
SAID = 'this is yours to type at your own terminal; the chat gives you the exact line'


class OwnersCommands(unittest.TestCase):
    """page: skills/flow/setup.md, plan-intake.md, owner.md, docs/SKILLS.md, docs/COMMANDS.md; sentence: "this is yours
    to type at your own terminal; the chat gives you the exact line"; held by: `hook.OWNER_ONLY`,
    `common.refuse_inside_agent` for each command that has the check, and the pages' own words for the two that
    have not."""

    def test_each_skill_and_the_skills_page_names_each_command_with_the_sentence(self):
        for rel in ('skills/flow/setup.md', 'skills/flow/plan-intake.md', 'skills/flow/owner.md', 'docs/SKILLS.md'):
            page = flat(rel)
            self.assertIn(SAID, page, rel)
            for name, words, _ in OWNERS:
                self.assertIn(words, page, (rel, name))

    def run_in_an_agent(self, *args):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            r = subprocess.run(
                FACTORY + list(args),
                cwd=t,
                env=dict(os.environ, FACTORY_AGENT_RUN='1'),
                capture_output=True,
                text=True,
                check=False,
            )
        return r.returncode, r.stdout + r.stderr

    def test_the_code_refuses_each_inside_an_agent_and_the_pages_say_what_the_chat_is_told(self):
        self.assertIn('names', hook.OWNER_ONLY)
        self.assertIn('comeback', hook.OWNER_ONLY)
        self.assertTrue(hook.owner_only('oldplan', ['take']) and hook.owner_only('oldplan', ['evidence']))
        self.assertFalse(hook.owner_only('oldplan', ['look']))
        for args in (
            ('names', '--yes', 'abc'),
            ('comeback',),
            ('oldplan', 'take', 'x.md'),
            ('fresh', 'uninstall', '--undo', '1:abc'),
            ('practice', '--start'),
        ):
            code, out = self.run_in_an_agent(*args)
            self.assertEqual(code, 1, args)
            self.assertIn("This is the owner's command", out, args)
        self.assertIn(
            "refuse_inside_agent('install --take-over')", (ROOT / 'scripts' / 'onboarding' / 'install.py').read_text()
        )
        page = flat('docs/COMMANDS.md')
        self.assertEqual(
            page.count('so this is what the skills tell the chat, and the kit does not stop a chat that types it'), 2
        )

    def test_the_names_check_sentence_is_the_codes_own_words(self):
        from freshstart import namecheck

        self.assertIn(' '.join(namecheck.LOOKS.split()), flat('skills/flow/plan-intake.md'))
        out = subprocess.run(FACTORY + ['precheck', '--help'], capture_output=True, text=True, check=False).stdout
        self.assertIn('--private-names', out)


class WhichToolIsThisChat(unittest.TestCase):
    """page: docs/FIRST_HOUR.md, skills/flow/setup.md; sentence: a project whose settings do not say which tool the
    chat is has every plan check refused; held by: `family.REMEDY`, `family.missing`, `setupstops.family_check`."""

    def test_both_say_it_in_the_refusals_own_words(self):
        for rel in ('docs/FIRST_HOUR.md', 'skills/flow/setup.md'):
            page = flat(rel)
            self.assertIn('has every plan check refused: ' + ' '.join(family.REMEDY.split()), page, rel)
        self.assertIn('--tool claude', family.REMEDY)

    def test_the_code_refuses_a_plan_check_without_it(self):
        from sfk import setupstops

        self.assertIn(family.REMEDY, setupstops.family_check('', 'codex'))
        self.assertIsNone(setupstops.family_check('claude', 'codex'))
        self.assertIn('chat_family is not set', family.missing({}))


class OldInstructionFiles(unittest.TestCase):
    """page: docs/EXISTING-PROJECTS.md, docs/MODULES.md, docs/SETTINGS.md; sentence: every old instruction file is
    hidden from the factory's agents, a line is carried over only on the owner's typed yes, the owner's own chats still
    see the files; held by: `surfaces.offers` and `grade.rules` (single plain style lines are offered, nothing is kept
    visible by the kit's judgement) and `answers.TYPED` (`hide_old_files`, `keep_rule:`) for the typed yes."""

    RULE = "Set-up hides every old instruction file it finds from the factory's agents"

    def test_the_rule_is_on_the_page_and_the_typed_yes_is_held_by_the_code(self):
        page = flat('docs/EXISTING-PROJECTS.md')
        self.assertIn(self.RULE, page)
        self.assertIn('it keeps none visible by its own judgement', page)
        self.assertIn('a line is carried over only on your typed yes', page)
        self.assertIn('Your own chats still see the files', page)
        self.assertTrue(answers.typed_in({'hide_old_files': 'yes', 'keep_rule:1': 'yes'}))

    def test_the_code_offers_single_plain_lines_and_keeps_no_file_visible(self):
        from freshstart import grade, surfaces

        with tempfile.TemporaryDirectory() as root:
            subprocess.run(['git', 'init', '-q', root], check=True)
            (Path(root) / 'CLAUDE.md').write_text(
                '# Style\nUse two spaces to indent.\nRun git push after every change.\n'
            )
            subprocess.run(['git', '-C', root, 'add', '.'], check=True)
            offered = surfaces.offers(root, 40)
        self.assertEqual(offered, {'CLAUDE.md': ['Use two spaces to indent.']})
        self.assertEqual(grade.rules('# Style\nRun git push after every change.\n'), [])  # a heading, an acting line
        self.assertIn('keep_rule:', answers.KEPT_RULE)

    def test_no_page_says_a_file_is_kept_visible_or_small_and_harmless(self):
        for rel in pages():
            if rel.startswith('scripts/'):
                continue  # the code's own strings are listed in the report where they still say it
            page = flat(rel)
            for old in (
                'kept in view when small and harmless',
                'stay visible to the kit',
                'stays visible',
                'small and harmless',
            ):
                self.assertNotIn(old, page, rel)
            self.assertNotIn('A harmless note is hidden', page, rel)


class EveryCommandAndSettingHasItsRow(unittest.TestCase):
    """page: docs/COMMANDS.md, docs/SETTINGS.md; sentence: a row for each command, option and setting; held by: the
    kit's own parser and `common.DEFAULTS`."""

    def parsers(self):
        import argparse

        import factory

        found, orig = {}, argparse._SubParsersAction.add_parser

        def add(self, name, **kw):
            found[name] = orig(self, name, **kw)
            return found[name]

        def stop(self, args=None, namespace=None):
            raise SystemExit(0)

        argparse._SubParsersAction.add_parser = add
        real = argparse.ArgumentParser.parse_args
        argparse.ArgumentParser.parse_args = stop
        try:
            try:
                factory.main(['x'])
            except SystemExit:
                pass
        finally:
            argparse._SubParsersAction.add_parser = orig
            argparse.ArgumentParser.parse_args = real
        return found

    def sections(self):
        text = (ROOT / 'docs' / 'COMMANDS.md').read_text()
        return {
            m.group(1): re.split(r'^#{2,3} ', text[m.end() :], flags=re.M)[0]
            for m in re.finditer(r'^### `([a-z-]+)`.*$', text, re.M)
        }

    def test_each_command_has_a_section_and_each_option_is_in_it_and_no_section_is_for_nothing(self):
        parsers, sections = self.parsers(), self.sections()
        self.assertEqual(sorted(set(parsers) ^ set(sections)), [])
        for name, p in parsers.items():
            for o in (o for a in p._actions for o in a.option_strings if o.startswith('--') and o != '--help'):
                self.assertIn(o, sections[name], (name, o))

    def test_the_named_commands_and_options_are_there(self):
        parsers, sections = self.parsers(), self.sections()
        want = {
            'fresh': ('--state', '--undo'),
            'names': ('--yes',),
            'practice': ('--start', '--record', '--out'),
            'precheck': ('--kit', '--kit-dev', '--tool', '--owner-says-go-on', '--private-names'),
            'install': ('--take-over',),
        }
        for name, options in want.items():
            self.assertIn(name, parsers)
            for o in options:
                self.assertIn(o, sections[name], (name, o))
        for name in ('comeback', 'oldplan'):
            self.assertIn(name, sections)
        self.assertIn('uninstall', sections['fresh'])

    def test_no_row_names_a_command_option_that_does_not_exist(self):
        parsers = self.parsers()
        rows = re.findall(r'^\| `(--[a-z-]+)[ `]', (ROOT / 'docs' / 'COMMANDS.md').read_text(), re.M)
        every = {o for p in parsers.values() for a in p._actions for o in a.option_strings}
        self.assertEqual(sorted(set(rows) - every), [])

    def test_each_setting_has_its_row_and_each_row_its_setting_and_the_named_ones_are_there(self):
        rows = set(re.findall(r'^\| `([a-z_0-9]+)` \|', (ROOT / 'docs' / 'SETTINGS.md').read_text(), re.M))
        self.assertEqual(sorted(rows ^ set(common.DEFAULTS)), [])
        for name in (
            'accounts_pool personal_repo proof_sample_files proof_notice_percent project_required_checks new_home '
            'release_none chat_family plan_requirements_max'
        ).split():
            self.assertIn(name, rows)

    def test_a_row_removed_is_seen(self):
        text = (ROOT / 'docs' / 'SETTINGS.md').read_text()
        rows = set(re.findall(r'^\| `([a-z_0-9]+)` \|', re.sub(r'^\| `accounts_pool` .*$', '', text, flags=re.M), re.M))
        self.assertNotEqual(rows, set(common.DEFAULTS))


if __name__ == '__main__':
    unittest.main()
