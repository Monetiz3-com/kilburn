"""The size ceilings: one mechanism for the core and the packages beside it (adoption, codemap, commandline,
kitkeeping, maintainers, mapquery, onboarding, planning, readers, teampack).
Each ceiling is stated once, as a decision line in CONTRIBUTING.md rule 5: `- <name>: Ceiling decided: N lines, by
who, in when, because why.` This reads the four numbers from there, counts each folder, fails above its number, and
fails a number higher than the one main's CONTRIBUTING.md states for the same folder (a change may not edit its own
judge); a folder main does not list yet is a first landing, and its own number applies. Nothing here runs in a real
account."""

import re
import subprocess
import unittest
from pathlib import Path

import _paths  # noqa: F401  (finds the folders of code)

KIT = Path(__file__).resolve().parent.parent
FOLDERS = {
    'core': ('scripts/factory.py', 'scripts/sfk/**/*.py'),
    'adoption': ('scripts/adoption/**/*.py',),
    'codemap': ('scripts/codemap/**/*.py',),
    'commandline': ('scripts/commandline/**/*.py',),
    'kitkeeping': ('scripts/kitkeeping/**/*.py',),
    'maintainers': ('scripts/maintainers/**/*.py',),
    'mapquery': ('scripts/mapquery/**/*.py',),
    'onboarding': ('scripts/onboarding/**/*.py',),
    'planning': ('scripts/planning/**/*.py',),
    'prompting': ('scripts/prompting/**/*.py',),
    'teampack': ('scripts/teampack/**/*.py',),
    'readers': ('scripts/readers/**/*.py',),
    'reporting': ('scripts/reporting/**/*.py',),
    'management': ('scripts/management/**/*.py',),
    'inbox': ('scripts/inbox/**/*.py',),
    'modelchoice': ('scripts/modelchoice/**/*.py',),
    'analysis': ('scripts/analysis/**/*.py',),
    'infra': ('scripts/infra/**/*.py',),
    'pace': ('scripts/pace/**/*.py',),
    'circling': ('scripts/circling/**/*.py',),
    'setupguard': ('scripts/setupguard/**/*.py',),
    'secretshapes': ('scripts/secretshapes/**/*.py',),
    'protection': ('scripts/protection/**/*.py',),
    'freshstart': ('scripts/freshstart/**/*.py',),
    'chatstart': ('scripts/chatstart/**/*.py',),
    'monitoring': ('scripts/monitoring/**/*.py',),
    'brief': ('scripts/brief/**/*.py',),
    'agentguard': ('scripts/agentguard/**/*.py',),
    'reviewing': ('scripts/reviewing/**/*.py',),
    'hostos': ('scripts/hostos/**/*.py',),
    'namesearch': ('scripts/namesearch/**/*.py',),
    'plandecide': ('scripts/plandecide/**/*.py',),
    'releasing': ('scripts/releasing/**/*.py',),
    'rerun': ('scripts/rerun/**/*.py',),
    'readback': ('scripts/readback/**/*.py',),
    'goalcheck': ('scripts/goalcheck/**/*.py',),
    'depspecs': ('scripts/depspecs/**/*.py',),
    'planchange': ('scripts/planchange/**/*.py',),
    'evidencewords': ('scripts/evidencewords/**/*.py',),
    'projectasks': ('scripts/projectasks/**/*.py',),
    'lessons': ('scripts/lessons/**/*.py',),
    'hiddenproof': ('scripts/hiddenproof/**/*.py',),
}
_ENDS = r'(?=\n[ \t]*- \w+: Ceiling (?:decided|raised)|\n\d+\. |\Z)'
DECISION = re.compile(r'^[ \t]*- (\w+): Ceiling decided: (.*?)' + _ENDS, re.S | re.M)
RAISED = re.compile(r'^[ \t]*- (\w+): Ceiling raised: (.*?)' + _ENDS, re.S | re.M)
PARTS = re.compile(r'([\d,]+) lines,? by (.*?),? in (.*?),? because (.*?)\.?$')


def _rows(pattern, text):
    out = {}
    for name, body in pattern.findall(text or ''):
        m = PARTS.match(' '.join(body.split()))
        out[name] = (int(m.group(1).replace(',', '')), *m.groups()[1:]) if m else (0, '', '', '')
    return out


def decisions(text):
    """{name: (lines, by, when, why)} for each decision line a CONTRIBUTING.md states (a part left out reads as '')."""
    return _rows(DECISION, text)


def raises(text):
    """The same for each `Ceiling raised` line: the second line, kept beside the first, that a higher number needs."""
    return _rows(RAISED, text)


OLD_CORE = re.compile(r'has a ceiling of ([\d,]+) lines')


def ceilings(text):
    """{name: the ceiling in lines} a CONTRIBUTING.md states. Before this wording main states only the core's number,
    in the older words ("has a ceiling of N lines"): it is read as the core's until main has the decision lines."""
    out = {name: row[0] for name, row in decisions(text).items()}
    out.update({name: row[0] for name, row in raises(text).items() if all(str(x).strip() for x in row)})
    old = OLD_CORE.search(text or '')
    if old and 'core' not in out:
        out['core'] = int(old.group(1).replace(',', ''))
    return out


def count(name, root=KIT):
    """The lines of one folder's code, every line counted, in sub-folders too."""
    files = [p for pattern in FOLDERS[name] for p in sorted(root.glob(pattern))]
    return sum(len(p.read_text().splitlines()) for p in files)


def problems(tree_text, main_text):
    """Why a CONTRIBUTING.md's ceilings are not acceptable: one is missing, or one is higher than the number main states
    for the same folder. Where main states none for a folder, the tree's own applies."""
    here, there = decisions(tree_text), ceilings(main_text)
    here = {n: (v if n not in ceilings(tree_text) else ceilings(tree_text)[n], *v[1:]) for n, v in here.items()}
    out = [
        'CONTRIBUTING.md states the %s ceiling twice' % n
        for n in FOLDERS
        if len(re.findall(r'- %s: Ceiling decided' % n, tree_text or '')) > 1
    ]
    for name in FOLDERS:
        if name not in here:
            out.append('CONTRIBUTING.md states no ceiling for %s' % name)
        elif not all(str(x).strip() for x in here[name]):
            out.append('the decision line for %s is missing who, when or why' % name)
        elif name in there and here[name][0] > there[name]:
            out.append(
                'the %s ceiling here (%d) is higher than the one on main (%d): a change may not raise its own limit'
                % (name, here[name][0], there[name])
            )
    out += [
        'the Ceiling raised line for %s is missing who, when or why' % n
        for n, row in raises(tree_text).items()
        if not all(str(x).strip() for x in row)
    ]
    return out


def sequence(text, name):
    """The numbers of every `Ceiling decided` and `Ceiling raised` line of `name`, in the order the file has them: the
    decided one first, then each raise."""
    pattern = r'^[ \t]*- %s: Ceiling (?:decided|raised): ([\d,]+) lines' % re.escape(name)
    return [int(n.replace(',', '')) for n in re.findall(pattern, text or '', re.M)]


def first_stated(name, root=KIT):
    """The number each line of `name` (the decided one, then each raise) first had in this checkout's history: [] when
    no commit has the line yet, which is the first landing, whose own numbers apply. A line is first stated in the
    first commit that has it, so an edit of its number later is not what is read."""
    r = subprocess.run(
        ['git', '-C', str(root), 'log', '--reverse', '-S- %s: Ceiling' % name, '--format=%H', '--', 'CONTRIBUTING.md'],
        capture_output=True,
        text=True,
        check=False,
    )
    out = []
    for commit in r.stdout.split() if r.returncode == 0 else []:
        shown = subprocess.run(
            ['git', '-C', str(root), 'show', commit + ':CONTRIBUTING.md'], capture_output=True, text=True, check=False
        )
        out += sequence(shown.stdout, name)[len(out) :]
    return out


def history_not_checked(root=KIT):
    """The words that say the history could not be read ('' when it can): a shallow checkout does not hold the first
    commit of a line, so the number found would be a later one."""
    r = subprocess.run(
        ['git', '-C', str(root), 'rev-parse', '--is-shallow-repository'], capture_output=True, text=True, check=False
    )
    if r.returncode != 0:
        return 'NOT checked: there is no git history here'
    return 'NOT checked: this checkout holds a shallow history' if r.stdout.strip() == 'true' else ''


def grown(tree_text, first):
    """Why a package main does not list yet has a higher ceiling than the numbers first stated for it on this branch
    (`first`: {name: [the number of each of its lines, in order]}): a line was edited upward, the decided one or a
    raise, instead of followed by a line of its own that says who, when and why. A raise is allowed; a silent one is
    not, and neither is a second raise made by editing the first."""
    out = []
    for name, numbers in first.items():
        here = sequence(tree_text, name)
        for k, number in enumerate(numbers):
            if k < len(here) and here[k] > number:
                out.append(
                    'line %d of the %s ceiling was raised from %d to %d on this branch: a raise is a further line, '
                    '"%s: Ceiling raised: N lines, by, in, because", kept beside the others'
                    % (k + 1, name, number, here[k], name)
                )
    return out


def restated_higher(release_text, stood_text):
    """Why the block a release commit restates is not acceptable against the CONTRIBUTING.md of the commit it follows
    (`stood_text`): a release states each folder once, with no history of raises, at the next hundred above what the
    folder holds, and that number is never above the one that stood (the decided one, or its last raise)."""
    stood = ceilings(stood_text)
    return [
        'the release restates the %s ceiling at %d, above the %d that stood on the commit it follows: a release '
        'lowers a ceiling or keeps it, and a raise is a line of its own in an ordinary change'
        % (name, lines, stood[name])
        for name, lines in ceilings(release_text).items()
        if name in stood and lines > stood[name]
    ]


def without_ceiling_lines(text):
    """CONTRIBUTING.md with every `Ceiling decided` and `Ceiling raised` line taken out: what is left is the rules."""
    return re.sub(r'\n[ \t]*- \w+: Ceiling (?:decided|raised): .*?' + _ENDS, '', text, flags=re.S)


def parent_contributing(root=KIT):
    """CONTRIBUTING.md as the commit before this one has it, or '' when there is none."""
    r = subprocess.run(
        ['git', '-C', str(root), 'show', 'HEAD^1:CONTRIBUTING.md'], capture_output=True, text=True, check=False
    )
    return r.stdout if r.returncode == 0 else ''


def after_a_release(found, root=KIT):
    """What a failure of the first-number rule adds when this commit stands on a release commit that main does not
    have yet ('' otherwise): the release's one-line block reads as raises to every later commit until main states it,
    so the failure says what the commit is and what to do, and not only which lines look raised."""
    marker = Path(root) / 'docs' / 'program' / 'FREEZE'
    on_main = subprocess.run(
        ['git', '-C', str(root), 'show', 'refs/remotes/origin/main:docs/program/FREEZE'],
        capture_output=True,
        text=True,
        check=False,
    )
    if not found or not marker.is_file() or (on_main.returncode == 0 and on_main.stdout == marker.read_text()):
        return ''
    return (
        'this commit follows a release commit that main does not have yet. A release commit is the last commit of the '
        'branch a release lands from, and nothing is built on it: make the fix on the working branch and make the '
        'release commit again from the fixed commit (`factory ceilings --write`)'
    )


def not_checked(main_text):
    """The words that say a comparison with main did not happen, or '' when it did (the way the fast set's last line
    says the change notes were not checked): a checkout with no origin/main cannot hold a ceiling against main's."""
    return '' if main_text else 'NOT checked: there is no origin/main here'


def main_contributing():
    """CONTRIBUTING.md as main has it (`origin/main`), or '' when there is no such ref in this checkout."""
    for ref in ('refs/remotes/origin/main', 'origin/main'):
        r = subprocess.run(
            ['git', '-C', str(KIT), 'show', ref + ':CONTRIBUTING.md'], capture_output=True, text=True, check=False
        )
        if r.returncode == 0:
            return r.stdout
    return ''


def compared_with(root=KIT):
    """The words that say which main a comparison was made with: its commit and that commit's date, and that a main
    which has moved since is not here until it is fetched (the test never reaches the network itself)."""
    for ref in ('refs/remotes/origin/main', 'origin/main'):
        r = subprocess.run(
            ['git', '-C', str(root), 'log', '-1', '--format=%h %cs', ref], capture_output=True, text=True, check=False
        )
        if r.returncode == 0 and r.stdout.strip():
            sha, day = r.stdout.split()
            return 'compared with main at commit %s of %s; if main has moved since, run: git fetch origin main' % (
                sha,
                day,
            )
    return 'compared with no main: there is no origin/main here; run: git fetch origin main'


def said_with_main(found, root=KIT):
    """What a failed comparison with main says: the problems, then which main they were found against."""
    return '%s\n%s' % ('\n'.join(found), compared_with(root)) if found else ''


def one_more(text, name, lines):
    """`text` with the ceiling of `name` a line higher, on the line that carries it (the raised one if there is one)."""
    kind = 'raised' if name in raises(text) and ceilings(text)[name] == lines else 'decided'
    number = re.compile(r'(- %s: Ceiling %s: )%s' % (name, kind, '{:,}'.format(lines)))
    return number.sub(lambda m, n=lines + 1: m.group(1) + '{:,}'.format(n), text)


class Ceilings(unittest.TestCase):
    def test_every_folder_of_code_has_a_ceiling_to_be_held_to(self):
        found = {'core' if d == 'sfk' else d for d in _paths.CODE_FOLDERS}  # the core and every package beside it
        self.assertEqual(
            sorted(found), sorted(FOLDERS), 'a package under scripts/ with no ceiling, or a ceiling for none'
        )

    def test_each_folder_stays_within_the_ceiling_contributing_states_for_it(self):
        stated = ceilings((KIT / 'CONTRIBUTING.md').read_text())
        for name in FOLDERS:
            with self.subTest(folder=name):
                self.assertIn(name, stated, 'CONTRIBUTING.md has no decision line for %s' % name)
                self.assertLessEqual(count(name), stated[name], '%s has more lines than its ceiling' % name)

    def test_no_ceiling_is_higher_than_the_one_main_states(self):
        main = main_contributing()
        if not_checked(main):
            self.skipTest(not_checked(main))  # said, never a silent pass
        found = problems((KIT / 'CONTRIBUTING.md').read_text(), main)
        self.assertEqual(found, [], said_with_main(found))  # a failure says which main it was compared with

    def test_raising_each_ceiling_by_a_line_is_refused_against_the_real_main(self):
        main = main_contributing()
        if not_checked(main):
            self.skipTest(not_checked(main))
        stated = ceilings(main)
        self.assertIn('core', stated)
        self.assertLessEqual(set(stated), set(FOLDERS))  # a folder main does not list yet is a first landing
        for name, lines in stated.items():
            with self.subTest(folder=name):
                raised = one_more(main, name, lines)
                self.assertIn('the %s ceiling here' % name, ' '.join(problems(raised, main)))

    def test_a_checkout_with_no_main_says_it_did_not_check(self):
        self.assertEqual(not_checked(''), 'NOT checked: there is no origin/main here')
        self.assertEqual(not_checked(main_contributing() or 'main'), '')

    def test_raising_any_one_ceiling_by_a_line_without_main_agreeing_is_refused(self):
        main = (KIT / 'CONTRIBUTING.md').read_text()
        self.assertEqual(sorted(ceilings(main)), sorted(FOLDERS), 'all four are stated')
        for name, lines in ceilings(main).items():
            with self.subTest(folder=name):
                tree = one_more(main, name, lines)
                got = problems(tree, main)
                self.assertEqual(len(got), 1, got)
                self.assertIn('the %s ceiling here' % name, got[0])
        self.assertEqual(problems(main, main), [])
        lower = re.sub(r'(- core: Ceiling decided: )[\d,]+', r'\g<1>1', main)
        self.assertEqual(problems(lower, main), [])  # lowering passes
        self.assertEqual(problems(main, 'it is about 18,500 lines'), [])  # main lists none yet: the tree's own

    def test_the_core_number_main_states_in_the_older_words_is_still_the_one_that_binds(self):
        main_then = 'Its size has a ceiling of 21,500 lines, and the ceiling may only fall.'
        now = (KIT / 'CONTRIBUTING.md').read_text()
        tree = re.sub(r'^[ \t]*- core: Ceiling raised: .*?' + _ENDS, '', now, flags=re.S | re.M)  # as decided at first
        tree = re.sub(r'(- core: Ceiling decided: )[\d,]+', r'\g<1>21,500', tree)  # whatever a release made it since
        self.assertEqual(ceilings(main_then), {'core': 21500})
        self.assertEqual(problems(tree, main_then), [])
        raised = re.sub(r'(- core: Ceiling decided: )[\d,]+', r'\g<1>21,501', tree)
        self.assertIn('the core ceiling here (21501)', ' '.join(problems(raised, main_then)))
        if 'core' in raises(now):  # the owner's raise: held against a main that does not have its line, it is refused
            self.assertIn('the core ceiling here (%d)' % ceilings(now)['core'], ' '.join(problems(now, main_then)))

    def test_a_ceiling_stated_twice_is_refused_and_a_package_in_a_subfolder_is_counted(self):
        tree = (KIT / 'CONTRIBUTING.md').read_text()
        twice = tree.replace(
            '- kitkeeping: Ceiling decided:',
            '- adoption: Ceiling decided: 9 lines, by a, in b, because c.\n   - kitkeeping: Ceiling decided:',
        )
        self.assertIn('states the adoption ceiling twice', ' '.join(problems(twice, '')))
        import tempfile

        root = Path(tempfile.mkdtemp())
        (root / 'scripts' / 'kitkeeping' / 'sub').mkdir(parents=True)
        (root / 'scripts' / 'kitkeeping' / 'sub' / 'x.py').write_text('x = 1\n' * 5)
        (root / 'scripts' / 'kitkeeping' / 'y.py').write_text('y = 1\n' * 2)
        self.assertEqual(count('kitkeeping', root), 7)  # the file in the sub-folder counts too

    def test_a_new_package_is_held_to_the_first_number_stated_for_it_on_this_branch(self):
        words = history_not_checked()
        if words:
            self.skipTest(words)  # said, never a silent pass
        from test_ceilings_freeze import at_release

        text = (KIT / 'CONTRIBUTING.md').read_text()
        if at_release(KIT):  # a release restates each folder in one line with no history: the rule is held on the
            text = parent_contributing()  # commit it follows, so a release cannot wash a silent raise its parent made
        listed = ceilings(main_contributing())
        first = {n: first_stated(n) for n in FOLDERS if n not in listed}
        first = {n: v for n, v in first.items() if v}
        found = grown(text, first)
        self.assertEqual(found, [], after_a_release(found))

    def test_a_release_changes_nothing_in_the_rules_but_the_ceiling_lines(self):
        rule = (
            '5. x\n   words of a rule\n'
            '   - core: Ceiling decided: 500 lines, by us, in a review, because it was.\n'
            '   - core: Ceiling raised: 600 lines, by us, later, because it grew.\n6. y\n'
        )
        self.assertEqual(without_ceiling_lines(rule), '5. x\n   words of a rule\n6. y\n')  # only the lines go
        other = rule.replace('500 lines', '400 lines').replace(
            '   - core: Ceiling raised: 600 lines, by us, later, because it grew.\n', ''
        )
        self.assertEqual(without_ceiling_lines(other), without_ceiling_lines(rule))  # numbers and raises may change
        changed = rule.replace('words of a rule', 'other words')
        self.assertNotEqual(without_ceiling_lines(changed), without_ceiling_lines(rule))  # a rule's words may not
        from test_ceilings_freeze import at_release

        if not at_release(KIT):
            self.skipTest("NOT a release commit: docs/program/FREEZE does not name this commit's parent")
        now = without_ceiling_lines((KIT / 'CONTRIBUTING.md').read_text())
        self.assertEqual(now, without_ceiling_lines(parent_contributing()), 'a release rewrote words of the rules')

    def test_a_release_commit_restates_no_ceiling_above_the_one_that_stood(self):
        stood = (
            '   - core: Ceiling decided: 500 lines, by us, in a review, because it was.\n'
            '   - tools: Ceiling decided: 200 lines, by us, in a review, because it was small.\n'
            '   - tools: Ceiling raised: 500 lines, by us, in a later review, because it grew.\n'
        )
        line = '   - %s: Ceiling decided: %s lines, by us, in the release, because it held less.\n'
        self.assertEqual(restated_higher(line % ('core', '400') + line % ('tools', '500'), stood), [])  # lower, kept
        said = restated_higher(line % ('core', '500') + line % ('tools', '600'), stood)
        self.assertEqual(len(said), 1, said)
        self.assertIn('the tools ceiling at 600, above the 500 that stood', said[0])
        self.assertIn('the core ceiling at 501', ' '.join(restated_higher(line % ('core', '501'), stood)))
        from test_ceilings_freeze import at_release

        if not at_release(KIT):
            self.skipTest("NOT a release commit: docs/program/FREEZE does not name this commit's parent")
        found = restated_higher((KIT / 'CONTRIBUTING.md').read_text(), parent_contributing())
        self.assertEqual(found, [])

    def test_a_raise_of_a_new_package_needs_a_second_line_and_a_silent_edit_is_refused(self):
        import tempfile

        root = Path(tempfile.mkdtemp())
        env = dict(__import__('os').environ, GIT_AUTHOR_NAME='a', GIT_AUTHOR_EMAIL='a@a', GIT_COMMITTER_NAME='a')
        env['GIT_COMMITTER_EMAIL'] = 'a@a'

        def git(*a):
            subprocess.run(['git', '-C', str(root)] + list(a), check=True, capture_output=True, env=env)

        first = '5. x\n   - tools: Ceiling decided: 100 lines, by us, in the build, because it is small.\n6. y\n'
        git('init', '-q')
        (root / 'CONTRIBUTING.md').write_text(first)
        git('add', '.')
        git('commit', '-qm', 'one')
        self.assertEqual(history_not_checked(root), '')
        self.assertEqual(first_stated('tools', root), [100])
        self.assertEqual(first_stated('other', root), [])
        silent = first.replace('100 lines', '150 lines')
        self.assertEqual(grown(first, {'tools': [100]}), [])
        self.assertIn('was raised from 100 to 150', ' '.join(grown(silent, {'tools': [100]})))
        second = first.replace(
            '6. y', '   - tools: Ceiling raised: 150 lines, by us, in the next build, because it grew.\n6. y'
        )
        self.assertEqual(grown(second, {'tools': [100]}), [])
        # the raised line's number is held as the decided one is: a second raise is a third line, not an edit of it
        git('add', '.')
        (root / 'CONTRIBUTING.md').write_text(second)
        git('add', '.')
        git('commit', '-qm', 'two')
        self.assertEqual(first_stated('tools', root), [100, 150])
        edited = second.replace('150 lines', '200 lines')
        self.assertIn(
            'line 2 of the tools ceiling was raised from 150 to 200', ' '.join(grown(edited, {'tools': [100, 150]}))
        )
        third = second.replace(
            '6. y', '   - tools: Ceiling raised: 200 lines, by us, in a later build, because it grew again.\n6. y'
        )
        self.assertEqual(grown(third, {'tools': [100, 150]}), [])
        self.assertEqual(ceilings(second), {'tools': 150})
        self.assertEqual(ceilings(third), {'tools': 200})
        self.assertEqual(decisions(second)['tools'][0], 100)  # the first line is kept, not replaced
        bare = first.replace('6. y', '   - tools: Ceiling raised: 150 lines, by us, in the next build.\n6. y')
        self.assertIn('missing who, when or why', ' '.join(problems(bare, '')))
        self.assertEqual(ceilings(bare), {'tools': 100})  # a raise that says no why does not count

    def test_a_decision_line_missing_a_name_a_time_or_a_reason_is_refused(self):
        main = (KIT / 'CONTRIBUTING.md').read_text()
        no_line = re.sub(r'- kitkeeping: Ceiling decided:', '- kitkeeping: Ceiling decided (no):', main)
        self.assertIn('states no ceiling for kitkeeping', ' '.join(problems(no_line, '')))
        no_who = re.sub(r'(- adoption: Ceiling decided: [\d,]+ lines,\s+by\s+)the maintainers', r'\1 ', main)
        self.assertIn('missing who, when or why', ' '.join(problems(no_who, '')))


if __name__ == '__main__':
    unittest.main()
