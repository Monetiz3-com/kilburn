"""0.9.2, group 2: what set-up and its neighbours print and leave behind. One test for each fault (KI-54, KI-61, KI-63,
KI-64, KI-65, KI-66), written first: each is marked `expectedFailure` with its id and the reason it fails today, so the
gate stays green and the test turns into an "unexpected success" the day the fault is fixed (whoever fixes it removes
the mark). Each has a control beside it that passes now and must keep passing: the same case where nothing is wrong.
The designs are in docs/program/BUILD-0.9.2-D.md (group 2, the outputs of set-up)."""

import itertools
import json
import re
import shutil
import tempfile
import unittest
import unittest.mock as mock
from collections import namedtuple
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import lookscan, namegroups
from freshstart import namecheck, older, uninstall
from management import copyroom
from onboarding import wizard
from secretshapes import strength
from setupguard import guard
from test_wizard import ANSWERS, setUpModule, tearDownModule  # noqa: F401  (the answers, and the set-up and tear-down)

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk.common import DEFAULTS, FactoryError

KEY_BLOCK = '-----BEGIN RSA PRI' + 'VATE KEY-----\nMIIabc\n-----END RSA PRI' + 'VATE KEY-----\n'
CONTROL_CHARS = re.compile(r'[\x00-\x08\x0b-\x1f\x7f]')


def set_up(root, **answers):
    """Set-up on an existing project, with the proof and the publishing as the wizard's own tests have them."""
    lines = []
    with mock.patch.object(wizard.setup, 'doctor', return_value=0):
        wizard.run(root, out=lines.append, answers=dict(ANSWERS, project='existing', **answers), env={})
    return lines


class TheListOfOlderSettings(unittest.TestCase):
    """KI-54: the list of the older install's settings that set-up changes prints a value as the program holds it."""

    def older_file(self, **values):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        (root / '.factory').mkdir()
        (root / '.factory' / 'config.json').write_text(json.dumps(dict({'repo': 'acme/widgets'}, **values)))
        sh('git', '-C', str(root), 'add', '-A')
        sh('git', '-C', str(root), 'commit', '-qm', 'an older install')
        return root

    def the_list(self, lines):
        """The lines under the heading of the list, up to the next line that is not one of its own."""
        head = next(i for i, x in enumerate(lines) if x.startswith('\nThese settings of the older file'))
        rows = []
        for x in lines[head + 1 :]:
            if not x.startswith('  ') or x.startswith('  -'):
                break
            rows.append(x)
        return rows

    def test_a_value_with_line_breaks_does_not_garble_the_list(self):
        root = self.older_file(test_cmd='make check\n\n\n', label='fac\x1b[31mtory')
        rows = self.the_list(set_up(root))
        got = [r for r in rows if r.startswith(('  test_cmd', '  label'))]
        self.assertEqual(len(got), 2, rows)  # both settings are listed
        for row in got:
            self.assertNotIn('\n', row)  # one setting, one line: the value's own breaks do not end it early
            self.assertFalse(CONTROL_CHARS.search(row), repr(row))  # and no escape sequence reaches the terminal
        self.assertFalse(rows[-1].endswith('\n'), repr(rows[-1]))  # nor does the list end in blank lines

    def test_control_plain_values_are_one_line_each_and_a_secret_is_not_shown(self):
        root = self.older_file(test_cmd='make check', owners=['someone'], tokens={'a': 'x'})
        rows = self.the_list(set_up(root))
        self.assertTrue([r for r in rows if r.startswith('  test_cmd: found make check, now ')], rows)
        self.assertTrue([r for r in rows if r.startswith('  owners: found ')], rows)
        self.assertTrue(all('\n' not in r for r in rows))
        secret = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6'
        said = older.changes({'test_cmd': 'echo ' + secret}, {'test_cmd': 'npm test'})
        self.assertNotIn(secret, '\n'.join(said))
        self.assertIn('looks like a secret', '\n'.join(said))

    def test_control_a_setting_that_does_not_change_is_not_listed(self):
        self.assertEqual(older.changes({'test_cmd': 'npm test'}, {'test_cmd': 'npm test'}), [])


class TheListForWhoeverAdministersGitHub(unittest.TestCase):
    """KI-61: the item of that list that names files as secrets names the first five by path, not the likely ones."""

    def project(self, files):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        sh('git', 'init', '-q', cwd=str(root))
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        sh('git', 'add', '-A', cwd=str(root))
        return root

    def test_the_few_that_look_real_are_named_before_the_many_that_only_have_a_credential_name(self):
        files = {'svc%02d/.env' % i: 'PORT=80\n' for i in range(12)}  # named by their file name alone, never read
        files['zz/deploy.txt'] = KEY_BLOCK  # a private key's text: the one that must be rotated first
        said = lookscan.tracked_said(self.project(files))[0]
        self.assertIn('zz/deploy.txt', said)

    def test_control_one_secret_is_named_and_a_clean_project_says_none(self):
        said = lookscan.tracked_said(self.project({'a/ok.py': 'x = 1\n', 'zz/deploy.txt': KEY_BLOCK}))[0]
        self.assertIn('zz/deploy.txt', said)
        self.assertNotIn('a/ok.py', said)
        self.assertFalse([x for x in lookscan.tracked_said(self.project({'a.py': 'x = 1\n'})) if 'look like' in x])

    def test_control_the_sentence_never_names_more_than_five_files(self):
        said = lookscan.tracked_said(self.project({'svc%02d/.env' % i: 'PORT=80\n' for i in range(12)}))[0]
        self.assertEqual(len(re.findall(r'svc\d\d/\.env', said)), strength.FIRST)
        self.assertIn('and 7 more', said)


class TheRefusedSetUp(unittest.TestCase):
    """KI-63: a set-up that GitHub refuses leaves `.git/kit-made.json`, which says the kit wrote files it took back."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        (self.root / 'x.py').write_text('x = 1\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        self.git = self.root / '.git'

    def files_of_git(self):
        return {str(p.relative_to(self.git)) for p in self.git.rglob('*') if p.is_file()}

    def refused(self):
        def boom(*a, **k):
            raise FactoryError('GitHub refused the branch')

        before, lines = self.files_of_git(), []
        with mock.patch.object(wizard.publishing, 'publish', boom):
            with mock.patch.object(wizard.setup, 'doctor', return_value=0):
                wizard.run(self.root, out=lines.append, answers=dict(ANSWERS, project='existing'), env={})
        self.assertTrue(any('PROBLEM GitHub refused the branch' in x for x in lines), lines[-3:])  # it was refused
        return before, '\n'.join(lines)

    def test_a_refused_set_up_leaves_nothing_in_git(self):
        before, said = self.refused()
        self.assertIn('Nothing in your project was kept', said)
        left = {x for x in self.files_of_git() - before if x != 'FETCH_HEAD'}
        self.assertEqual(left, set())  # today: {'kit-made.json'}, naming files that are not there

    def test_control_the_refused_run_leaves_none_of_its_other_files(self):
        before, _ = self.refused()
        after = self.files_of_git()
        for name in (
            'kit-setup-digest',
            guard.MARKER,
            guard.LOCK,
        ):  # the digest, the marker and the lock are taken back
            self.assertNotIn(name, after)
        self.assertFalse(list(self.root.glob('.factory/config.json')))  # and no file of the project
        self.assertEqual((self.git / 'info' / 'exclude').read_text().count('.factory/work/'), 0)
        self.assertEqual(self.files_of_git() - before - {'kit-made.json', 'FETCH_HEAD'}, set())

    def test_control_a_set_up_that_ends_well_keeps_the_record_uninstall_reads(self):
        set_up(self.root)
        record = json.loads((self.git / 'kit-made.json').read_text())
        self.assertIn('.factory/config.json', record['files'])


Usage = namedtuple('Usage', 'total used free')


class TheOneFigureForTheDisk(unittest.TestCase):
    """KI-64: set-up's first disk line reads the free space of the system's temporary folder, while the proof writes
    under `.git` of the project and doctor reads the project's own disk: two disks, two figures for one project."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        for i in range(3):  # about 3 MB of tracked files
            (self.root / ('big%d.bin' % i)).write_bytes(bytes([i + 1]) * 2**20)
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-qm', 'files')
        sh('git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main')  # doctor measures main, as origin has it

    def disks(self, project_mb, elsewhere_mb):
        here = self.root.resolve()

        def free(path):
            under = here == Path(path).resolve() or here in Path(path).resolve().parents
            return Usage(2**40, 0, (project_mb if under else elsewhere_mb) * 2**20)

        return mock.patch.object(copyroom.shutil, 'disk_usage', free)

    def the_free_figures(self):
        """(free MB in set-up's first line, in the proof's own line, in doctor's line), each as that code says it."""
        cfg = dict(DEFAULTS, parallel=2)
        with guard.session(self.root, 'set-up', lambda _: None):
            first = copyroom.first_lines(self.root)  # said before the first question: the proof's scratch is not made
            with guard.scratch():  # the proof's copies are made here: under .git of the project
                where = tempfile.gettempdir()
                proof = copyroom.numbers(self.root, where, 2, 'the proof of the gate', say=lambda _: None)[1]
        doctor = copyroom.doctor_lines(cfg, self.root)
        mb = lambda lines: [int(m) for m in re.findall(r'(\d+) MB (?:are )?free', ' '.join(lines))]  # noqa: E731
        return mb(first), proof, mb(doctor), where

    def test_set_up_and_doctor_say_the_free_space_of_the_one_disk_the_proof_writes_on(self):
        with self.disks(project_mb=4, elsewhere_mb=5):
            first, proof, doctor, where = self.the_free_figures()
        self.assertIn('.git', Path(where).parts)  # the proof's copies are on the project's disk
        self.assertEqual((first, doctor), ([proof], [proof]))  # today: ([5], [4]) beside the proof's 4

    def test_control_with_one_disk_the_three_agree(self):
        with self.disks(project_mb=5, elsewhere_mb=5):
            first, proof, doctor, _ = self.the_free_figures()
        self.assertEqual((first, doctor), ([5], [5]))
        self.assertEqual(proof, 5)

    def test_control_a_disk_that_holds_the_copies_says_nothing(self):
        with self.disks(project_mb=500, elsewhere_mb=500):
            first, _, doctor, _ = self.the_free_figures()
        self.assertEqual((first, doctor), ([], []))


class TheQuestionAboutNames(unittest.TestCase):
    """KI-65: the words that look like people or companies are said name by name in one line, however many."""

    def words(self, n):
        return ['Zorbix%dQ' % i for i in range(n)]

    def asked(self, n, root=None):
        left = namecheck.candidates(' '.join('Ask %s about it.' % w for w in self.words(n)))
        self.assertEqual(len(left), n)
        return namecheck.ask(left, 'abc123', {'repo': 'acme/widgets'}, root)

    def test_a_long_list_of_names_is_said_in_a_short_question(self):
        said = self.asked(400)
        self.assertLess(max(len(x) for x in said.splitlines()), 600)  # today one line of about 5,000 characters
        self.assertIn('400', said)  # the count is still said

    def test_control_a_few_names_are_said_whole_and_the_whole_list_is_kept_in_a_file(self):
        said = self.asked(5)
        for name in self.words(5):
            self.assertIn(name, said)
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        self.asked(400, root)
        kept = (root / namegroups.LIST_FILE).read_text()  # the owner can read every name there
        for name in self.words(400):
            self.assertIn(name, kept)

    def test_control_names_that_are_not_people_are_counted_and_not_named(self):
        links = ['https://docs.python.org/3/page%d' % i for i in range(30)]
        got = namegroups.groups(links, 'acme/widgets')
        self.assertEqual(list(got), ['public'])
        self.assertNotIn('page7', '\n'.join(namegroups.words(got)))


class TheListOfWhatTheKitMade(unittest.TestCase):
    """KI-66: `fresh uninstall` names any card with the label and any branch under `factory/`, with a command to close
    or delete it; the kit's own task branches are `task/...`, and its cards are those its own accounts opened."""

    def github(self, gh, cfg=None):
        cfg = dict(CFG, page_issue=7, repo='acme/widgets', **(cfg or {}))
        return uninstall.github(self.tmp, cfg, gh, {}, 'acme/widgets', 'main', itertools.count(1))

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.gh = FakeGitHub()
        self.gh.add_issue(7, '<!-- factory-page -->\npage', labels=('factory-page',))

    def cards(self, items):
        return [i for i in items if i.what.startswith('the open cards')]

    def test_a_card_nobody_of_the_kit_opened_is_not_listed_as_the_kits(self):
        self.gh.add_issue(31, 'A stranger wrote this and gave it the label', labels=('factory',), author='a-stranger')
        self.assertEqual(self.cards(self.github(self.gh)), [])  # today: 'the open cards (1)' with `gh issue close 31`

    def test_control_a_card_the_runner_opened_is_listed_with_its_close_command(self):
        self.gh.add_issue(32, 'A card of the kit', labels=('factory',), author=CFG['accounts']['runner'])
        got = self.cards(self.github(self.gh))
        self.assertEqual([i.what for i in got], ['the open cards (1)'])
        self.assertIn('gh issue close 32', got[0].undo)

    def test_control_no_card_no_line(self):
        self.assertEqual(self.cards(self.github(self.gh)), [])

    def test_an_owners_own_task_branch_with_a_persons_pull_request_has_no_delete_command(self):
        self.gh.open_pr(8, author='a-person')  # task/8, opened by a person: the owner's own
        self.gh.open_pr(9, author=CFG['accounts']['builder'])  # task/9, opened by the kit's builder
        self.gh.pushed.update({'task/8': {}, 'task/9': {}})  # both branches are on GitHub
        items = self.github(self.gh)
        text = ' '.join(i.undo for i in items if i.what.startswith('the task branches'))
        self.assertIn('task/9', text)
        self.assertNotIn('task/8', text)
        self.assertTrue(any('named like the kit' in i.what and not i.undo for i in items))  # said, with no command

    def test_control_a_page_issue_without_its_marker_is_a_look_not_a_close_command(self):
        self.gh.add_issue(7, 'a page of somebody else', labels=('factory-page',))
        page = [i for i in self.github(self.gh) if i.what.startswith('the page issue')]
        self.assertEqual([i.undo for i in page], [''])

    def local_branches(self, *names):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        for name in names:
            sh('git', '-C', str(root), 'branch', name)
        items = uninstall.listing(root, dict(CFG, repo='acme/widgets'), tempfile.mkdtemp(), None)
        return [i for i in items if 'branches' in i.what and i.where == 'project']

    def test_a_branch_of_the_owners_under_factory_is_not_named_and_a_task_branch_of_the_kit_is(self):
        got = self.local_branches('factory/mine', 'task/R-1-real')
        text = ' '.join(i.what + ' ' + i.undo for i in got)
        self.assertNotIn('factory/mine', text)  # today it is the one branch named
        self.assertIn('task/R-1-real', text)  # and the kit's own is never named

    def test_control_with_no_such_branch_there_is_no_line(self):
        self.assertEqual(self.local_branches(), [])
        self.assertEqual(self.local_branches('feature/x'), [])


if __name__ == '__main__':
    unittest.main()


class TheMarkerLinesOfAMasterDocumentGoBackWithARefusedSetUp(unittest.TestCase):
    """KI-63 (the reviewer's addition): a project's own docs/program/PRD.md gets two marker lines after the owner's
    typed yes; a refused set-up must take them back. Controls today: both exits do (a raised refusal and a
    returned one)."""

    def drive(self, patch, **answers):
        import sys

        from test_wizard import NINE, NineQuestions

        case = NineQuestions('run_')
        case.setUp()
        doc = Path(case.root) / 'docs' / 'program' / 'PRD.md'
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text('# Ours\n')
        sh('git', 'add', '-A', cwd=case.root)
        sh('git', 'commit', '-q', '-m', 'prd', cwd=case.root)
        runner, builder = FakeGitHub(), FakeGitHub()
        runner.add_issue(7, 'page', labels=('factory-page',))
        builder.create_branch('main', 'x')
        said = []
        with (
            _paths.real_owner_checks(),
            mock.patch.object(sys, 'stdin', mock.Mock(isatty=lambda: True)),
            mock.patch('builtins.input', lambda prompt='': 'yes'),
            patch,
        ):
            try:
                wizard.run(
                    case.root,
                    ask=lambda p='': '',
                    out=said.append,
                    answers=dict(NINE, **answers),
                    env={},
                    prove=lambda *a: [],
                    gh=(runner, builder),
                )
            except FactoryError:
                pass
        return doc.read_text(), said

    def test_a_refusal_that_returns_takes_the_two_lines_back(self):
        text, said = self.drive(mock.patch.object(wizard, 'config_problems', lambda *a, **k: ['a problem']))
        self.assertTrue(any('Added the two lines' in x for x in said), said)
        self.assertEqual(text, '# Ours\n')

    def test_a_refusal_that_raises_takes_the_two_lines_back(self):
        def refuse(*a, **k):
            raise FactoryError('interview refusal')

        text, said = self.drive(mock.patch.object(wizard, 'interview', refuse))
        self.assertTrue(any('Added the two lines' in x for x in said), said)
        self.assertEqual(text, '# Ours\n')

    def test_a_bad_repository_in_the_answers_after_the_yes_leaves_the_file_byte_for_byte(self):
        text, said = self.drive(mock.patch.object(wizard, 'WRITING', {'on': False}), repo='not a repository')
        self.assertTrue(any('Added the two lines' in x for x in said), said)  # the yes was typed and written
        self.assertEqual(text, '# Ours\n')


class TheRecordAndThePointerGoBackWithARefusedSetUp(unittest.TestCase):
    """KI-63 as built: the record in `.git` and the pointer of the origin's branch are the run's own rows."""

    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.git = self.root / '.git'

    def test_a_refused_set_up_after_a_good_one_leaves_the_good_ones_record_byte_for_byte(self):
        set_up(self.root)
        record = (self.git / 'kit-made.json').read_bytes()

        def boom(*a, **k):
            raise FactoryError('GitHub refused the branch')

        with (
            mock.patch.object(wizard.publishing, 'publish', boom),
            mock.patch.object(wizard.setup, 'doctor', return_value=0),
        ):
            wizard.run(self.root, out=lambda x: None, answers=dict(ANSWERS, project='existing', main='main'), env={})
        self.assertEqual((self.git / 'kit-made.json').read_bytes(), record)

    def test_the_pointer_is_put_back_when_the_run_is_refused_and_kept_when_it_ends_well(self):
        from freshstart import signscan

        pointer = self.git / 'refs' / 'remotes' / 'origin' / 'HEAD'
        pointer.unlink(missing_ok=True)
        with guard.session(self.root, 'set-up', lambda x: None, None, {}):
            signscan.keep_branch(self.root)
            self.assertTrue(pointer.exists())
            guard.undo()  # a refusal
        self.assertFalse(pointer.exists())
        with guard.session(self.root, 'set-up', lambda x: None, None, {}):
            signscan.keep_branch(self.root)
            guard.kept_yes()  # a good end
            guard.undo()
        self.assertTrue(pointer.exists())


class TheDiskFiguresRoundOneWay(unittest.TestCase):
    """KI-64 as built: one rounding for set-up's first line, the proof's refusal and doctor."""

    def test_the_need_of_an_exact_number_of_megabytes_is_the_same_in_every_reader(self):
        said = []
        need, _, _ = copyroom.room(3 * 2**20, tempfile.gettempdir(), 2, 'a test', said.append, refuse=False)
        self.assertEqual(need, copyroom.mb(3 * 2**20, 2))
        self.assertEqual(copyroom.mb(3 * 2**20), 4)  # a copy of exactly 3 MB takes 3 MB and one to spare

    def test_the_commit_measured_is_origins_main_when_it_is_there_else_head(self):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, str(tmp), True)
        self.assertEqual(copyroom.main_ref(root, {}), 'refs/remotes/origin/main')
        self.assertEqual(copyroom.main_ref(root, {'main': 'nonesuch'}), 'HEAD')


class AnOlderValueIsSaidAsOneCleanLine(unittest.TestCase):
    """KI-54 as built: `older.said` is the one reader of a value of an older settings file."""

    def test_breaks_become_spaces_a_control_character_is_escaped_and_nothing_ends_in_a_blank(self):
        self.assertEqual(older.said('make check\n\n\n'), 'make check')
        self.assertEqual(older.said('fac\x1b[31mtory'), 'fac\\x1b[31mtory')
        self.assertEqual(older.said('a\tb\r\nc'), 'a b c')

    def test_a_list_is_said_as_words_and_a_table_as_pairs(self):
        self.assertEqual(older.said(['someone', 'else']), 'someone, else')
        self.assertEqual(older.said({'where': 'x', 'image': 'y'}), 'where: x; image: y')

    def test_a_value_longer_than_the_room_is_cut_at_a_word_and_says_how_many_characters_were_left(self):
        got = older.said('word ' * 100, room=22)
        self.assertTrue(got.startswith('word word word word ... ('), got)  # cut at a word, not in the middle of one
        left = int(re.search(r'\((\d+) more characters\)', got).group(1))
        self.assertEqual(left, len(' '.join(['word'] * 100)) - len('word word word word'))
        self.assertLessEqual(len(older.said('x' * 500, room=40)), 80)


class TheFirstNamesAreSaidAndTheRestAreCounted(unittest.TestCase):
    """KI-65 as built: twelve names of a whole group, then how many more, and where all of them are."""

    def test_twelve_are_named_and_the_line_says_how_many_more_and_where_the_rest_are(self):
        names = ['Name%03d' % i for i in range(400)]
        line = namegroups.words({'people': names}, '.factory/work/names-asked.txt')[0]
        self.assertIn('Name011', line)
        self.assertNotIn('Name012', line)
        self.assertIn('and 388 more: all of them are in .factory/work/names-asked.txt', line)
        self.assertLess(len(line), 300)

    def test_the_repeated_check_says_the_same_short_thing(self):
        self.assertIn('and 388 more', namegroups.cut(['Name%03d' % i for i in range(400)]))
        self.assertEqual(namegroups.cut(['A', 'B']), 'A, B')


class TheFindsAreSaidByStrengthStrongestFirst(unittest.TestCase):
    """KI-61 as built: a value of a secret's shape, then a secret beside its name, then a file known by its name."""

    KINDS = {
        'zz/k.pem': 'a private key',
        'cfg/a': strength.WEAK[0],
        '.env': strength.NAMED,
        'svc/.env': strength.NAMED,
    }

    def test_each_tier_is_its_own_clause_in_order_and_says_what_to_do(self):
        found = sorted(self.KINDS, key=lambda n: strength.tier(self.KINDS[n]))
        said = strength.sentence(found, self.KINDS, 3, 9)
        self.assertLess(said.index('zz/k.pem'), said.index('cfg/a'))
        self.assertLess(said.index('cfg/a'), said.index('.env'))
        self.assertIn('rotated first', said)
        self.assertIn('were not opened', said)  # the files known by their name only

    def test_a_folder_that_holds_hundreds_is_named_once_with_its_count(self):
        names = ['cfg/f%03d.env.ts' % i for i in range(300)] + ['other.txt']
        self.assertEqual(strength.say(names), 'cfg/ (300 files), other.txt')

    def test_five_are_named_and_the_rest_are_counted(self):
        self.assertEqual(strength.say(['a%d' % i for i in range(8)]), 'a0, a1, a2, a3, a4 and 3 more')
