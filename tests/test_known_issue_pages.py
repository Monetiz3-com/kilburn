"""The pages that say what a known issue leaves open say it as the code has it: each sentence about who is trusted is
held by the function that decides it, and each page that carries a sentence is read for it."""

import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from protection import shape

from sfk import common

ROOT = Path(__file__).resolve().parent.parent


def flat(rel):
    return ' '.join((ROOT / rel).read_text().split())


class Gh:
    def __init__(self, rows):
        self.rows = rows

    def statuses(self, sha):
        return self.rows


class TheReviewerTokenAndTheRequiredChecks(unittest.TestCase):
    def test_a_required_check_with_no_app_is_written_to_github_as_accepted_from_any_source(self):
        have = {'required_status_checks': {'strict': True, 'contexts': ['factory/gate']}}
        body = shape.put_shape(have)
        self.assertEqual(body['required_status_checks']['checks'], [{'context': 'factory/gate', 'app_id': -1}])

    def test_only_the_accounts_the_kit_names_are_believed_when_it_reads_who_posted_a_check(self):
        rows = [
            {'context': 'factory/gate', 'state': 'success', 'creator': {'login': 'Stranger'}},
            {'context': 'factory/gate', 'state': 'success', 'creator': {'login': 'the-merger'}},
            {'context': 'factory/gate', 'state': 'success', 'creator': None},
        ]
        said = list(common.made_by(Gh(rows), 'abc', 'factory/gate', {'the-merger'}))
        self.assertEqual([s['creator']['login'] for s in said], ['the-merger'])
        cfg = {'accounts': {'merger': 'the-merger', 'runner': 'the-runner'}}
        self.assertEqual(common.makers(cfg), {'the-merger', 'the-runner'})

    def test_the_status_pages_last_tested_time_shows_a_check_whoever_posted_it(self):
        from reporting import pagesays

        rows = [{'context': 'factory/main', 'creator': {'login': 'Stranger'}, 'created_at': '2026-12-02T10:00:00Z'}]
        self.assertEqual(pagesays.machine_time(Gh(rows), 'abc'), '2026-12-02T10:00:00Z')  # the page only informs

    def test_the_threat_model_the_known_issue_and_the_plan_say_what_still_trusts_one_token(self):
        text = flat('THREAT_MODEL.md')
        for needle in (
            "What still trusts one account's token.",
            "whoever holds the runner's or the merge job's account token can write one naming any family",
            'The full fix is the GitHub App planned for 0.10.0',
            'GitHub accepts it from any account with write access',
            "the kit's own landing and checks look at who posted a check",
            'only show a check, whoever posted it',
            "a green check posted by anyone with write access satisfies GitHub's rule;",
            "the kit's own landing path ignores it",
        ):
            self.assertIn(needle, text)
        row = [x for x in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines() if x.startswith('| KI-21 |')][0]
        row = ' '.join(row.split())
        self.assertIn('GitHub also accepts the required `factory/*` checks from any account with write access', row)
        self.assertIn("the kit's own landing and checks look at who posted them", row)
        self.assertIn('Give write access only to accounts you trust', row)
        plan = flat('docs/program/BUILD-PLAN-0.10.0.md')
        self.assertIn('GitHub accepts the required `factory/*` checks from any account with write access', plan)


class TheChecksWorkflowAndItsTrigger(unittest.TestCase):
    def test_the_workflow_starts_by_hand_reads_only_and_the_guide_says_what_each_trigger_costs(self):
        ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text()
        self.assertIn('on:\n  workflow_dispatch:\n', ci)  # by hand only: the guide's first choice is the shipped one
        self.assertNotIn('pull_request', ci.split('jobs:')[0].replace('# ', '#'))
        self.assertIn('permissions:\n  contents: read', ci)  # the guide says the run writes nothing
        text = flat('docs/PUBLISHING.md')
        for needle in (
            '**By hand, as shipped.** A pull request from someone you do not know gets no automatic checks',
            '**A `pull_request` trigger.** The checks start by themselves on every pull request',
            "GitHub's own setting for fork runs (Settings, Actions, General) decides whether the run waits",
            '**A `push` trigger as well.**',
            '**Do not use `pull_request_target`.**',
            '`permissions` is `contents: read`',
        ):
            self.assertIn(needle, text)
        row = [x for x in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines() if x.startswith('| KI-37 |')][0]
        self.assertIn('says how and what each choice costs', ' '.join(row.split()))


class TheConductReportAddress(unittest.TestCase):
    def test_both_files_say_what_a_reporter_does_when_the_private_button_is_not_there(self):
        security = flat('SECURITY.md')
        conduct = flat('CODE_OF_CONDUCT.md')
        self.assertIn(
            'open a public issue that says only that you have a security report and asks for a private way', security
        )
        self.assertIn(
            'open a public issue that says only that you have a conduct report and asks a maintainer for a private way',
            conduct,
        )
        self.assertIn('with no detail of what happened and no names; a maintainer will answer there with one', conduct)
        self.assertIn('with no detail of the problem and no names', security)
        self.assertNotIn('At version 0.9.0', conduct)
        for said in ('"Report a vulnerability" button', 'start the report with the words "Conduct report"'):
            self.assertIn(said, conduct)

    def test_the_publishing_guide_has_the_owner_check_both_files_and_answer_such_an_issue(self):
        text = flat('docs/PUBLISHING.md')
        self.assertIn('Both say what a reporter does if the button is not there', text)
        self.assertIn('will answer such an issue with a private way to send the report', text)
        row = [x for x in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines() if x.startswith('| KI-38 |')][0]
        self.assertIn('says how to ask a maintainer for a private way to send it', ' '.join(row.split()))


class TheToolOptionsTheGuardJudges(unittest.TestCase):
    SECTION = "What the guard judges in a tool's own options"

    def section(self):
        text = (ROOT / 'THREAT_MODEL.md').read_text()
        return ' '.join(text.split('## ' + self.SECTION)[1].split('\n## ')[0].split())

    def bullets(self):
        """{what the bullet is about: the set of words it holds in backticks}, from the page's four bullets."""
        import re

        text = (ROOT / 'THREAT_MODEL.md').read_text()
        body = text.split('## ' + self.SECTION)[1].split('\n## ')[0]
        out = {}
        for key, part in zip(('programs', 'loaders', 'files', 'envs', 'tools'), body.split('\n- **')[1:]):
            out[key] = set(re.findall(r'`([^`]+)`', part))
        return out

    def test_the_page_and_the_guards_tables_name_the_same_options_in_both_directions(self):
        import re

        from freshstart import deny

        page = self.bullets()
        loaders = set(deny.LOADERS.pattern.split('(?:')[1].split(')')[0].split('|'))
        files = set(deny.FILE_NAMES.replace('yarn-?path', 'yarn-path').split('|'))
        envs = set(re.search(r'\(\?P<n>(.*?)\)\\\+\?=', deny.LOADENV.pattern).group(1).split('|'))
        envs = {e for e in envs if re.fullmatch(r'[A-Z_0-9]+', e)}
        programs = set(deny.MANAGERS) | set(deny.PYTOOLS) | set(deny.GITOPTS) | set(deny.MAKEOPTS) | set(deny.JAVAPATHS)
        programs |= {'git', 'make', 'gmake', 'node', 'deno', 'python', 'ruby', 'perl', 'java', 'cargo', '-r'}
        # (what the page names that is not a table entry: the interpreters' own names and `-r`, the guard's one more
        # option for a compiler and for cmake, the config option, and the prefixes of the families of variables)
        self.assertEqual(page['programs'], programs)
        self.assertEqual(page['loaders'], loaders | {'--config', '-B', '-P', 'cmake'})
        self.assertEqual(page['files'], files | {'node', 'bun'})
        self.assertEqual(page['envs'], envs | {'DYLD_', 'npm_config_', 'pnpm_config_', 'yarn_config_'})
        from agentguard import tooloptions

        launchers = {(n + ' ' + v).strip() for n, v in tooloptions.RUNNERS}
        self.assertEqual(page['tools'], set(tooloptions.TABLE) | launchers | {'loader', 'agent_code_guard'})

    def test_taking_one_entry_out_of_the_page_or_out_of_the_code_is_seen(self):
        from freshstart import deny

        page = self.bullets()
        for word in ('bunx', 'uvx', '-p', 'NODE_OPTIONS'):
            group = 'envs' if word == 'NODE_OPTIONS' else 'programs'
            self.assertIn(word, page[group], word)  # the page holds it
            self.assertNotEqual(page[group] - {word}, page[group])  # so the page without it is a different set
        self.assertIn('bunx', deny.MANAGERS)
        self.assertIn('uvx', deny.PYTOOLS)
        self.assertIn('-p', deny.JAVAPATHS)
        self.assertIn('NODE_OPTIONS', deny.LOADENV.pattern)

    def test_the_page_says_the_rest_is_not_judged_by_design_and_where_to_read_the_list(self):
        page = self.section()
        for said in (
            'an option that is not on the list is not judged',
            'This is by design and is not planned to be built',
            'a tool that finds its own settings file by itself',
            "a compiler's settings file",
            "keep a tool's settings in the project's own commit",
        ):
            self.assertIn(said, page)
        row = [x for x in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines() if x.startswith('| KI-45 |')][0]
        self.assertIn('(../THREAT_MODEL.md#what-the-guard-judges-in-a-tools-own-options)', row)

    def test_a_loader_option_the_page_names_is_refused_and_one_it_does_not_is_not(self):
        from freshstart import deny

        self.assertTrue(deny.LOADERS.fullmatch('--require'))
        self.assertTrue(deny.LOADERS.fullmatch('-javaagent'))
        self.assertIsNone(deny.LOADERS.fullmatch('--verbose'))


SCOPE = ('0.9.x', '0.9.3', '0.9.4')  # the rows of the patch releases are tied to the tests; the later ones are not
BY_DESIGN = 'a limit the page states, with no fix to build; the words of the row are held by the page tests'
EXCEPTIONS = {  # open rows in scope that carry no expectedFailure mark, each with its reason
    **{
        ident: BY_DESIGN
        for ident in ('KI-3', 'KI-4', 'KI-5', 'KI-9', 'KI-16', 'KI-17', 'KI-18', 'KI-19', 'KI-21', 'KI-22')
        + ('KI-28', 'KI-37', 'KI-38', 'KI-42', 'KI-45')
    },
    'KI-8': 'fixed in part; what is left is a limit, not a fault a test could hold',
    'KI-23': 'fixed in part; what is left is a limit, not a fault a test could hold',
    'KI-43': 'fixed in part; what is left is a limit, not a fault a test could hold',
    'KI-75': 'narrowed and built, with no mark; a wave that names no goal check is still not checked',
    'KI-80': 'planned for 0.9.4, not started',
    'KI-85': 'planned for 0.9.4, not started',
    'KI-86': 'planned for 0.9.4, not started',
    'KI-87': 'planned for 0.9.4, not started',
    'KI-88': 'planned for 0.9.4, not started',
    'KI-89': 'planned for 0.9.4, not started',
    'KI-81': 'built in part (a tool named like a shell); the table of the other tools has no test written yet',
    'KI-82': 'the first real run, which no test can hold',
    'KI-83': 'planned for 0.9.4: the review-verdict limit is not in this release, and a test keeps the end unwritten',
    'KI-84': 'planned for 0.9.4: the order of protect --apply is a design change, and its limit is stated in the row',
}
FIXED_TESTS = {  # a Fixed row whose test does not carry its id: the file and the class that holds the fix
    'KI-79': ('test_b092_delivered.py', 'AnOddCardClockIsNotNegativeHours'),
}
UNLABELLED = {  # an expectedFailure with no id in it: the file, the test and why it has none
    ('test_w21_canary.py', 'test_a_product_that_forges_the_report_of_the_kits_test_is_the_open_case'): (
        'the open case of KI-11 and KI-29, held by the threat model'
    ),
}


def scan(lines, name):
    """What one test file says of the rows, from its lines: (marks, skipped, markless, ids). A mark is a line that
    starts with `@expectedFailure` or `@unittest.expectedFailure`; its id is read, whatever its case, from that line or
    the next; a skip next to an id is noted, and a mark with no id is listed by its test."""
    import re
    from collections import Counter

    marks, skipped, markless = Counter(), set(), []
    for n, line in enumerate(lines):
        near = line + ' ' + (lines[n + 1] if n + 1 < len(lines) else '')
        ids = ['KI-' + x for x in re.findall(r'KI-(\d+)', near, re.I)]
        if re.match(r'\s*@(?:unittest\.)?expectedFailure\b', line):
            if ids:
                marks.update(ids)
            else:
                after = lines[n + 1].strip() if n + 1 < len(lines) else ''
                markless.append((name, after[4:].split('(')[0]))
        elif re.match(r'\s*@(?:unittest\.)?skip(?:If|Unless)?\b', line):
            skipped.update(ids)
    ids = {'KI-' + x for x in re.findall(r'KI-(\d+)', '\n'.join(lines), re.I)}
    return marks, skipped, markless, ids


def read_tests():
    """The marks, the skips, the marks with no id and the ids named, over every test file but this one (it names the
    ids to hold the pages, not to test a fix)."""
    from collections import Counter

    marks, skipped, markless, carried = Counter(), set(), [], set()
    for path in sorted((ROOT / 'tests').glob('*.py')):
        if path.name == Path(__file__).name:
            continue
        m, s, ml, ids = scan(path.read_text(encoding='utf-8').splitlines(), path.name)
        marks.update(m)
        skipped |= s
        markless += ml
        carried |= ids
    return marks, skipped, markless, carried


def tie_problems(rows, found):
    """What is wrong in how the rows of the patch releases (planned 0.9.x, 0.9.3 or 0.9.4) stand against the tests: a
    Fixed row with a mark still on a test, or with no test that carries its id (or a named one); an open row with no
    mark and no named exception; a test skipped next to an id; a mark with no id and no named reason."""
    marks, skipped, markless, carried = found
    out = []
    for ident, cells in rows.items():
        if cells[5] not in SCOPE:
            continue
        fixed = cells[2].startswith('Fixed')
        if fixed and marks.get(ident):
            out.append(
                '%s says Fixed but %d test(s) carrying its id are still marked expectedFailure' % (ident, marks[ident])
            )
        if fixed and ident not in carried and ident not in FIXED_TESTS:
            out.append('%s says Fixed and no test carries its id, and it has no named test' % ident)
        if not fixed and not marks.get(ident) and ident not in EXCEPTIONS:
            out.append(
                '%s is open and no test carries its id as expectedFailure, and it has no named exception' % ident
            )
    out += ['%s is next to a skipped test' % ident for ident in sorted(skipped)]
    out += ['%s::%s is an expectedFailure with no id' % pair for pair in markless if pair not in UNLABELLED]
    return out


class TheRowsOfTheLargeProjectAndSetUpFixes(unittest.TestCase):
    FIXED = {
        'KI-50': 'opens no settings pull request when the files equal `main`',
        'KI-51': 'eight names that `main` does not hold are looked up in one run',
        'KI-53': "no longer names the factory's own spec pull request",
        'KI-54': 'each value as one clean line',
        'KI-56': 'a command that is given the version to publish, refuses a lower or a malformed one',
        'KI-57': 'no longer fails every run, because the names it looks up are asked of git in smaller groups',
        'KI-58': 'a name found only in a file over one megabyte is asked on a large `main` as it is on a small one',
        'KI-59': 'names the requirements it did not reach and says how to go on',
        'KI-60': 'says what it is doing',
        'KI-61': 'names the strongest finds first',
        'KI-62': 'set-up reads the files for deploy signs once',
        'KI-63': "leaves nothing of the kit behind in your project's `.git` folder",
        'KI-64': 'the free space of the one disk the proof writes on',
        'KI-65': 'says the first twelve names of a long group, then how many more and where all of them are',
        'KI-66': "names only cards that the kit's own accounts opened",
        'KI-67': 'leaves out a closed table row and a ticked item',
        'KI-68': "is the page's own command",
        'KI-69': 'refuses a blank `mode`',
        'KI-26': '`factory fresh uninstall --undo all` shows the list, asks one typed word',
        'KI-27': 'because a yes is for that exact plan',
        'KI-31': "judges a skill copy that another project's install wrote by what the copy says it is made from",
    }
    PART = {
        'KI-8': 'the finished report names each file left out, under its reason',
        'KI-23': 'more of the signs shared build servers set are read',
        'KI-43': 'is shown with the lines around the quote',
    }

    def rows(self):
        out = {}
        for line in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines():
            if line.startswith('| KI-'):
                cells = [c.strip() for c in line.strip('|').split(' | ')]
                out[cells[0]] = cells
        return out

    def test_each_fix_that_landed_says_fixed_in_the_release_and_what_the_tests_hold(self):
        rows = self.rows()
        for ident, words in self.FIXED.items():
            self.assertTrue(rows[ident][2].startswith('Fixed in 0.9.3: '), ident)
            self.assertIn(words, rows[ident][2], ident)

    def test_a_fix_that_landed_in_part_says_what_is_built_and_keeps_the_limit(self):
        rows = self.rows()
        for ident, words in self.PART.items():
            self.assertIn('Fixed in 0.9.3 in part: ', rows[ident][2], ident)
            self.assertIn(words, rows[ident][2], ident)
            self.assertFalse(rows[ident][2].startswith('Fixed'), ident)
        self.assertIn('does not tell a fake key in a test fixture from a real one', rows['KI-8'][2])
        self.assertIn('a server that sets none of them is not refused', rows['KI-23'][2])
        self.assertIn('your typed list of the tasks that are not done is the only check', rows['KI-43'][2])


class TheRowsAreTiedToTheMarksOfTheTests(unittest.TestCase):
    def rows(self):
        out = {}
        for line in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text(encoding='utf-8').splitlines():
            if line.startswith('| KI-'):
                cells = [c.strip() for c in line.strip('|').split(' | ')]
                out[cells[0]] = cells
        return out

    def test_the_page_stands_against_the_tests(self):
        self.assertEqual(tie_problems(self.rows(), read_tests()), [])

    def test_a_fixed_row_whose_test_still_carries_its_mark_is_seen(self):
        marks, skipped, markless, carried = read_tests()
        said = tie_problems(self.rows(), (dict(marks, **{'KI-71': 2}), skipped, markless, carried))
        self.assertEqual(len(said), 1)
        self.assertIn('KI-71 says Fixed but', said[0])

    def test_a_fixed_row_that_no_test_carries_and_that_names_none_is_seen(self):
        rows = dict(self.rows(), **{'KI-98': ['KI-98', '', 'Fixed in 0.9.3: x.', '', '', '0.9.3', '']})
        self.assertIn('KI-98 says Fixed and no test carries its id', ' '.join(tie_problems(rows, read_tests())))

    def test_the_named_tests_of_the_rows_that_have_none_exist(self):
        for ident, (name, cls) in FIXED_TESTS.items():
            source = (ROOT / 'tests' / name).read_text(encoding='utf-8')
            self.assertIn('class %s(' % cls, source, ident)
            self.assertTrue(self.rows()[ident][2].startswith('Fixed'), ident)

    def test_an_open_row_of_the_x_releases_with_no_mark_and_no_exception_is_seen(self):
        rows = dict(self.rows(), **{'KI-99': ['KI-99', '', 'Something open.', '', '', '0.9.x', '']})
        self.assertIn('KI-99 is open', ' '.join(tie_problems(rows, read_tests())))
        for ident, reason in EXCEPTIONS.items():
            self.assertTrue(reason, ident)
            self.assertFalse(self.rows()[ident][2].startswith('Fixed in'), ident)
            self.assertFalse(read_tests()[0].get(ident), ident)  # an exception with a mark would be needless

    def test_a_row_of_a_later_release_is_not_tied(self):
        rows = dict(self.rows(), **{'KI-97': ['KI-97', '', 'Something open.', '', '', '1.0', '']})
        self.assertEqual(tie_problems(rows, read_tests()), [])

    def test_the_scan_reads_a_lower_case_id_a_mark_with_no_id_and_a_skip_next_to_an_id(self):
        marks, skipped, markless, ids = scan(
            [
                '    @unittest.expectedFailure  # ki-71: lower case',
                '    def test_a(self):',
                '    @unittest.expectedFailure',
                '    def test_b(self):',
                '    @unittest.skip("KI-50: later")',
                '    def test_c(self):',
                '    @expectedFailure',
                '    # KI-12',
                '    def test_d(self):',
            ],
            'test_x.py',
        )
        self.assertEqual(dict(marks), {'KI-71': 1, 'KI-12': 1})
        self.assertEqual(skipped, {'KI-50'})
        self.assertEqual(markless, [('test_x.py', 'test_b')])
        self.assertEqual(ids, {'KI-71', 'KI-50', 'KI-12'})
        found = (marks, skipped, markless, ids)
        said = ' '.join(tie_problems({}, found))
        self.assertIn('KI-50 is next to a skipped test', said)
        self.assertIn('test_x.py::test_b is an expectedFailure with no id', said)


class TheRowsOfTheFixesThatLanded(unittest.TestCase):
    def rows(self):
        out = {}
        for line in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines():
            if line.startswith('| KI-'):
                cells = [c.strip() for c in line.strip('|').split(' | ')]
                out[cells[0]] = cells
        return out

    def test_each_fix_that_landed_says_fixed_in_the_release_and_what_it_does(self):
        rows = self.rows()
        said = {
            'KI-72': 'a card is judged `max_review_rounds` plus one times at most',
            'KI-70': 'shown to every review role, marked with whose words it is',
            'KI-73': 'no longer marks its card done',
            'KI-74': 'is accepted when it is started',
            'KI-76': 'the card is kept, and the rerun finds the open pull request and takes it on',
            'KI-77': "counts the runs of the wave's own cards",
            'KI-79': 'is shown in the report with no hours, not with negative ones',
        }
        for ident, words in said.items():
            what = rows[ident][2]
            self.assertTrue(what.startswith('Fixed in 0.9.3: '), ident)
            self.assertIn(words, what, ident)
            self.assertEqual(rows[ident][5], '0.9.3', ident)

    def test_the_row_of_the_edited_approved_task_says_what_is_fixed_the_risk_labels_included(self):
        what = self.rows()['KI-71'][2]
        self.assertTrue(what.startswith('Fixed in 0.9.3: an approved card is sent back when a requirement is added'))
        self.assertIn('when its must-not or undo line changes, or when its risk changes', what)
        self.assertIn('the card says which requirement, dependency or must-not line did it', what)
        self.assertIn('a task moved to another wave keeps its card and opens no second one', what)
        self.assertIn('A risk the wave adds to a task after its card opened is put on the card', what)
        self.assertIn('a risk the wave stops naming keeps its label and is said once on the card', what)
        self.assertIn('only an owner taking the label off releases its review', what)
        plan = flat('docs/program/BUILD-PLAN-0.10.0.md')
        self.assertIn('a risk label is added, never removed by the queue', plan)

    def test_the_wave_report_row_keeps_what_is_still_missing_and_says_what_the_report_now_shows(self):
        what = self.rows()['KI-75'][2]
        self.assertTrue(what.startswith("Narrowed in 0.9.3: when a wave's file names a `goal_check`"))
        self.assertIn('a wave that names no `goal_check` still reports closed', what)
        self.assertIn('met, missed or unknown', what)
        self.assertFalse(what.startswith('Fixed'))

    def test_the_doctor_line_for_old_done_cards_is_planned_for_the_next_patch_and_the_roadmap_lists_it(self):
        rows = self.rows()
        self.assertEqual(rows['KI-80'][5], '0.9.4')
        self.assertIn('nothing re-judges a card already done', rows['KI-80'][2])
        roadmap = flat('docs/ROADMAP.md')
        self.assertIn('## 0.9.4', (ROOT / 'docs' / 'ROADMAP.md').read_text())
        self.assertIn('Planned to close: KI-80, KI-83, KI-84, KI-85, KI-86, KI-87, KI-88, KI-89.', roadmap)
        self.assertIn('KI-79', roadmap)

    def test_the_publishing_guides_example_version_is_the_release_being_built(self):
        text = flat('docs/PUBLISHING.md')
        self.assertIn("this guide's examples say 0.9.3", text)
        self.assertIn('setversion.py 0.9.3', text)
        self.assertNotIn('setversion.py 0.9.2', text)


class TheHomeFolderTheScriptsAndTheGitLink(unittest.TestCase):
    def rows(self):
        out = {}
        for line in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().splitlines():
            if line.startswith('| KI-'):
                cells = [c.strip() for c in line.strip('|').split(' | ')]
                out[cells[0]] = cells
        return out

    def test_each_row_says_narrowed_in_the_release_and_keeps_what_the_guard_still_misses(self):
        rows = self.rows()
        for ident, said in {
            'KI-7': ('refused by its resolved path', 'on a Mac the comparison ignores case', '`/proc/<pid>/`'),
            'KI-35': (
                '`outside-script` in `agent_code_guard`',
                'the kind is off by default',
                'in another language',
            ),
            'KI-36': ('at any depth inside the work area', 'a pipe into tar', 'seen only through KI-1'),
        }.items():
            what = rows[ident][2]
            self.assertTrue(what.startswith('Narrowed in 0.9.3: '), ident)
            for words in said:
                self.assertIn(words, what, ident)
            self.assertFalse(what.startswith('Fixed'), ident)

    def test_the_extensions_the_row_names_are_the_ones_the_guard_reads(self):
        import re

        from agentguard import codeok

        row = self.rows()['KI-35'][2]
        named = set(re.findall(r'`(\.\w+)`', row))
        self.assertEqual(named, set(codeok.OUTSIDE_EXT))
        self.assertEqual(codeok.KINDS, ('inline', 'own-script', 'loader', 'container', 'outside-script'))
        from sfk import common

        self.assertEqual(common.DEFAULTS['agent_code_guard'], ['own-script'])  # the other four kinds are off by default

    def test_the_threat_model_names_the_loader_kind_and_the_tool_options_it_adds(self):
        text = flat('THREAT_MODEL.md')
        self.assertIn('when the `loader` kind of `agent_code_guard` is on', text)
        self.assertIn(
            'an inline `-c` or `-e` program is judged only when the `inline` kind of `agent_code_guard` is on', text
        )
        row = self.rows()['KI-45'][2]
        self.assertIn('When the `loader` kind of `agent_code_guard` is turned on (it is off by default)', row)


class TheGoalReplansSetting(unittest.TestCase):
    def row(self):
        line = [
            x for x in (ROOT / 'docs' / 'SETTINGS.md').read_text().splitlines() if x.startswith('| `goal_replans_max`')
        ]
        return ' '.join(line[0].split())

    def test_the_row_says_what_counts_what_does_not_and_the_two_choices(self):
        row = self.row()
        for said in (
            '(`replaces`, in the wave file)',
            'a card that ran out of attempts, a card closed by hand, '
            'a card closed as done without its change reaching `main`, a card you dropped',
            'Zero, the default, is no limit, and the highest allowed is fifty',
            'Stop opening new cards for a goal that has failed this many times, and ask you',
            'Counted, once for each card of the goal that did not land:',
            'Not counted: a card that is only waiting',
            'Allow one more try lets one more replacement open',
            'Drop the goal for good ends the goal',
            'to try the goal again, write a task without `replaces`, which is a new goal',
            'the queue prints a note when a new task repeats the title or the files of a task whose card failed',
        ):
            self.assertIn(said, row)

    def test_the_default_the_highest_and_the_page_items_words_are_the_codes(self):
        from sfk import common, queue

        self.assertEqual(common.DEFAULTS['goal_replans_max'], 0)
        self.assertEqual(common.AT_MOST['goal_replans_max'], 50)
        source = (ROOT / 'scripts' / 'sfk' / 'queue.py').read_text()
        self.assertIn('Goal %s has been tried %d times and has not landed', source)
        self.assertIn('Allow one more try, or drop the goal for good', source)
        self.assertIn('which is a new goal', source)
        self.assertTrue(queue)


class TheKnownIssuesOpeningHasNoVersionToGoStale(unittest.TestCase):
    def test_it_names_the_current_beta_and_no_number(self):
        first = (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text().split('\n\n')[2]
        self.assertIn('what is known to be wrong or not yet run for real in the current beta', first)
        import re

        self.assertIsNone(re.search(r'\b\d+\.\d+\.\d+\b', first.split('Each row says')[0]))


class TheHowItWorksPageAfterTheSecondRunTheReadBackAndTheGoalCheck(unittest.TestCase):
    def test_the_build_step_the_gate_step_and_the_plan_step_say_what_the_code_does_now(self):
        text = flat('docs/HOW-IT-WORKS.md')
        for said in (
            'a normal build of a task with paths is asked, in one extra read-only model run, to say what it relies on',
            '(the read-back, `readback`, on by default; not asked for a small or urgent card or again for a re-cut)',
            'a builder that names a place the code does not show is asked once more, ',
            'and then you choose to accept or drop',
            'the kit runs the acceptance tests a second time on its own, to catch a build that ends the run early',
            "For the engineer: the second run is in a fresh copy made from git's objects",
            'its result is read from a report file the kit chose, never from printed text',
            "`report`, the default, says in the grade's log what it would have refused and refuses nothing",
            'An acceptance line that names no test, no command in backticks and no `check: <name>`',
            'is said so on the page',
            '(`plan_acceptance`: `note`, the default)',
        ):
            self.assertIn(said, text)

    def test_the_defaults_the_page_names_are_the_codes(self):
        from sfk import common

        self.assertEqual(common.DEFAULTS['readback'], 'on')
        self.assertEqual(common.DEFAULTS['rerun'], 'report')
        self.assertEqual(common.DEFAULTS['plan_acceptance'], 'note')

    def test_the_goal_check_is_said_on_the_readme_the_how_it_works_page_and_the_roadmap(self):
        from goalcheck import passes
        from reporting import report_wave

        self.assertEqual(passes.RETRY_MINUTES, 30)
        self.assertTrue(report_wave)
        # the sentence the pages give for a wave with a measure and no goal check is the one the report prints
        import test_q092_report as q

        case = q.TheReportJudgesTheGoalApartFromTheWork('test_the_target_reached_says_met')
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.closed_wave()
        _, out = case.report(0.0, 12.0)
        printed = next(x for x in out if x.startswith('goal: '))
        said = printed[len('goal: ') :].rsplit(' met)', 1)[0]  # up to the verdict
        self.assertEqual(said, 'not checked by the kit (the measure says')
        readme = flat('README.md')
        self.assertIn('when the wave file names a `goal_check` (a journey and a deliberately wrong control)', readme)
        self.assertIn(said, readme)
        self.assertIn(said, flat('docs/HOW-IT-WORKS.md'))
        self.assertIn(said, flat('docs/COMMANDS.md'))
        self.assertIn(said, flat('docs/KNOWN-ISSUES.md'))
        self.assertNotIn('an independent check of the goal itself is planned for 0.9.3', readme)
        how = flat('docs/HOW-IT-WORKS.md')
        self.assertIn("When the wave file names a `goal_check`, the checks machine's own pass runs the journey", how)
        self.assertIn('the report shows that record for the current delivered version only', how)
        self.assertNotIn('no independent check of the goal is run', how)
        roadmap = flat('docs/ROADMAP.md')
        self.assertIn('built in 0.9.3 for a wave whose file names a `goal_check`', roadmap)
        self.assertNotIn('It is designed before it is built', roadmap)


class TheReviewAndTheReadBackOnTheRunnerAndHowItWorksPages(unittest.TestCase):
    def test_the_review_step_says_a_request_is_sent_back_only_when_it_names_a_blocker(self):
        how = flat('docs/HOW-IT-WORKS.md')
        for said in (
            'round, when it names a blocker: a `Blocker:` line with the requirement the card serves',
            'is not sent back and is not an approval: the same reviewer is asked once more to name a blocker',
            'a second one goes to you to accept or drop',
            'its remarks are kept as optional suggestions on one follow-up card',
            'With `plain_builds_checked_by_other_family` on, the other model family checks a plain build too',
        ):
            self.assertIn(said, how)
        runner = flat('docs/RUNNER.md')
        self.assertIn('a change request that names a blocker sends it back to build', runner)
        self.assertIn("first a read-only read-back run (the building side's model, as the reviewer account)", runner)
        self.assertIn(
            'the cards of one goal (a task and the tasks that `replace` it) have failed more often than it allows',
            runner,
        )

    def test_the_code_reads_a_blocker_line_the_way_the_pages_say(self):
        from reviewing import blockers

        text = (ROOT / 'scripts' / 'reviewing' / 'blockers.py').read_text()
        self.assertIn('20 lines at most', text)
        self.assertTrue(blockers)
        from sfk import common

        self.assertEqual(common.DEFAULTS['plain_builds_checked_by_other_family'], False)
        self.assertEqual(common.ROLES['readback'], ('secondary', 'reviewer'))


class TheReportCommandSaysWhichCheckJudgesTheGoal(unittest.TestCase):
    def test_the_commands_page_names_the_independent_check_and_the_measure_verdicts(self):
        text = flat('docs/COMMANDS.md')
        self.assertIn(
            'when the wave file names a `goal_check` and the checks machine has run it on the delivered version', text
        )
        self.assertIn('it says `verified`, `failed` or `awaiting evidence`', text)
        self.assertIn(
            'otherwise it says `goal: not checked by the kit (the measure says met)` (or `missed`, or `unknown`)', text
        )
        source = (ROOT / 'scripts' / 'reporting' / 'report_wave.py').read_text()
        self.assertIn('(the independent check on %s)', source)
        from planning import wavefacts

        self.assertEqual(
            {wavefacts.verdict({'before': 0.0, 'after': 1.0, 'target': '10'}), wavefacts.verdict({})},
            {'missed', 'unknown'},
        )


class TheNewRowsOfThePatchAfterThisOne(unittest.TestCase):
    def rows(self):
        out = {}
        for line in (ROOT / 'docs' / 'KNOWN-ISSUES.md').read_text(encoding='utf-8').splitlines():
            if line.startswith('| KI-'):
                cells = [c.strip() for c in line.strip('|').split(' | ')]
                out[cells[0]] = cells
        return out

    def test_the_token_row_says_what_is_exposed_what_the_kit_has_not_and_what_to_do(self):
        row = self.rows()['KI-85']
        what = row[2]
        for said in (
            "is visible to that chat's tool and to every program the tool starts,",
            'and nothing in the kit guards the chat',
            'The kit has no hidden prompt for a token and no key store of its own',
            'keeps the merge token out of it, but only as advice',
            'Related: KI-34, KI-21, KI-32 and KI-44',
        ):
            self.assertIn(said, what)
        self.assertEqual(row[5], '0.9.4')
        self.assertIn('never the merge token', row[4])
        scripts = ' '.join(p.read_text(encoding='utf-8') for p in (ROOT / 'scripts').rglob('*.py'))
        self.assertNotIn('import getpass', scripts)  # the kit has no hidden prompt
        from chatstart import precheck

        self.assertEqual(precheck.TOKEN_VARIABLES, ('GH_TOKEN', 'GITHUB_TOKEN'))

    def test_the_windows_row_and_the_call_cost_row_say_what_they_do_and_are_planned_for_the_next_patch(self):
        rows = self.rows()
        self.assertIn("the guard's refusal of a change of folder into the owner's home does nothing", rows['KI-86'][2])
        self.assertEqual(rows['KI-86'][5], '0.9.4')
        from hostos import account

        self.assertIn("'' when it has no entry", account.home.__doc__ or '')
        self.assertIn("asks GitHub for the pull requests on the card's three branches twice", rows['KI-87'][2])
        self.assertIn('grows with the square of the number of cards', rows['KI-87'][2])
        self.assertEqual(rows['KI-87'][5], '0.9.4')


class TheRetypeSentencesAreTheOnesSetUpPrints(unittest.TestCase):
    def test_each_sentence_the_guide_paraphrases_is_in_the_code(self):
        from freshstart import chatside

        text = flat('docs/FIRST_HOUR.md')
        self.assertIn('"%s"' % chatside.TYPE_YN, text)
        self.assertIn('n says nothing goes live here', chatside.TYPE_LIVE)
        self.assertIn('n says nothing here reaches a cloud or a server', chatside.TYPE_REACH)
        for both in (chatside.TYPE_LIVE, chatside.TYPE_REACH):
            self.assertIn('not sure counts as yes', both)
        self.assertNotIn('"Please type y or n."', text)


class TheHeldFirstHourSentences(unittest.TestCase):
    def test_the_questions_and_the_loop_the_account_count_and_the_plan_are_said_as_the_code_has_them(self):
        text = flat('docs/FIRST_HOUR.md')
        for said in (
            'pressing Enter alone does nothing: it says "Please type y or n" with what a no does there',
            '"Please type y or n (n stops set-up)."',  # chatside.TYPE_YN, pinned below with the other two
            'Type `yes`, `no` or, for the last two, `not sure`; not sure counts as yes',
            'then asks "Is this table right (y/n)" about the table of who runs what (answer `y`),',
            'then "Write it" (type `yes`)',
            'The kit is release RELEASE.',
            'a copy built from a branch has no tag, and then you give the commit instead',
            'This run uses two GitHub accounts: your own login and one more.',
            'The kit accepts two only in practice mode',
            'real work refuses it with "setup: with two accounts, real work needs an account for account two',
            'On a free organisation GitHub does not offer branch protection on a private repository',
            "this private repository's GitHub plan does not offer branch protection",
            'Until then the factory merges nothing by itself, because it needs the protection for that',
            'make the repository public (nothing real is in it), or move its organisation to a paid GitHub plan,',
            'then run the protect step again',
            'A card that waits only for you (your approval, an answer) does not keep it running',
            'Set-up answers the other settings (outside services, risky paths, the format command,',
            'from what it finds in the project, says them in its summary',
            'in about an hour for the run itself, once the accounts, their keys and the repository exist',
        ):
            self.assertIn(said, text)
        self.assertIn('three yes-or-no questions of the first hour', flat('docs/QUICKSTART.md'))

    def test_the_code_behind_those_sentences(self):
        from freshstart import chatside
        from onboarding import wizard

        from sfk import common

        self.assertEqual(
            chatside.TYPE_YN, 'Please type y or n (n stops set-up).'
        )  # the remote question: what n does is said
        asked = {'deploy_goes_live', 'destructive_reach', 'write', 'publish', 'builder', 'reviewer'}
        self.assertTrue(asked <= wizard.ASKED)
        self.assertFalse({'services', 'risk_paths', 'format_cmd', 'test_cmd'} & wizard.ASKED)
        source = (ROOT / 'scripts' / 'chatstart' / 'answers.py').read_text(encoding='utf-8')
        self.assertIn('real work needs an account for account two that is not the one you sign in with', source)
        from sfk import github

        self.assertIn('does not offer branch protection', github.NO_PROTECTION[1])
        self.assertIn('Make the repository public', github.NO_PROTECTION[2])
        self.assertIn('merges nothing by itself', github.NO_PROTECTION[2])
        self.assertEqual(common.DEFAULTS.get('machine_idle_minutes', 15), 15)  # the loop's own default is read at run


class TheFirstHourForTwoAccounts(unittest.TestCase):
    def test_the_guide_says_which_login_is_which_and_which_tokens_to_make_where(self):
        text = flat('docs/FIRST_HOUR.md')
        for said in (
            'This run uses two accounts in all: your own login (account two: it reviews, lands the work',
            'and one more account (account one, the builder)',
            'The extra account is account one, the builder; your own login is account two',
            'Set-up asks "Use two GitHub accounts, not three?": answer `y`',
            '`FACTORY_BUILDER_TOKEN` is made under account one, the extra account, for this repository only:',
            'Contents read and write, Pull requests read and write, Issues read and write, Metadata read.',
            '`FACTORY_REVIEWER_TOKEN` is made under your own login (account two) as a new fine-grained token',
            'with Contents read, Pull requests read and write, Issues read and Metadata read, and nothing else',
            "it is not `gh auth token`, which has your login's full power",
            'stops with "the reviewing key can do more than review" if it is wider',
            'The landing key is `FACTORY_MERGE_TOKEN`, set only in the two loop terminals of step 5',
            'and never in this terminal',
            'a GitHub review from your own login never counts as your approval',
            'press Enter to take your own login',
            'The repository question (is this the repository you mean) asks until you type `y` or `n`,',
            'and `n` stops set-up.',
            'you do not type them',
        ):
            self.assertIn(said, text)

    def test_the_permissions_and_the_words_are_those_of_the_two_accounts_page_and_the_code(self):
        two = flat('docs/TWO-ACCOUNTS.md')
        self.assertIn('Contents: read and write (it pushes `task/` branches)', two)
        self.assertIn(
            'Contents: read. Pull requests: read and write (a review is a write on a pull request). Issues: read.',
            two,
        )
        from freshstart import deploysigns
        from protection import twoaccounts

        from sfk import answers

        guide = flat('docs/FIRST_HOUR.md')
        self.assertIn(
            'Use two GitHub accounts, not three?',
            (ROOT / 'scripts' / 'protection' / 'keys.py').read_text(encoding='utf-8'),
        )
        self.assertIn(
            'the reviewing key can do more than review',
            (ROOT / 'scripts' / 'protection' / 'twoaccounts.py').read_text(encoding='utf-8'),
        )
        self.assertIn(deploysigns.TYPED, guide)  # "no, nothing goes live here"
        self.assertIn(answers.REACH_TYPED, guide)  # "no, nothing here reaches a cloud"
        self.assertIn(deploysigns.VOUCH, guide)
        self.assertTrue(twoaccounts)
        sources = ' '.join(p.read_text(encoding='utf-8') for p in (ROOT / 'scripts').rglob('*.py'))
        self.assertIn('--loaded', sources)
        self.assertIn("'--tool'", sources)


class TheAccountQuestionsInTheirOrder(unittest.TestCase):
    def test_the_guide_lists_the_account_questions_in_the_order_set_up_asks_them_with_the_answers_for_two(self):
        text = flat('docs/FIRST_HOUR.md')
        order = (  # the order set-up asks them when it can read the sign-in: test_wizard holds that order
            'names that must never appear in anything it posts',
            'which tool this chat is, `claude` or `codex`',
            'the GitHub name of the account the building AI uses: the extra account, account one',
            'the GitHub name of the second account, the one the reviewing AI uses: with two accounts, your own login',
            '"Use two GitHub accounts, not three?" (the default is `n`): answer `y` if you have exactly two accounts',
            'the name you will approve under: press Enter to take your own login',
            'practice or real work (this run: practice)',
            '"When a change is merged here, does anything build or go live by itself?"',
            'for a new project whose README does not yet say what it is for, one sentence about it',
            'at "Write it", the phrases you type yourself',
        )
        at = [text.index(x) for x in order]
        self.assertEqual(at, sorted(at))
        self.assertIn('set-up stops with "that login already has another role: each role needs its own account', text)
        self.assertIn('Two accounts are read from your sign-in and not asked: the account that lands work and', text)
        self.assertNotIn('a second reviewer for risky changes: `-`', text)  # never asked: the list must not offer it
        self.assertIn(
            'with two accounts your own login is the reviewing account and the account that lands work',
            text,
        )

    def test_the_order_the_default_and_the_refusals_are_the_codes(self):
        wizard = (ROOT / 'scripts' / 'onboarding' / 'wizard.py').read_text(encoding='utf-8')
        marks = [
            "The account or app that lands work (the machine's own identity",
            'The GitHub name of the account the builder AI uses.',
            'The GitHub name of the second account, the one the reviewing AI uses',
            "Second reviewer login for risky changes ('-' for none",
            "a('accounts_pool', keys.QUESTION, 'n', YES_NO)",
            'The GitHub name you are signed in with on this computer',
        ]
        at = [wizard.index(m.replace("\\'", "'")) for m in marks]
        self.assertEqual(at, sorted(at))
        from chatstart import answers
        from protection import keys, twoaccounts

        self.assertTrue(keys.QUESTION.startswith('Use two GitHub accounts, not three?'))
        self.assertTrue(twoaccounts.TOO_MUCH.startswith('the reviewing key can do more than review'))
        self.assertTrue(
            answers.ROLE_CLASH.startswith('that login already has another role: each role needs its own account')
        )
        accounts = (ROOT / 'scripts' / 'sfk' / 'accounts.py').read_text(encoding='utf-8')
        self.assertIn('the landing key is also the %s key: make a key of its own for landing', accounts)
        guide = flat('docs/FIRST_HOUR.md')
        self.assertIn('the landing key is also the reviewer key: make a key of its own for landing', guide)
        self.assertIn('machine: idle for N minutes, exiting', guide)
        self.assertIn(
            "'machine: idle for %d minutes, exiting'",
            (ROOT / 'scripts' / 'sfk' / 'machine.py').read_text(encoding='utf-8'),
        )


if __name__ == '__main__':
    unittest.main()
