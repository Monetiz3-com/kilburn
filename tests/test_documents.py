"""R1 and T33: a stranger can read it, install it and trust it. The documents agree with the code: every command they
show exists and parses, the size figures are real, the tree names no person, company, account, computer or address, and
the real-run page is the one list of what only a real run can show."""

import os
import re
import subprocess
import unittest
from datetime import datetime, timezone
from pathlib import Path

import released

import fake  # noqa: F401  (puts scripts/ on the import path)
from sfk import leaks

from test_skills import parse

ROOT = Path(__file__).resolve().parent.parent
DOCS = [
    'README.md',
    'CONTRIBUTING.md',
    'SECURITY.md',
    'CODE_OF_CONDUCT.md',
    'THREAT_MODEL.md',
    'examples/hello/README.md',
]
DOCS += sorted(
    str(p.relative_to(ROOT)) for p in (ROOT / 'docs').glob('*.md')
)  # docs/history and docs/program are records
KIT_FOLDER = r'(?:kilburn|software-factory-kit)'  # the clone folder: what the pages say now, and what they said before
CMD = re.compile(
    r'(?:python3 (?:\$KIT/|/path/to/' + KIT_FOLDER + r'/)?scripts/factory\.py|\bfactory) ([a-z][a-z-]*[^`\n]*)'
)


def tracked():
    out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / x for x in out.split('\0') if x and (ROOT / x).is_file()]


def shown_commands(text):
    """Every factory command a document shows: lines of fenced blocks and inline code, with the placeholders a reader
    would replace (`$KIT`, an address, a number) left as they are."""
    found = []
    fenced = False
    prompted = False  # a line after a `$ command` line of a block is that command's output, not another command
    for line in text.splitlines():
        if line.strip().startswith('```'):
            fenced = not fenced
            prompted = False
            continue
        if fenced and line.strip().startswith('$ '):
            prompted = True
        elif fenced and prompted:
            continue
        spans = [line.strip()] if fenced else re.findall(r'`([^`]+)`', line)
        for span in spans:
            m = CMD.match(span.strip().lstrip('$ '))
            if m:
                found.append('factory ' + m.group(1).strip())
    return found


class Commands(unittest.TestCase):
    def test_every_command_the_documents_show_exists_and_parses(self):
        bad = []
        for rel in DOCS:
            for cmd in shown_commands((ROOT / rel).read_text()):
                cmd = re.sub(r'\s+[A-Z_]{2,}=\S+', '', cmd)
                cmd = cmd.split(' | ')[0].split(' && ')[0].split(' > ')[0]
                if re.search(r'<[^>]+>|\.\.\.|\[', cmd):  # a placeholder or an optional part: not a literal command
                    continue
                try:
                    parse(cmd)
                except AssertionError as e:
                    bad.append('%s: %s' % (rel, str(e)[:120]))
        self.assertEqual(bad, [])

    def test_the_command_finder_sees_commands_in_blocks_and_in_inline_code(self):
        text = 'Run `factory doctor` now.\n\n```bash\npython3 $KIT/scripts/factory.py setup\n```\n'
        self.assertEqual(shown_commands(text), ['factory doctor', 'factory setup'])

    def test_the_output_under_a_prompt_line_is_not_a_command(self):
        text = '```\n$ factory page\nfactory page written to #7\n```\n'
        self.assertEqual(shown_commands(text), ['factory page'])


CURRENT = (
    DOCS
    + sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'skills' / 'flow').glob('*.md'))
    + [
        'docs/program/PRD.md',
        'docs/program/STRESS-TEST.md',
    ]
)


def without_code_blocks(text):
    return re.sub(r'(?ms)^```.*?^```', '', text)


def anchors(text):
    """The anchors GitHub gives a Markdown page: each heading lowercased, with punctuation dropped and spaces turned to
    hyphens, a repeat taking -1, -2 and so on; plus any `<a id>` or `<a name>`. Headings in fenced code do not count."""
    text, seen, out = without_code_blocks(text), {}, set()
    for heading in re.findall(r'(?m)^#{1,6}\s+(.+?)\s*#*\s*$', text):
        s = re.sub(r'[^\w\- ]', '', re.sub(r'<[^>]+>', '', heading).strip().lower()).replace(' ', '-')
        n = seen.get(s, 0)
        seen[s] = n + 1
        out.add(s if n == 0 else '%s-%d' % (s, n))
    return out | set(re.findall(r'<a\s+(?:id|name)="([^"]+)"', text))


def links_to_headings(text):
    """[(relative target, heading)] for every link in the text to a heading of a page in the tree or of itself."""
    found = re.findall(r'\]\(([^)#\s]*)#([^)\s]+)\)', without_code_blocks(text))
    return [(t, f) for t, f in found if not t.startswith(('http', 'mailto:'))]


class ThePublicAddressPlaceholder(unittest.TestCase):
    def test_the_only_tracked_lines_holding_a_placeholder_are_the_clone_lines_the_constants_and_the_owners_sentence(
        self,
    ):
        marks = released.MARKS
        mark = marks[0]
        texts = {}
        for path in tracked():
            try:
                texts[str(path.relative_to(ROOT))] = path.read_text()
            except (UnicodeDecodeError, OSError):
                continue
        found = released.holding(texts)
        if released.is_released(found):  # the public tree: the fill step took every placeholder out
            self.assertEqual(found, {})
            return
        # the README, the quick start, the first-hour guide and the page for chats hold one clone line each; the page
        # for
        # chats also holds the owner's sentence, and the README holds
        # the sentence; the publishing guide holds the two constants: its fill step replaces each, and the publish
        # check refuses a snapshot that still holds one
        pages = ['INSTALL-FOR-CHATS.md', 'README.md', 'docs/FIRST_HOUR.md', 'docs/PUBLISHING.md', 'docs/QUICKSTART.md']
        self.assertEqual(sorted(found), pages, found)
        sentence = 'Install Kilburn: read %s/<commit>/INSTALL-FOR-CHATS.md and follow it' % marks[1]
        for where, lines in found.items():
            clones = [x for x in lines if x.startswith('git clone %s ' % mark)]
            self.assertEqual(
                len(clones), 0 if where in ('docs/PUBLISHING.md', 'INSTALL-FOR-CHATS.md') else 1, (where, lines)
            )
            others = [x for x in lines if x not in clones]
            if where == 'docs/PUBLISHING.md':
                want = ['KIT-ADDRESS: ' + mark, 'KIT-SENTENCE: ' + sentence]
                self.assertEqual(others, want, (where, lines))
            elif where == 'INSTALL-FOR-CHATS.md':
                self.assertEqual(others, [sentence], others)
            elif where == 'README.md':
                self.assertEqual(len(others), 1, (where, lines))
                self.assertIn('`%s`' % sentence, others[0])
            else:
                self.assertEqual(others, [], (where, lines))


class ThePublicAddressPlaceholderInEachState(unittest.TestCase):
    def test_a_placeholder_left_in_a_released_tree_is_seen_and_a_filled_one_is_not(self):
        mark = released.MARKS[0]
        self.assertFalse(released.is_released(released.holding({'README.md': 'git clone %s kilburn' % mark})))
        self.assertTrue(released.is_released(released.holding({'README.md': 'git clone https://example.org/a.git k'})))


class WhatTheDocumentsPointTo(unittest.TestCase):
    """The documents of the owner's first hour: a link, a file the text names and a setting it names must all exist."""

    def test_every_relative_link_resolves(self):
        bad = []
        for rel in CURRENT:
            text = (ROOT / rel).read_text()
            for target in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)', text):
                if not target.startswith(('http', 'mailto:')) and not (ROOT / rel).parent.joinpath(target).exists():
                    bad.append('%s links to %s' % (rel, target))
        self.assertEqual(bad, [])

    def test_every_link_to_a_heading_finds_that_heading(self):
        # the test above checks only the file; a link to a heading that is gone still opens the page, at its top
        bad = []
        for rel in CURRENT:
            for target, frag in links_to_headings((ROOT / rel).read_text()):
                page = (ROOT / rel).parent.joinpath(target) if target else ROOT / rel
                if page.suffix == '.md' and page.is_file() and frag not in anchors(page.read_text()):
                    bad.append('%s links to %s#%s' % (rel, target, frag))
        self.assertEqual(bad, [])

    def test_the_heading_finder_names_headings_as_github_does_and_sees_a_missing_one(self):
        text = '# How it works\n\n## `map_task_lines`, and more!\n\n## Notes\n\n## Notes\n\n```\n# not a heading\n```\n'
        self.assertEqual(anchors(text), {'how-it-works', 'map_task_lines-and-more', 'notes', 'notes-1'})
        doc = 'See [it](README.md#how-it-works), [here](#notes) and [web](https://x.org/a#b).\n'
        self.assertEqual(links_to_headings(doc), [('README.md', 'how-it-works'), ('', 'notes')])

    def test_every_kit_file_a_document_names_in_code_exists(self):
        bad = []
        for rel in CURRENT:
            if rel.startswith('skills/'):
                continue  # a skill names the project's own folders (docs/plan/...), not the kit's
            for path in re.findall(
                r'`((?:scripts|cloud|templates|tests|examples|changes)/[A-Za-z0-9_./-]+)`', (ROOT / rel).read_text()
            ):
                if '<' not in path and '*' not in path and not (ROOT / path.rstrip('.')).exists():
                    bad.append('%s names %s' % (rel, path))
        self.assertEqual(bad, [])

    def test_every_module_a_document_names_as_sfk_slash_name_exists_and_the_design_names_no_store(self):
        bad = []
        for rel in CURRENT:
            for name in re.findall(r'\bsfk/([a-z_0-9]+)\.py', (ROOT / rel).read_text()):
                if not (ROOT / 'scripts' / 'sfk' / (name + '.py')).exists():
                    bad.append('%s names sfk/%s.py' % (rel, name))
        self.assertEqual(bad, [])
        design = (ROOT / 'docs' / 'DESIGN.md').read_text()
        self.assertNotIn('the store file', design)  # no module or file of that store is left (nothing imports sqlite3)

    def test_every_setting_the_settings_page_lists_is_a_real_setting(self):
        from sfk.common import DEFAULTS

        text = (ROOT / 'docs' / 'SETTINGS.md').read_text()
        keys = [k for row in re.findall(r'^\| `([^`|]+)`', text, re.M) for k in re.split(r'`? / `', row)]
        bad = [k for k in keys if k.split('.')[0] not in DEFAULTS]  # a name only the code knows cannot be set
        self.assertEqual(bad, [])

    def test_every_default_the_settings_page_states_is_the_shipped_default(self):
        import json

        from sfk.common import DEFAULTS

        text = (ROOT / 'docs' / 'SETTINGS.md').read_text()
        bad, seen = [], 0
        for row in re.finditer(r'^\| (`[^|]+?`) \| ([^|]*) \|', text, re.M):
            keys = re.findall(r'`([^`]+)`', row.group(1))
            if not re.fullmatch(r'(`[^`]*`)( / `[^`]*`)*', row.group(2).strip()):
                continue  # a default in words (found by set-up, 2048 MB...) is not a value to compare
            values = re.findall(r'`([^`]*)`', row.group(2))
            for key, value in zip(keys, values) if len(values) == len(keys) else []:
                try:
                    stated = json.loads(value or '""')
                except ValueError:
                    continue
                if key in DEFAULTS:
                    seen += 1
                    if DEFAULTS[key] != stated:
                        bad.append('%s: the page says %r, the code %r' % (key, stated, DEFAULTS[key]))
        self.assertGreaterEqual(seen, 20)
        self.assertEqual(bad, [])

    def test_the_first_hour_says_what_practice_mode_does_not_protect_and_what_real_mode_needs(self):
        from sfk import approvals

        text = ' '.join((ROOT / 'docs' / 'FIRST_HOUR.md').read_text().split())
        self.assertIn(approvals.PRACTICE_LINE, text)
        self.assertIn('practice repository only', text)
        self.assertIn('container tool', text)
        self.assertIn('is tested with scripted tools, not yet run on a real container tool', approvals.PRACTICE_LINE)


class TheFirstHourGuide(unittest.TestCase):
    def test_no_command_block_carries_a_note_after_a_hash_because_zsh_takes_none(self):
        """A Mac's shell is zsh: a pasted line with ` # a note` (and an apostrophe in it) waits for more input."""
        bad = []
        for name in ('README.md', 'docs/FIRST_HOUR.md', 'docs/QUICKSTART.md', 'docs/PUBLISHING.md', 'docs/INSTALL.md'):
            for block in re.findall(r'```(?:bash|sh)\n(.*?)```', (ROOT / name).read_text(), re.S):
                bad += ['%s: %s' % (name, x[:70]) for x in block.splitlines() if re.search(r'\s#\s', x)]
        self.assertEqual(bad, [])

    def text(self):
        return (ROOT / 'docs' / 'FIRST_HOUR.md').read_text()

    def test_it_starts_with_five_lines_of_what_you_need_and_ends_with_what_to_send_back(self):
        text = self.text()
        before = text.split('\n## Before you start\n', 1)[1]
        self.assertEqual(len(re.findall(r'(?m)^- ', before.split('\n\n###')[0])), 5)  # the five things, first
        self.assertTrue(text.split('\n### ')[-2].startswith('What to send back'))  # then, last but the by-hand commands

    def test_it_says_where_install_puts_the_skills_and_how_to_take_them_out(self):
        text = ' '.join(self.text().split())
        for needle in (
            '~/.codex/skills',
            '`.claude/skills`',
            'factory-flow-',
            'There is no command that takes them out',
        ):
            self.assertIn(needle, text)

    def test_the_skills_the_chat_reads_tell_it_to_hand_the_owner_the_owners_commands(self):
        for name in ('setup', 'plan-intake'):
            text = ' '.join((ROOT / 'skills' / 'flow' / (name + '.md')).read_text().split())
            self.assertIn(': hand the owner the line', text, name)  # the commands before it: test_w22_g3_pages

    def test_the_chat_comes_first_and_the_set_up_skill_asks_the_owner_nothing_technical(self):
        text = self.text()
        self.assertLess(text.index('## 1. '), text.index('### The same commands, by hand'))
        skill = ' '.join((ROOT / 'skills' / 'flow' / 'setup.md').read_text().split())
        self.assertIn('Never ask the owner a technical question', skill)
        self.assertIn("never the owner's own sign-in", skill)

    def test_the_set_up_skill_checks_the_release_version_against_the_tag_and_uses_the_commit_only_without_a_tag(self):
        skill = ' '.join((ROOT / 'skills' / 'flow' / 'setup.md').read_text().split())
        self.assertIn("at the release version in the owner's sentence (for example 0.9.3)", skill)
        self.assertIn('git describe --tags --exact-match', skill)
        self.assertIn('With no tag at HEAD (a branch build), check the commit in the sentence instead', skill)

    def test_what_to_send_back_says_which_outputs_hold_no_secret_and_what_never_to_send(self):
        last = ' '.join(self.text().split('\n### What to send back')[1].split('\n## ')[0].split())
        for needle in ('No secrets.', 'doctor', 'the page', 'refusal line', 'Never send a token', 'run records'):
            self.assertIn(needle, last)

    def test_the_real_run_page_says_for_each_item_what_you_would_see_if_it_is_wrong(self):
        last = REAL_RUN.read_text()
        items = re.findall(r'(?m)^\d+\. \*\*(.+?)\*\*(.*(?:\n   .*|\n    .*)*)', last)
        self.assertGreaterEqual(len(items), 15)
        for title, body in items:
            self.assertIn('you would see', ' '.join(body.split()).lower(), title)
        self.assertIn('one family of models', last)  # the ledger's fact: every check so far is by one family
        self.assertIn('simpler than GitHub', last)


class WhatTheOwnerIsTold(unittest.TestCase):
    def test_the_command_the_page_prints_runs_from_the_project_folder(self):
        """The page says `python3 $KIT/scripts/factory.py approve-local ...`: with KIT set as the guide says, from a
        folder that is not the kit's, the command finds the kit and reaches its own refusal, not 'can't open file'."""
        import tempfile

        from management import pagewords

        said = pagewords.press_sentence(
            {'checks_on': 'runner'}, {'item': 'card/1', 'version': 'v1', 'values': ['approve']}
        )
        command = re.search(r'`([^`]+)`', said).group(1)
        self.assertIn('$KIT/scripts/factory.py', command)
        folder = tempfile.mkdtemp()
        r = subprocess.run(
            command.replace('$KIT', str(ROOT)), shell=True, cwd=folder, capture_output=True, text=True,
            env=dict(os.environ, FACTORY_ROOT=folder),
        )  # fmt: skip
        self.assertNotIn("can't open file", r.stderr)
        self.assertNotIn('No such file', r.stderr)

    def test_a_skill_names_the_project_files_the_code_names(self):
        from adoption import adopt

        from sfk import learn, plan

        known = {plan.REQUIREMENT, plan.PRD, adopt.AS_IS, learn.LESSONS_FILE, '.factory/config.json', 'docs/history/'}
        known |= {'docs/plan/wave-<n>.json', 'docs/plan/trace.json'}
        bad = []
        for path in sorted((ROOT / 'skills' / 'flow').glob('*.md')):
            for name in re.findall(r'`((?:docs|\.factory)/[A-Za-z0-9_./<>-]*)`', path.read_text()):
                if name not in known:
                    bad.append('%s names %s' % (path.name, name))
        self.assertEqual(bad, [])


class HiddenChecksAreOptional(unittest.TestCase):
    def test_the_planning_skill_says_what_to_do_with_the_refusal_the_command_gives_after_set_up(self):
        import io
        import tempfile
        from contextlib import redirect_stderr, redirect_stdout
        from unittest import mock

        import factory

        skill = (ROOT / 'skills' / 'flow' / 'plan-tasks.md').read_text()
        root = Path(tempfile.mkdtemp())
        self.addCleanup(__import__('shutil').rmtree, root, True)
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text('{"repo": "acme/widgets"}')  # as set-up leaves it: no hidden_*
        err, out = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}), redirect_stderr(err), redirect_stdout(out):
            code = factory.main(['hidden', 'sync'])
        said = err.getvalue() + out.getvalue()
        self.assertEqual(code, 1, said)
        self.assertIn('hidden_source_dir is not set', said)
        self.assertIn(
            'hidden_source_dir is not set', skill
        )  # the skill names the refusal it tells the agent to skip on
        self.assertIn('skip this step', skill)
        for key in ('hidden_source_dir', 'hidden_checks_dir', 'hidden_sync_cmd'):
            self.assertIn('`%s`' % key, (ROOT / 'docs' / 'SETTINGS.md').read_text())


class RemovedThings(unittest.TestCase):
    """The store's command line, the store runner and the Postgres backend were removed. The design record says so at
    the top, and no other current document tells a reader to run one of the removed commands."""

    REMOVED = (
        'run --agents', 'run --resume', 'db init', 'mirror', 'digest', 'heartbeat', 'claim', 'renew', 'submit',
        'unpark', 'split', 'announce', 'assign', 'board', 'reap',
    )  # fmt: skip

    def test_the_design_record_says_what_was_removed(self):
        top = '\n'.join((ROOT / 'docs' / 'DESIGN.md').read_text().splitlines()[:8])
        self.assertIn('Read this first', top)
        self.assertIn('removed', top)

    def test_no_current_document_shows_a_removed_command(self):
        bad = []
        for rel in DOCS:
            for cmd in shown_commands((ROOT / rel).read_text()):
                if any(cmd == 'factory ' + r or cmd.startswith('factory ' + r + ' ') for r in self.REMOVED):
                    bad.append('%s: %s' % (rel, cmd))
        self.assertEqual(bad, [])


class Sizes(unittest.TestCase):
    def test_the_size_the_documents_state_is_the_real_one(self):
        lines = sum(
            len(p.read_text().splitlines())
            for p in [ROOT / 'scripts' / 'factory.py', *(ROOT / 'scripts' / 'sfk').glob('*.py')]
        )
        from test_ceilings import ceilings, raises

        said_in = {'CONTRIBUTING.md': ceilings((ROOT / 'CONTRIBUTING.md').read_text()).get('core')}  # its decision line
        m = re.search(r'(?:about|ceiling of) ([\d,]+) lines', (ROOT / 'README.md').read_text())
        said_in['README.md'] = int(m.group(1).replace(',', '')) if m else None
        for rel, said in said_in.items():
            self.assertIsNotNone(said, rel)
            # never more than a tenth BELOW the code; above it, a tenth, or a quarter while the file holds a raise
            # line of the core for a landing still in work (main's core has not yet grown; another test refuses a
            # ceiling above the one main states, so on main only the owner's raise brings such a line); a release
            # writes the decision lines anew with no raise, and the tenth holds again
            above = 0.25 if 'core' in raises((ROOT / 'CONTRIBUTING.md').read_text()) else 0.1
            self.assertLess(1 - said / lines, 0.1, '%s says %d, the code has %d' % (rel, said, lines))
            self.assertLess(said / lines - 1, above, '%s says %d, the code has %d' % (rel, said, lines))


class FirstScreen(unittest.TestCase):
    def test_the_readme_says_what_it_is_who_it_is_for_what_it_needs_how_it_is_tested_and_its_status_at_the_top(self):
        top = '\n'.join((ROOT / 'README.md').read_text().splitlines()[:40])
        for word in (
            'Who it is for',
            'What it needs',
            'subscriptions',
            'two GitHub accounts',
            'No hosted runs',
            'Status: beta',
            'has not yet run on a real project',
            'How it is tested',
            'How to start',
        ):
            self.assertIn(word.lower(), top.lower(), word)

    def test_the_licence_the_security_policy_and_the_conduct_code_are_there_and_name_the_real_places(self):
        self.assertIn('Apache License', (ROOT / 'LICENSE').read_text())
        self.assertIn('Report a vulnerability', (ROOT / 'SECURITY.md').read_text())
        self.assertIn('Contributor Covenant', (ROOT / 'CODE_OF_CONDUCT.md').read_text())
        for rel in ('README.md', 'CONTRIBUTING.md', 'docs/QUICKSTART.md', 'docs/FLOW.md'):
            for target in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)', (ROOT / rel).read_text()):
                if not target.startswith(('http', 'mailto')):
                    self.assertTrue((ROOT / rel).parent.joinpath(target).exists(), '%s links to %s' % (rel, target))


def readme_section(title):
    """The body of one `## ` section of the README, by its title."""
    for part in (ROOT / 'README.md').read_text().split('\n## ')[1:]:
        if part.startswith(title + '\n'):
            return part
    raise AssertionError('the README has no section %r' % title)


class TheReadmeAgreesWithTheCode(unittest.TestCase):
    def test_the_steps_table_is_the_flow_table_with_the_same_ids_and_names_in_the_same_order(self):
        import json

        steps = json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps']
        # the steps table moved from the README to How it works, which the README's diagram links to
        text = (ROOT / 'docs' / 'HOW-IT-WORKS.md').read_text()
        table = text.split('\n### The steps at a glance\n')[1].split('\n#')[0]
        rows = re.findall(r'(?m)^\| (\w+) \| ([^|]+?) \|', table)
        self.assertEqual(rows, [(s['id'], s['name']) for s in steps])

    def test_every_figure_it_gives_for_the_build_is_the_ledgers(self):
        text = readme_section('Project status')
        ledger = (ROOT / 'docs' / 'program' / 'BUILD-LEDGER.md').read_text()
        figures = re.findall(r'(\d[\d,]*)\s+(?:cases|passing\s+tests|faults|findings)', text)
        self.assertGreaterEqual(len(figures), 5)
        for n in figures:
            self.assertIn(n, ledger)

    def test_the_version_it_states_is_the_kits(self):
        from sfk import __version__

        self.assertIn('Version %s.' % __version__, readme_section('Project status'))

    def test_what_it_says_the_computer_needs_includes_openssl_which_the_demo_and_signed_approvals_need(self):
        from maintainers import demo

        from sfk import approvals

        self.assertIn("'openssl'", (ROOT / 'scripts' / 'sfk' / 'approvals.py').read_text())
        self.assertIn('openssl', demo.__doc__ + (ROOT / 'scripts' / 'maintainers' / 'demo.py').read_text())
        self.assertIn('openssl', approvals.NO_OPENSSL)
        row = [x for x in readme_section('What you need').splitlines() if x.startswith('| On the computer |')]
        self.assertEqual(len(row), 1)
        self.assertIn('`openssl`', row[0])
        first_hour = (ROOT / 'docs' / 'FIRST_HOUR.md').read_text().split('\n## 1. ')[0]
        self.assertIn('`openssl`', first_hour)
        quick = (ROOT / 'docs' / 'QUICKSTART.md').read_text()
        self.assertIn('`openssl`', quick.split('## 1. ')[0])  # said before the steps, before the demo
        self.assertIn('`openssl`', quick.split('## If something goes wrong')[1])  # and what to do when the demo asks

    def test_its_diagram_has_one_box_for_each_step_of_the_flow_table(self):
        import json

        steps = json.loads((ROOT / 'docs' / 'flow-proof.json').read_text())['steps']
        diagram = readme_section('The pipeline').split('```mermaid')[1].split('```')[0]  # the README's one picture
        self.assertEqual((ROOT / 'README.md').read_text().count('```mermaid'), 1)
        boxes = re.findall(r'\w+\{*\["?(\w+) ', diagram) + re.findall(r'\w+\{\{"(\w+) ', diagram)
        self.assertEqual(sorted(set(boxes)), sorted(s['id'] for s in steps))

    def test_its_ten_faults_are_the_first_ten_of_the_faults_page_in_the_same_order(self):
        mine = re.findall(r'(?m)^\d+\. \*\*(.+?)\.\*\*', readme_section('The faults it is built to prevent'))
        page = re.findall(r'(?m)^\| \d+ \| ([^|]+?) \|', (ROOT / 'docs' / 'FAULTS.md').read_text())
        self.assertEqual(len(mine), 10)
        self.assertEqual(mine, page[:10])

    def test_it_says_plainly_that_nothing_has_run_for_real(self):
        section = ' '.join(readme_section('Project status').split())
        self.assertIn(
            '**Real runs.** No real model tool, real GitHub repository or cloud account has been used yet', section
        )
        self.assertIn('every check so far was made by models of one family', section)
        self.assertIn('[KI-82](docs/KNOWN-ISSUES.md)', section)  # the known issue that holds the fact
        self.assertNotIn('Not yet run for real', section)


class TheMasterPrdAgreesWithTheCode(unittest.TestCase):
    TEXT = (ROOT / 'docs' / 'program' / 'PRD.md').read_text()

    def test_every_requirement_has_a_mark_and_names_tests_that_exist(self):
        rows = re.findall(r'(?m)^\| (R\d+) \| [^|]+ \| ([^|]+?) \| ([^|]+) \|$', self.TEXT)
        self.assertGreaterEqual(len(rows), 20)
        roadmap = (ROOT / 'docs' / 'ROADMAP.md').read_text()
        for rid, status, held in rows:
            self.assertRegex(status, r'^(Implemented|Partly implemented|Planned for (0\.9\.x|0\.10\.0|1\.0))$', rid)
            files = re.findall(r'`(tests/[^`]+)`', held)
            if status == 'Implemented':
                self.assertTrue(files, rid)
            for f in files:
                self.assertTrue((ROOT / f).exists(), '%s names %s' % (rid, f))
            if status.startswith('Planned for'):
                self.assertIn(status.replace('Planned for ', '## '), roadmap, rid)  # a version the roadmap has

    def test_the_version_it_states_is_the_kits(self):
        from sfk import __version__

        self.assertIn('Version %s.' % __version__, self.TEXT.split('\n## ')[0])


class TheFrontDoorsDoNotGoStale(unittest.TestCase):
    """The README above its last section, the long form and the Master PRD name no commit (it would not exist in the
    published copy), point into the list of what a real run must show by heading, never by item number, and leave the
    build's waves to the ledger."""

    def test_no_commit_no_item_number_and_no_wave_number(self):
        readme = (ROOT / 'README.md').read_text()
        texts = {
            'README.md': readme[: readme.index('\n## What only a real run can show')],
            'docs/HOW-IT-WORKS.md': (ROOT / 'docs' / 'HOW-IT-WORKS.md').read_text(),
            'docs/program/PRD.md': (ROOT / 'docs' / 'program' / 'PRD.md').read_text(),
        }
        for rel, text in texts.items():
            self.assertIsNone(re.search(r'`[0-9a-f]{7,40}`', text), rel)
            self.assertIsNone(re.search(r'\bitems? \d', text), rel)
            self.assertIsNone(re.search(r'\bwaves? \d', text, re.I), rel)


REAL_RUN = ROOT / 'docs' / 'REAL-RUN.md'


class OneListOfWhatARealRunMustShow(unittest.TestCase):
    def test_the_readme_ends_with_a_short_summary_that_names_the_count_and_links_the_page(self):
        text = (ROOT / 'README.md').read_text()
        last = text.split('\n## ')[-1]
        self.assertTrue(last.startswith('What only a real run can show'))
        self.assertLessEqual(len(last.splitlines()), 10)  # a summary, not the list
        self.assertIn('](docs/REAL-RUN.md)', last)
        count = len(re.findall(r'(?m)^\d+\. \*\*', REAL_RUN.read_text()))
        self.assertIn('lists the %d things' % count, ' '.join(last.split()))
        self.assertIsNone(re.search(r'(?m)^\d+\. \*\*', last))

    def test_the_page_follows_the_first_hours_steps_and_splits_its_long_items_into_points_to_tick(self):
        page = REAL_RUN.read_text()
        first = (ROOT / 'docs' / 'FIRST_HOUR.md').read_text()
        steps = [int(n) for n in re.findall(r'(?m)^## (\d+)\. ', first)]
        self.assertEqual(steps, list(range(1, 10)))
        self.assertIn('step 9, stopping everything', page)  # the last step of the guide has its item
        for title, body in re.findall(r'(?ms)^\d+\. \*\*(.+?)\*\*(.*?)(?=^\d+\. \*\*|^## |\Z)', page):
            if len(body.strip().splitlines()) > 12 and not title.startswith('Real mode on the subscriptions'):
                self.assertIn('\n   (a) ', body.replace('\n    (a)', '\n   (a)'), title)

    def test_the_page_has_a_section_the_first_real_run_checks_can_be_added_to(self):
        self.assertIn('\n## The first real run must check\n', REAL_RUN.read_text())

    def test_the_page_is_that_list_with_what_to_check_for_each_item(self):
        last = REAL_RUN.read_text()
        self.assertTrue(last.startswith('# What only a real run can show'))
        items = re.findall(r'(?m)^\d+\. \*\*(.+?)\*\*(.*(?:\n   .*)*)', last)
        self.assertGreaterEqual(len(items), 6)
        for title, body in items:
            self.assertIn('Check', body, title)

    def test_every_item_a_wave_file_leaves_to_a_real_run_is_in_that_section(self):
        """A wave file's section about what stays with a real run names its items after "not built:", one after
        another and apart by semicolons; each must be an item of the page of real-run checks."""
        last = REAL_RUN.read_text()
        items = [(t + ' ' + b).lower() for t, b in re.findall(r'(?m)^\d+\. \*\*(.+?)\*\*(.*(?:\n   .*)*)', last)]
        wanted = []
        for f in sorted((ROOT / 'docs' / 'program').glob('BUILD-W*.md')):
            for section in re.split(r'(?m)^## ', f.read_text())[1:]:
                head, _, body = section.partition('\n')
                if 'real run' not in head.lower():
                    continue
                m = re.search(r'not built:(.+?)\.\s*(?:\n\n|$)', ' '.join(body.split()) + '\n\n')
                wanted += [(f.name, x.strip()) for x in (m.group(1) if m else '').split(';') if x.strip()]
        self.assertGreaterEqual(len(wanted), 4)  # the first report names four
        text = last.lower()
        for item in (
            'live request',
            'rollback',
            'practice tokens',
            'each month',
            'request limits',
        ):  # the second report names five
            self.assertIn(item, text)
        for name, item in wanted:
            words = {w for w in re.findall(r'[a-z]{5,}', item.lower())}
            self.assertTrue(any(len(words & set(re.findall(r'[a-z]{5,}', it))) >= 2 for it in items), (name, item))

    def test_what_round_one_could_not_show_without_a_real_run_is_in_the_list(self):
        """The real-run part of the final report, one phrase for each of its items (duplicates were merged)."""
        last = ' '.join(REAL_RUN.read_text().split())
        for phrase in (
            'plan-intake',  # the plan chat needs a real planning model
            'container tool does not answer',
            'AF_UNIX path too long',
            'space in it',  # an owner or repository name with a space
            'starts the real tool',  # the sign-in probe
            "merge account's identity",
            'four or more letters',  # a real host name word and the private-name scan
            'chat webhook',  # the secret shapes the built-in scan passed
            'exit 124',  # the grade's time limit and what it leaves behind
            'rebase onto main',  # a real builder and a merge conflict
            'wait_patterns',  # the wording of real limit, sign-in and network failures
            "no sign-in but its own tool's copy",  # the container holds nothing else of the owner's
            '`approve_url` work together',
            'must be up to date',  # branch protection as GitHub applies it
            '`wave_task`',  # a real spec writer on a risk-labelled card
            '12-hour wait deadline',
            'second computer',  # a folder of hidden checks
        ):
            self.assertIn(phrase, last)

    def test_no_other_document_repeats_it(self):
        items = re.findall(r'(?m)^\d+\. \*\*(.+?)\*\*', REAL_RUN.read_text())
        for rel in DOCS:
            if rel not in ('README.md', 'docs/REAL-RUN.md'):
                text = (ROOT / rel).read_text()
                for title in items:
                    self.assertNotIn('**%s**' % title, text, '%s repeats %r' % (rel, title))


# names no file of the kit may hold: the maintainers' and their organisations'. They are kept as hashes of the
# lower-case word, so this file names nobody; a word is a run of letters and digits, split at - and _
FORBIDDEN_NAME_HASHES = {
    '42b5bf6a3fa51849bc05c7050141a81591133b5f470cdef4ff6628e1222ff0a1',
    '682452279fd50e174277b347f728987ae38f46a37d4ccb8e3ea45fbee2a0152c',
    '7d647bd5381f4ab7f08e4c54d78d7edf4ea7bae69488eccde9008ea5af71066c',
    '84599dbd0ee3322f1554fb0b1658f8dc176da580efc16b791b611a9681af1729',
    'c2524a1f448eefd5a1dc39ca8b6875c6abb05d77a14077271ba18074ef6ec5de',
    'efcc147f5a179b64ae24ff8447d87a37ac8ae468bb81cba846220c2f1079294d',
}


def publisher_addresses(root):
    """The public address the release filled in (step 2 of docs/PUBLISHING.md) and its raw base: the publisher's own
    name is in them by choice, so a forbidden name there is not a leak. None while the address is a placeholder."""
    found = re.findall(
        r'^KIT-ADDRESS: (https://github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?)$',
        (Path(root) / 'docs' / 'PUBLISHING.md').read_text(),
        re.M,
    )
    if len(found) != 1:
        return ()
    address, owner, repo = found[0]
    return (
        address,
        'https://github.com/%s/%s' % (owner, repo),
        'https://raw.githubusercontent.com/%s/%s' % (owner, repo),
    )


def forbidden_in(text, allowed=()):
    """Whether `text` names a person or an organisation of the maintainers, outside the publisher's own addresses."""
    import hashlib

    for address in sorted(allowed, key=len, reverse=True):
        text = text.replace(address, ' ')
    return any(
        hashlib.sha256(word.lower().encode()).hexdigest() in FORBIDDEN_NAME_HASHES
        for word in set(re.findall(r'[A-Za-z0-9]+', text))
    )


class TheTree(unittest.TestCase):
    def test_the_publishers_own_address_may_hold_a_forbidden_name_and_nothing_else_may(self):
        import hashlib

        made_up = 'zorblaxcorp'  # a made-up organisation, made forbidden for this test only
        hashed = hashlib.sha256(made_up.encode()).hexdigest()
        allowed = (
            'https://github.com/zorblaxcorp/kilburn.git',
            'https://raw.githubusercontent.com/zorblaxcorp/kilburn',
        )
        FORBIDDEN_NAME_HASHES.add(hashed)
        try:
            self.assertFalse(forbidden_in('git clone https://github.com/zorblaxcorp/kilburn.git kilburn', allowed))
            self.assertFalse(
                forbidden_in('read https://raw.githubusercontent.com/zorblaxcorp/kilburn/abc/X.md', allowed)
            )
            self.assertTrue(
                forbidden_in('Made by Zorblaxcorp. git clone https://github.com/zorblaxcorp/kilburn.git', allowed)
            )
            self.assertTrue(
                forbidden_in('git clone https://github.com/zorblaxcorp/kilburn.git', ())
            )  # no address filled
        finally:
            FORBIDDEN_NAME_HASHES.discard(hashed)

    def test_no_tracked_file_names_a_person_or_an_organisation_of_the_maintainers(self):

        found = {}
        for p in tracked():
            try:
                text = p.read_text()
            except (UnicodeDecodeError, OSError):
                continue
            if forbidden_in(text, publisher_addresses(ROOT)):
                found.setdefault(str(p.relative_to(ROOT)), []).append('a forbidden name')
        self.assertEqual(found, {})

    def test_no_tracked_file_holds_a_path_a_host_an_address_a_session_id_or_a_secret(self):
        env = dict(os.environ, FACTORY_SCAN_NO_LOCAL='1')
        old = dict(os.environ)
        os.environ.update(env)
        try:
            found = leaks.scan_paths([str(p) for p in tracked()], str(ROOT))
        finally:
            os.environ.clear()
            os.environ.update(old)
        self.assertEqual({k: [leaks.redact(h) for h in v] for k, v in found.items()}, {})


if __name__ == '__main__':
    unittest.main()


class TheDoctorExampleForAgentsOnThisComputer(unittest.TestCase):
    """How it works shows what `factory doctor` prints for real work on this computer, with the checks here and no
    signing key: the `ok` line set-up's doctor prints, and one NOTE line for each sentence the page and the runner
    say."""

    def test_the_example_is_what_doctor_prints_for_that_project(self):
        from reporting import placement

        text = (ROOT / 'docs' / 'HOW-IT-WORKS.md').read_text()
        block = text.split('With agents on this computer, `factory doctor` says so')[1].split('```')[1].strip()
        cfg = {'mode': 'real', 'sandbox': {'where': 'this-computer'}, 'checks_on': 'runner'}
        ok = 'ok      real work: agents run on this computer, by your recorded choice'
        self.assertIn("out('%s')" % ok, (ROOT / 'scripts' / 'onboarding' / 'setup.py').read_text())
        lines = placement.sentences(cfg, environ={})
        self.assertTrue(lines)
        self.assertEqual(block.splitlines(), [ok] + ['NOTE    ' + line for line in lines])


class WhatTheDemoNeeds(unittest.TestCase):
    """The README says what the demo needs, read from the demo: every tool it checks for before it starts, and `git`,
    which the walk runs on real repositories."""

    def test_the_readme_names_every_tool_the_demo_checks_for(self):
        demo = (ROOT / 'scripts' / 'maintainers' / 'demo.py').read_text()
        tools = re.findall(r"shutil\.which\('([\w.-]+)'\)", demo)
        self.assertIn('openssl', tools)
        intro = readme_section('What you need').split('\n\n')[1]
        sentence = ' '.join(intro.split()).split('The demo needs only ')[1].split('.')[0]
        for tool in tools + ['git']:
            self.assertIn('`%s`' % tool, sentence, tool)
        self.assertIn('no GitHub account', sentence)


class TheRunnerPageQuotesTheHaltsAndTheRunnerMark(unittest.TestCase):
    def test_the_sentences_the_owner_reads_are_quoted_as_the_code_says_them(self):
        from reporting import haltside

        page = ' '.join((ROOT / 'docs' / 'RUNNER.md').read_text().split())
        holds = haltside.runner_holds('HOST', '', datetime(2030, 1, 2, 3, 4, tzinfo=timezone.utc)).split('. ', 1)[1]
        holds = re.sub(r'from \d\d:\d\d on \d\d \w{3} on', 'from *HH:MM on DD Mon* on', holds)
        unreadable = haltside.unreadable('WHY').split('(WHY). ', 1)[1]
        for said in (holds, unreadable):
            self.assertIn(said, page)
        from sfk import halts

        # the limit the page states: an agent's time limit plus two runner intervals, as halts.runner_stale counts it
        self.assertEqual(halts.runner_stale({'agent_timeout_minutes': 7, 'runner_interval_seconds': 11}), 7 * 60 + 22)
        self.assertIn('(`agent_timeout_minutes`) plus two runner intervals (`runner_interval_seconds`)', page)
        source = (ROOT / 'scripts' / 'commandline' / 'dispatch.py').read_text()
        for said in (
            'takeover: the runner mark is free; a runner started now holds the project, and the old one stops',
            'GitHub could not be read, so its mark of the halt stands and the halt comes back at the next tick',
        ):
            self.assertIn(said, source)
            self.assertIn(said, page)


class ThePagesQuoteTheLinkRefusals(unittest.TestCase):
    def test_mains_link_and_the_work_folders_refusals_are_quoted_as_the_code_says_them(self):
        from sfk import mergejob

        def page(name):
            return ' '.join((ROOT / 'docs' / name).read_text().split())

        self.assertIn('PROBLEM ' + mergejob.MAIN_LINK % '*path*', page('EXISTING-PROJECTS.md'))
        common = (ROOT / 'scripts' / 'sfk' / 'common.py').read_text()
        for said in (
            'a link that leaves the work folder',
            'that is not a build, it is refused',
            'a file that is not a file',
            'the work folder holds a file that is not a file of its own',
        ):
            self.assertIn(said, common)
            self.assertIn(said, page('RUNNER.md'))
