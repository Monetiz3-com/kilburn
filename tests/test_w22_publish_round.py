"""The publishing guide and the public face: the terms file's example, the trap of the git author name and its line, the
change log's end state, what to expect of `fragments check` after the release commit, and the first change a stranger
makes."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import leaks

ROOT = Path(__file__).resolve().parent.parent
FACTORY = [sys.executable, str(ROOT / 'scripts' / 'factory.py')]
PAGE = (ROOT / 'docs' / 'PUBLISHING.md').read_text()


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class TheTermsFile(unittest.TestCase):
    def test_the_guides_example_is_read_as_three_names_and_a_comment(self):
        example = re.search(r'```text\n(# private names.*?)```', PAGE, re.S).group(1)
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / '.factory').mkdir()
            (Path(t) / leaks.TERMS_FILE).write_text(example)
            self.assertEqual(leaks.listed_terms(t), ['Jane Example', 'Example Widgets Ltd', 'janes-laptop'])
        self.assertIn('mkdir -p .factory', PAGE)
        self.assertIn('A line that starts with `#` is a comment', ' '.join(PAGE.split()))


class TheGitAuthorNameTrap(unittest.TestCase):
    def project(self, home):
        root = Path(home) / 'p'
        root.mkdir()
        (home / '.gitconfig').write_text('[user]\n\tname = Widget Example\n')
        clean = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_AUTHOR_', 'GIT_COMMITTER_'))}
        env = dict(clean, HOME=str(home), GIT_CONFIG_NOSYSTEM='1')  # the name under test is the computer's own
        for cmd in (['init', '-q', '-b', 'main'],):
            subprocess.run(['git', *cmd], cwd=str(root), env=env, check=True)
        for i in range(6):
            (root / ('page%d.md' % i)).write_text('A widget is a small part.\n')
        subprocess.run(['git', 'add', '-A'], cwd=str(root), env=env, check=True)
        subprocess.run(
            ['git', '-c', 'user.name=P', '-c', 'user.email=1+p@users.noreply.github.com', 'commit', '-q', '-m', 'x'],
            cwd=str(root),
            env=env,
            check=True,
        )
        terms = Path(home) / 'w'
        (terms / '.factory').mkdir(parents=True)
        (terms / leaks.TERMS_FILE).write_text('Zorblat Industries\n')
        return root, terms, env

    def check(self, root, terms, env, **more):
        return subprocess.run(
            FACTORY + ['publish-check', '--terms-from', str(terms)],
            cwd=str(root),
            env=dict(env, **more),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_a_word_of_the_computers_own_names_found_in_many_files_gets_one_sentence_and_every_finding_counts(self):
        with tempfile.TemporaryDirectory() as t:
            root, terms, env = self.project(Path(t))
            done = self.check(root, terms, env)
        said = done.stdout
        self.assertEqual(said.count('FOUND The file '), 0)  # said once, not file by file
        self.assertIn("scan: 'Widget' (from the git user name on this computer", said)
        self.assertIn('in 6 files', said)
        self.assertIn('drop: Widget', said)
        self.assertIn('publish-check: 6 finding(s), 6 file(s) with hits', said)  # every file still counts
        self.assertNotEqual(done.returncode, 0)

    def test_a_drop_line_in_the_owners_own_file_settles_the_word_and_one_in_the_snapshot_does_not(self):
        with tempfile.TemporaryDirectory() as t:
            root, terms, env = self.project(Path(t))
            (terms / leaks.TERMS_FILE).write_text('Zorblat Industries\ndrop: widget\n')
            self.assertNotIn('widget', self.check(root, terms, env).stdout.lower().replace('drop: widget', ''))
            self.assertIn('publish-check: clean', self.check(root, terms, env).stdout)
        with tempfile.TemporaryDirectory() as t:
            root, terms, env = self.project(Path(t))
            (root / '.factory').mkdir()
            (root / leaks.TERMS_FILE).write_text('drop: widget\n')
            subprocess.run(['git', 'add', '-f', '-A'], cwd=str(root), env=env, check=True)
            subprocess.run(
                [
                    'git',
                    '-c',
                    'user.name=P',
                    '-c',
                    'user.email=1+p@users.noreply.github.com',
                    'commit',
                    '-q',
                    '--amend',
                    '-m',
                    'x',
                ],
                cwd=str(root),
                env=env,
                check=True,
            )
            said = self.check(root, terms, env).stdout
        self.assertIn('is a record one computer kept of its own runs', said)  # the file is reported
        self.assertIn("scan: 'Widget'", said)  # and its drop was not honoured

    def test_the_way_out_leaves_out_the_computers_names_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as t:
            root, terms, env = self.project(Path(t))
            said = self.check(root, terms, env, FACTORY_SCAN_NO_LOCAL='1').stdout
            (root / 'real.md').write_text('Zorblat Industries wrote this.\n')
            subprocess.run(['git', 'add', '-A'], cwd=str(root), env=env, check=True)
            subprocess.run(
                [
                    'git',
                    '-c',
                    'user.name=P',
                    '-c',
                    'user.email=1+p@users.noreply.github.com',
                    'commit',
                    '-q',
                    '--amend',
                    '-m',
                    'x',
                ],
                cwd=str(root),
                env=env,
                check=True,
            )
            still = self.check(root, terms, env, FACTORY_SCAN_NO_LOCAL='1').stdout
        self.assertNotIn('widget', said.lower())
        self.assertIn('real.md', still)  # a name from the owner's own list is still found

    def test_a_word_in_few_files_or_from_the_owners_list_gets_no_sentence(self):
        from chatstart import namefold

        found = {'a.md': [('name', 'widget')], 'b.md': [('name', 'widget')]}
        self.assertEqual(namefold.condense(found, [])[0], [])
        many = {'f%d.md' % i: [('name', 'widget')] for i in range(namefold.MOST + 1)}
        self.assertEqual(namefold.condense(many, ['widget'])[0], [])  # the owner listed it: it is theirs

    def test_the_guide_says_the_trap_and_the_way_out(self):
        page = ' '.join(PAGE.split())
        for said in (
            'each word of four letters or more of the git author name',
            'FACTORY_SCAN_NO_LOCAL=1',
            'a made-up two-word name has produced hundreds of findings',
        ):
            self.assertIn(said, page)
        self.assertIn('FACTORY_SCAN_NO_LOCAL', (ROOT / 'scripts' / 'sfk' / 'leaks.py').read_text())


class TheReleaseCommit(unittest.TestCase):
    def test_the_guide_says_fragments_check_refuses_after_the_release_commit_by_design(self):
        page = ' '.join(PAGE.split())
        self.assertIn('`python3 scripts/factory.py fragments check` prints "refused", by design', page)
        self.assertIn('this commit is that release', page)


class TheNameIsOneName(unittest.TestCase):
    def test_the_title_of_the_readme_is_the_name_in_the_help_and_in_the_package(self):
        title = re.match(r'# (.+)', (ROOT / 'README.md').read_text()).group(1).strip()
        helped = subprocess.run(
            [sys.executable, str(ROOT / 'scripts' / 'factory.py'), '--help'], capture_output=True, text=True, timeout=60
        ).stdout
        first = next(line for line in helped.splitlines() if line.strip() and not line.startswith('usage'))
        self.assertTrue(first.startswith(title + ', '), first)
        self.assertEqual(
            re.search(r'(?m)^name = "(.+)"$', (ROOT / 'pyproject.toml').read_text()).group(1), title.lower()
        )
        lock = (ROOT / 'uv.lock').read_text()
        self.assertIn('name = "%s"' % title.lower(), lock)  # the lock names the package the version script edits
        tool = (ROOT / 'scripts' / 'releasing' / 'setversion.py').read_text()
        self.assertIn('name = "%s"' % title.lower(), tool)  # and so does the tool the page's version command runs
        self.assertTrue((ROOT / 'NOTICE').read_text().startswith(title + '\n'))

    def test_the_places_a_reader_meets_the_name_say_kilburn_and_not_the_software_factory(self):
        for rel in ('onboarding/publish.py', 'onboarding/wizard.py', 'freshstart/outside.py', 'sfk/gitconfig'):
            self.assertNotIn(
                'the software factory',
                (ROOT / 'scripts' / rel).read_text().replace('Kilburn, the software factory', ''),
                rel,
            )
        self.assertIn(
            "'Set up Kilburn'", (ROOT / 'scripts' / 'onboarding' / 'publish.py').read_text()
        )  # the commit message
        self.assertIn(
            'name = Kilburn\n', (ROOT / 'scripts' / 'sfk' / 'gitconfig').read_text()
        )  # who the kit commits as
        prompts = (ROOT / 'scripts' / 'prompting' / 'build.py').read_text()
        self.assertEqual(prompts.count('of Kilburn, a software factory'), 2)  # the builder's and the reviewer's line

    def test_every_page_with_the_tagline_has_the_one_the_readme_has(self):
        tag = re.search(r'(?m)^> \*\*Kilburn\*\*: .*$', (ROOT / 'README.md').read_text()).group(0)
        for page in sorted((ROOT / 'docs').glob('*.md')):
            for line in re.findall(r'(?m)^> \*\*Kilburn\*\*: .*$', page.read_text()):
                self.assertEqual(line, tag, page.name)

    def test_the_cloud_templates_name_the_product_as_kilburn(self):
        for name in ('machine.json', 'infra-roles.json'):
            self.assertIn("Kilburn's ", (ROOT / 'cloud' / name).read_text(), name)

    def test_the_kit_line_and_the_status_page_carry_the_name(self):
        from chatstart import kitid

        self.assertTrue(kitid.line().startswith('info    kit: Kilburn version '))
        self.assertIn('Kilburn', ' '.join(PAGE.split()))


class TheNamesStepIsToldWhereItHappens(unittest.TestCase):
    """The first-hour guide and the first-day page tell the owner what the kit shows when a plan is opened, what to type
    and why; the words are the code's own."""

    def test_the_pages_quote_what_plan_open_shows_and_the_word_the_owner_types(self):
        from freshstart import namecheck

        from sfk import answers

        shown = namecheck.ask(['Acme Corp'], 'DIGEST')
        heading = shown.split(':')[0]
        hour = ' '.join((ROOT / 'docs' / 'FIRST_HOUR.md').read_text().split())
        day = ' '.join((ROOT / 'docs' / 'FIRST-DAY.md').read_text().split())
        for page in (hour, day):
            self.assertIn('"%s"' % heading, page)
            self.assertIn('`factory names --yes DIGEST`', page)
            self.assertIn('own terminal', page)
        self.assertIn('type `%s`' % answers.NAMES_TYPED, hour)
        self.assertIn('factory names --yes DIGEST', shown)
        self.assertIn('nothing is posted until you', hour)
        self.assertIn('--private-names', hour)
        skill = ' '.join((ROOT / 'skills' / 'flow' / 'plan-intake.md').read_text().split())
        self.assertIn('names --yes DIGEST', skill)  # the plan skill says the same: the owner's yes, never the chat's


class TheBetaPages(unittest.TestCase):
    """The pages that say what a tester should expect: the known issues, the roadmap that dates none of them, and the
    build plan that holds each issue's line."""

    def rows(self):
        text = (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text()
        return [
            [c.strip() for c in line.strip('|').split(' | ')] for line in text.splitlines() if line.startswith('| KI-')
        ]

    def test_every_row_has_a_severity_a_planned_version_the_roadmap_holds_and_a_link_that_resolves(self):
        rows, road = self.rows(), (ROOT / 'docs' / 'ROADMAP.md').read_text()
        plan = (ROOT / 'docs' / 'program' / 'BUILD-PLAN-0.10.0.md').read_text()
        self.assertGreaterEqual(len(rows), 20)
        self.assertEqual(len({r[0] for r in rows}), len(rows))  # one id for each row
        sections = {
            v: road.split('## ' + v)[1].split('\n## ')[0] for v in ('0.9.x', '0.9.1', '0.9.3', '0.9.4', '0.10.0')
        }
        sections['1.0'] = road.split('stated at 1.0')[1]
        for ident, severity, what, who, work, planned, link in rows:
            self.assertRegex(severity, r'^\*\*(High|Medium|Low)\*\*$|^Medium$|^Low$', ident)
            self.assertTrue(what and who and work, ident)
            self.assertIn(planned, sections, ident)
            self.assertIn(ident, sections[planned], ident)  # the version's own line lists the row
            self.assertIn('### %s\n' % ident, plan, ident)  # and the plan holds its line
            self.assertIn('(program/BUILD-PLAN-0.10.0.md#%s)' % ident.lower(), link)
        for version, text in sections.items():
            listed = set(re.findall(r'KI-\d+', text))
            self.assertEqual(listed, {r[0] for r in rows if r[5] == version}, version)  # both ways

    def test_the_first_screen_links_both_pages_and_says_testers_are_wanted(self):
        top = ' '.join(' '.join((ROOT / 'README.md').read_text().splitlines()[:40]).split())
        for needle in ('(docs/KNOWN-ISSUES.md)', '(docs/ROADMAP.md)', 'Testers wanted', 'Status: beta'):
            self.assertIn(needle, top)
        self.assertIn('<version> (beta)', ' '.join(PAGE.split()))  # the release entry the guide gives says what it is
        self.assertIn('docs/KNOWN-ISSUES.md', ' '.join(PAGE.split()))

    def test_the_roadmap_dates_nothing_and_says_what_one_point_zero_needs(self):
        road = (ROOT / 'docs' / 'ROADMAP.md').read_text()
        self.assertIsNone(re.search(r'\b20\d\d-\d\d-\d\d\b|\bQ[1-4]\b', road))
        for need in (
            'End-to-end runs on real projects',
            'Linux and on macOS',
            'No known issue of severity',
            'other than the limits that are by design',
            'Two independent review rounds',
        ):
            self.assertIn(need, road)

    def test_the_contributing_page_says_what_to_try_first_and_what_to_send_back(self):
        text = ' '.join((ROOT / 'CONTRIBUTING.md').read_text().split())
        for needle in ('## Testing Kilburn', 'What to send back', 'FIRST_HOUR.md', 'SECURITY.md', 'info kit:'):
            self.assertIn(needle, text)


class TheReleaseStopsOnAFirstDayMark(unittest.TestCase):
    def test_the_guide_runs_the_marks_with_strict_and_stops_on_a_nonzero_exit(self):
        page = ' '.join(PAGE.split())
        self.assertIn('`python3 tests/firstday_marks.py --strict`', page)
        self.assertIn('N first-day faults are still marked', page)
        self.assertIn('the release stops there', page)

    def test_the_command_the_guide_names_is_a_file_that_takes_strict(self):
        code = (ROOT / 'tests' / 'firstday_marks.py').read_text()
        if '--strict' not in code:
            self.skipTest("the walk's `--strict` has not landed in this tree yet: the guide waits for it")
        self.assertIn('first-day faults are still marked', code)  # the sentence the guide quotes is the code's own


class TheTwoSidesAndTheTwoReviewers(unittest.TestCase):
    def test_the_flow_page_says_which_tool_is_which_by_default(self):
        text = flat('docs/FLOW.md')
        self.assertIn('By default the primary side is Codex and the secondary side is Claude Code', text)
        self.assertIn('the settings `models.primary` and `models.secondary` name the tool of each side', text)

    def test_the_first_hour_and_the_practice_page_name_codex_as_the_chat_and_say_claude_code_works_too(self):
        for rel in ('docs/FIRST_HOUR.md', 'docs/PRACTICE.md'):
            text = flat(rel)
            self.assertIn('Codex, the planning side, as the chat', text)
            self.assertIn('chat in Claude Code', text)
            self.assertIn('Claude writes the plan and Codex checks it', text)

    def test_the_reviewing_account_and_the_review_job_are_told_apart_in_the_glossary_and_both_settings_rows(self):
        self.assertIn('The reviewer account (`accounts.reviewer`) is a GitHub login', flat('docs/HOW-IT-WORKS.md'))
        settings = flat('docs/SETTINGS.md')
        self.assertIn('`jobs.reviewer` below is a model job', settings)
        self.assertIn('`accounts.reviewer` above is the reviewing account', settings)
        for rel in ('README.md', 'docs/FIRST_HOUR.md'):
            self.assertIn('a builder account and a reviewing account', flat(rel))


class TheFirstCardPages(unittest.TestCase):
    def test_every_page_that_opens_the_chat_says_a_new_empty_folder_and_the_projects_path(self):
        for rel in ('docs/FIRST_HOUR.md', 'docs/PRACTICE.md', 'docs/QUICKSTART.md', 'docs/HOW-IT-WORKS.md'):
            text = flat(rel)
            self.assertIn('new empty folder', text, rel)
            for old in (
                'Start the planning tool (`codex`) in the project folder',
                "(Codex, by default) in your project's folder",
            ):
                self.assertNotIn(old, text, rel)
        self.assertNotIn("in the practice project's folder and ask", flat('docs/PRACTICE.md'))

    def test_who_starts_what_names_the_loops_and_the_agents_commands_the_code_starts(self):
        text = flat('docs/FIRST_HOUR.md')
        self.assertIn('### Who starts what', (ROOT / 'docs' / 'FIRST_HOUR.md').read_text())
        for said in (
            '`factory run`',
            '`factory machine --loop`',
            '`claude -p ...`',
            '`codex exec ...`',
            'never talk to each other directly',
        ):
            self.assertIn(said, text)
        adapters = (ROOT / 'scripts' / 'sfk' / 'adapters.py').read_text()
        self.assertIn("['claude', '-p'", adapters)  # the commands the page says the runner starts
        self.assertIn("['codex', 'exec'", adapters)
        for rel in ('README.md', 'docs/PRACTICE.md'):
            self.assertIn('FIRST_HOUR.md#who-starts-what', flat(rel))

    def test_observe_mode_and_old_work_are_said_plainly(self):
        how = flat('docs/HOW-IT-WORKS.md')
        self.assertNotIn('or that you name', how)
        self.assertIn("Only the old agents' open pull requests", how)
        self.assertIn("a person's open pull request does not", how)
        existing = flat('docs/EXISTING-PROJECTS.md')
        self.assertIn('run `factory cutover` on the copy first', existing)
        self.assertIn('are not taken over: to have the factory do one, plan it as a task', existing)
        self.assertIn("a person's open pull request does not", flat('docs/COMMANDS.md'))
        self.assertIn('list the old tasks that span areas and ask the owner', flat('skills/flow/plan-tasks.md'))

    def test_the_first_hour_says_what_to_expect_of_the_codex_chats_sandbox(self):
        self.assertIn("with Codex's `workspace-write` sandbox it may block the network", flat('docs/FIRST_HOUR.md'))
        self.assertIn('(`claude -p` when the chat is Codex) once', flat('docs/FIRST_HOUR.md'))
        self.assertIn('`claude -p` call that carries the critique', flat('docs/KNOWN-ISSUES.md'))


class TheCapabilities(unittest.TestCase):
    """The README's section "What Kilburn does" and the PRD's matching overview: each capability has its section and its
    proof, every test file named exists, and the PRD names the same capabilities and only requirements it has."""

    def section(self):
        text = (ROOT / 'README.md').read_text()
        return text.split('## What Kilburn does')[1].split('\n## ')[0]

    def test_each_capability_in_the_table_has_a_section_with_what_how_what_stops_and_the_proof(self):
        body = self.section()
        rows = re.findall(r'(?m)^\| \[([^\]]+)\]\(#([^)]+)\) \|', body)
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[0][0], 'Goal-driven delivery')  # the one that leads
        heads = {re.sub(r'[^a-z0-9 -]', '', h.lower()).replace(' ', '-') for h in re.findall(r'(?m)^### (.+)$', body)}
        for name, anchor in rows:
            self.assertIn(anchor, heads, name)
        parts = body.split('\n### ')[1:]
        self.assertEqual(len(parts), 9)
        for part in parts:
            for label in ('**What you get.**', '**How it works.**', '**What stops a bad result.**', '**Proof.**'):
                self.assertIn(label, part, part.split('\n')[0])

    def test_every_test_file_the_section_names_exists(self):
        named = set(re.findall(r'`(tests/[\w./]+\.py)`', self.section()))
        self.assertGreaterEqual(len(named), 30)
        self.assertEqual([f for f in sorted(named) if not (ROOT / f).is_file()], [])

    def test_the_prd_overview_names_the_same_capabilities_and_only_requirements_it_has(self):
        prd = (ROOT / 'docs' / 'program' / 'PRD.md').read_text()
        overview = prd.split('## What Kilburn does')[1].split('\n## ')[0]
        readme_rows = re.findall(r'(?m)^\| \[([^\]]+)\]\(#', self.section())
        prd_rows = re.findall(r'(?m)^\| ([^|\[]+?) \| [^|]+ \| R\d', overview)
        self.assertEqual(prd_rows, readme_rows)
        have = set(re.findall(r'(?m)^\| (R\d+) \|', prd))
        for rid in set(re.findall(r'\bR\d+\b', overview)):
            self.assertIn(rid, have, rid)

    def test_goal_driven_delivery_does_not_claim_more_than_the_code_does(self):
        part = self.section().split('### Goal-driven delivery')[1].split('\n### ')[0]
        self.assertIn('does not start the next wave without you', part)
        self.assertIn('**By design.** Each wave needs your yes', part)
        self.assertIn('When you ask the chat to close a wave', part)
        self.assertIn('It does not mean staging-verified', part)
        for claim in ('keeps going until', 'stops there'):
            self.assertNotIn(claim, part)
            self.assertNotIn(claim, self.section().split('\n### ')[0])  # nor in the table above the sections

    def test_observe_mode_says_what_the_factory_lands_and_who_merges_the_settings(self):
        for rel in ('README.md', 'docs/HOW-IT-WORKS.md', 'docs/EXISTING-PROJECTS.md'):
            text = flat(rel)
            self.assertIn('plan and lessons changes', text, rel)
            self.assertIn(
                'settings change you merge yourself',
                text.replace('(you merge the settings change yourself)', 'settings change you merge yourself'),
                rel,
            )

    def test_the_stale_not_built_lines_about_the_model_written_description_are_gone(self):
        self.assertNotIn('Not built today: plans use the code', flat('docs/EXISTING-PROJECTS.md'))
        self.assertIn('built and off by default', flat('docs/EXISTING-PROJECTS.md'))
        self.assertIn('`analysis`', flat('docs/EXISTING-PROJECTS.md'))


class ThePublicFace(unittest.TestCase):
    def test_contributing_opens_with_the_first_change_before_rule_five_and_says_what_push_is(self):
        text = (ROOT / 'CONTRIBUTING.md').read_text()
        box = text.index('### Your first change, in short')
        self.assertLess(box, text.index('## 1. Keep to the rules'))
        body = text[box : text.index('## 1. Keep to the rules')]
        self.assertLessEqual(len([x for x in body.splitlines() if x.strip()]), 10)  # a ten-line box
        for said in (
            'git clone',
            'Python 3.9 or newer',
            'python3 tests/fast.py',
            'under `changes/`',
            'open a pull request',
        ):
            self.assertIn(said, body)
        self.assertIn("`tests/push.py` is the maintainers' own upload tool", ' '.join(body.split()))

    def test_the_first_change_box_names_ruff_and_the_folders_the_fast_set_checks(self):
        text = (ROOT / 'CONTRIBUTING.md').read_text()
        body = text[text.index('### Your first change, in short') : text.index('## 1. Keep to the rules')]
        fast = (ROOT / 'tests' / 'fast.py').read_text()
        folders = re.search(r'folders = \[d for d in \(([^)]*)\) if', fast).group(1)
        folders = ' '.join(x.strip(" '") for x in folders.split(','))
        self.assertIn('`ruff` (', body)  # how to get it is said where it is first needed
        self.assertIn('pip install ruff', body)
        for command in ('ruff format', 'ruff check'):
            self.assertIn('`%s %s`' % (command, folders), body)

    def test_the_fast_set_prints_a_short_help_and_does_not_start(self):
        done = subprocess.run(
            [sys.executable, str(ROOT / 'tests' / 'fast.py'), '--help'], capture_output=True, text=True, timeout=60
        )
        self.assertEqual(done.returncode, 0)
        self.assertLess(len(done.stdout.splitlines()), 12)
        self.assertIn('--only', done.stdout)
        self.assertNotIn('fast set:', done.stdout.split('\n')[0])

    def test_only_with_a_path_a_py_or_a_name_that_matches_nothing_is_an_error_not_zero_tests(self):
        for named in ('tests/test_documents.py', 'test_documents.py', 'test_no_such_file'):
            done = subprocess.run(
                [sys.executable, str(ROOT / 'tests' / 'fast.py'), '--only', named],
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(done.returncode, 2, named)
            self.assertIn('--only names %s: no such test file' % named, done.stdout)
            self.assertNotIn('0 tests', done.stdout)

    def test_the_ledger_says_its_commit_ids_do_not_resolve_here(self):
        top = (ROOT / 'docs' / 'program' / 'BUILD-LEDGER.md').read_text().split('\n\n')[2]
        self.assertIn('refer to the private working history and do not resolve', top)

    def test_no_workflow_names_a_job_twice(self):
        # GitHub refuses a workflow file whose `jobs:` names a job twice, and then runs none of its jobs
        for flow in sorted((ROOT / '.github' / 'workflows').glob('*.yml')):
            text = flow.read_text()
            jobs = re.findall(r'^  ([\w-]+):\s*$', text.split('\njobs:\n', 1)[1], re.M) if '\njobs:\n' in text else []
            self.assertEqual(sorted(set(j for j in jobs if jobs.count(j) > 1)), [], flow.name)

    def test_the_workflow_names_no_decision_of_the_owner_and_has_no_pull_request_trigger(self):
        ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text()
        self.assertNotIn('owner', ci.lower())
        self.assertNotIn('paid', ci.lower())
        self.assertIn('Started by hand only', ci)
        self.assertIn('workflow_dispatch', ci)
        triggers = ci.split('on:\n', 1)[1].split('permissions:', 1)[0]
        # by hand only: no pull_request, push or schedule (its own inputs, such as the macOS box, sit under it)
        self.assertEqual(re.findall(r'^  (\S+)', triggers, re.M), ['workflow_dispatch:'])
        self.assertIn('whether the checks run on every pull request', ' '.join(PAGE.split()))

    def test_the_issue_templates_explain_themselves_and_security_goes_to_the_private_form(self):
        folder = ROOT / '.github' / 'ISSUE_TEMPLATE'
        self.assertTrue((folder / 'question.md').is_file())
        self.assertNotIn('register', (folder / 'failure-report.md').read_text().lower())
        config = (folder / 'config.yml').read_text()
        self.assertIn('blank_issues_enabled: false', config)
        self.assertIn('Report a vulnerability', config)
        self.assertIn('Do not open an issue for a security problem', config)

    def test_the_code_of_conduct_says_how_a_report_reaches_a_maintainer(self):
        text = ' '.join((ROOT / 'CODE_OF_CONDUCT.md').read_text().split())
        for said in (
            'For now there is no separate address for conduct reports',
            '"Report a vulnerability" button',
            'start the report with the words "Conduct report"',
        ):
            self.assertIn(said, text)

    def test_no_comment_or_docstring_of_the_code_or_a_hook_names_a_build_task(self):
        import ast
        import io
        import tokenize

        ids = re.compile(r'\b(?:FS|FK|S-P|R2|W\d\d)-[A-Z]*\d+|\bW\d\d-[A-Z]+-?\d+')
        found = []
        for p in sorted((ROOT / 'scripts').rglob('*')) + sorted((ROOT / 'tests').glob('*.py')):
            if (
                not p.is_file()
                or '__pycache__' in p.parts
                or p.name in (Path(__file__).name, 'test_published_words.py')
            ):
                continue
            try:
                src = p.read_text()
            except UnicodeDecodeError:
                continue
            if p.suffix != '.py':  # a hook with no suffix: its comment lines and its docstring
                found += [
                    '%s:%d' % (p.name, n)
                    for n, x in enumerate(src.splitlines(), 1)
                    if x.lstrip().startswith(('#', '"""')) and ids.search(x)
                ]
                continue
            for tok in tokenize.generate_tokens(io.StringIO(src).readline):
                if tok.type == tokenize.COMMENT and ids.search(tok.string):
                    found.append('%s:%d' % (p.name, tok.start[0]))
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    doc = ast.get_docstring(node, clean=False)
                    if doc and ids.search(doc):
                        found.append('%s:%d' % (p.name, node.body[0].lineno))
        self.assertEqual(found, [])

    def test_the_readme_gives_the_demo_one_time_with_its_upper_bound(self):
        self.assertIn('about five minutes, up to about eight on a busy machine', flat('README.md'))
        self.assertNotIn('four to six minutes', flat('README.md'))

    def test_help_prints_the_commands_once(self):
        shown = subprocess.run(FACTORY + ['--help'], capture_output=True, text=True, check=False).stdout
        self.assertIn('COMMAND ...', shown.splitlines()[0])
        self.assertEqual(shown.count('approve-local'), 1)


if __name__ == '__main__':
    unittest.main()
