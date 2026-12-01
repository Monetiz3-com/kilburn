"""A first day on two real projects, simulated: a new home leaves out only real secrets and says why, the plan and
the record count alike, no list unpacks the project, and the yes carries out the plan of the look it was given."""

import re
import shlex
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import secretshapes
import test_w22_fs_21 as base
from freshstart import leaving, looking, newhome

from sfk import leaks

PW, SEC, SCHEME = 'pass' + 'word', 'sec' + 'ret', 'postgres' + '://'  # written in pieces: this file holds no such text
SOURCE = {
    'src/sign.ts': 'function sign(%s: Uint8Array) {\n  const %s: string = "";\n  user.%s = input;\n}\n' % (SEC, PW, PW),
    'README.md': 'Set `API_%s=<your-%s>` and `%s: string` in the env. See %sapp:${DB_PASS}@db/x\n'
    % (SEC.upper(), SEC, PW, SCHEME),
    'docker-compose.yml': 'services:\n  db:\n    environment:\n      DATABASE_URL: %sapp:${DB_PASS}@db:5432/app\n'
    % SCHEME,
    '.env.example': '%s=<change-me>\n%s=xxxxxxxx\n' % (SEC.upper(), PW.upper()),
}
REAL = {
    'keys/token.txt': 'GITHUB=' + 'ghp_' + 'aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3fG5',
    'conf/db.env': 'URL=%sapp:%s@db/x\n' % (SCHEME, 'Zq8xK2mV9pLr4'),
}


class Round(unittest.TestCase):
    def setUp(self):
        self.c = base.Carrying('test_a_wrong_typed_name_creates_nothing')
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)

    def plan(self):
        return looking.plan(self.c.root, base.Args(self.c.home), self.c.cfg)

    def test_names_types_placeholders_and_variables_are_not_secrets_and_the_source_is_copied(self):
        self.c.add(SOURCE)
        code, out, err = self.c.yes(self.c.name())
        self.assertEqual(code, 0, out + err)
        held = subprocess.run(['git', '-C', str(self.c.home), 'ls-files'], capture_output=True, text=True).stdout
        for path in SOURCE:
            self.assertIn(path, held, path)
        self.assertEqual(
            self.plan()['leave_out'], ['.factory/config.json', '.github/workflows/nightly.yml']
        )  # the kit's settings, the timed job

    def test_the_look_and_the_yes_list_the_same_paths_in_the_same_shape_and_order(self):
        import re

        self.c.add(dict(SOURCE, **REAL))
        look = looking.lists(self.plan())
        code, out, err = self.c.yes(self.c.name())
        self.assertEqual(code, 0, out + err)
        said = out.split('What is left out of the copy')[1].split('The old history')[0].split('\n')

        def shape(lines):  # the reason and the paths (with the kind beside a secret), without the counts
            return [
                re.sub(r' \(\d+ files[^)]*\)', '', x)
                for x in lines
                if x.startswith('  left out, ') or x.startswith('    ') and not x.startswith('     ')
            ]

        self.assertEqual(shape(look), shape(said))
        self.assertGreater(len(shape(look)), 4)

    def test_the_old_word_that_a_note_is_written_in_the_old_folder_is_gone_from_the_look(self):
        from freshstart import callwords

        self.assertNotIn('.factory/state', callwords.TOUCHED)
        self.assertIn('Nothing is written in the old folder', callwords.TOUCHED)

    def test_a_real_value_is_left_out_and_the_kind_is_said_beside_the_path_never_the_value(self):
        self.c.add(dict(SOURCE, **REAL))
        code, out, err = self.c.yes(self.c.name())
        self.assertEqual(code, 0, out + err)
        shown = out.split('What is left out of the copy')[0]
        self.assertIn(
            '    keys/token.txt (a GitHub, Anthropic, OpenAI or AWS key)\n', shown
        )  # the kind beside the path,
        self.assertIn('    conf/db.env (a password in an address)\n', shown)  # in the shape the yes uses
        self.assertNotIn('aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3fG5', out)
        self.assertNotIn('Zq8xK2mV9' + 'pLr4', out)
        self.assertIn(
            'keys/token.txt (a GitHub, Anthropic, OpenAI or AWS key)', out
        )  # and again, in the making's words

    def test_the_plan_counts_what_the_record_counts_and_the_master_document_is_said_to_be_moved(self):
        self.c.add(dict(REAL, **{'docs/program/PRD.md': '# master\n'}))
        p = self.plan()
        code, out, err = self.c.yes(self.c.name())
        recorded = newhome.record(self.c.home)[0]['left_out']
        moved = [x for x, c in recorded.items() if c == 'master']
        self.assertEqual(len(p['leave_out']) + len(moved), len(recorded))
        self.assertIn('is moved to docs/history/old-way/PRD.md: it is kept there as history', out)

    def test_no_word_calls_a_source_file_a_record_a_draft_or_tooling_the_look_named(self):
        self.c.add(dict(SOURCE, **REAL))
        code, out, err = self.c.yes(self.c.name())
        self.assertNotIn("the old process's records, drafts and tooling the look named", out)

    def test_the_look_lists_five_of_each_reason_and_a_count_and_the_yes_lists_them_whole(self):
        self.c.add(
            {'keys/k%d.txt' % i: 'T=' + 'ghp_' + 'aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3f%02d' % i for i in range(12)}
        )
        shown = '\n'.join(looking.lists(self.plan(), cap=5))
        self.assertIn('and 7 more', shown)
        self.assertEqual(sum(1 for x in shown.splitlines() if x.startswith('    keys/')), 5)
        self.assertEqual(sum(1 for x in looking.lists(self.plan()).__iter__() if x.startswith('    keys/')), 12)

    def test_making_the_list_unpacks_nothing_and_asks_git_for_no_archive(self):
        self.c.add(dict(SOURCE, **REAL))
        asked = []
        real = newhome.git

        def watching(root, *args):
            asked.append(args[0])
            return real(root, *args)

        with mock.patch.object(newhome, 'git', watching), mock.patch.object(newhome, 'unpack', side_effect=OSError):
            self.plan()
        self.assertNotIn('archive', asked)

    def test_a_programs_error_text_is_cut_to_a_few_cleaned_lines(self):
        big = mock.Mock(returncode=2, stderr='tar: bad \x1b[31mname\n' * 36000)
        with mock.patch.object(newhome, 'run', return_value=big), self.assertRaises(newhome.FactoryError) as e:
            newhome.unpack('x.tar', '/nowhere')
        self.assertLess(len(str(e.exception)), 500)
        self.assertNotIn('\x1b', str(e.exception))
        self.assertIn('and 35997 more lines', str(e.exception))

    def test_the_making_says_the_disk_it_needs_before_it_starts(self):
        code, out, err = self.c.yes(self.c.name())
        self.assertRegex(out, r'The copy needs about \d+ MB of free disk \(the files are \d+ MB\); \d+ MB are free\.')

    def test_the_value_rules_are_the_kits_own_and_held_to_their_places(self):
        self.assertEqual(len(leaving.NAMES), len(secretshapes.SHAPES))
        for i in leaving.BUILTIN:
            self.assertLess(i, len(leaks.BUILTIN_SECRETS))
            self.assertIsNone(leaks.BUILTIN_SECRETS[i].search(SOURCE['src/sign.ts']))
        self.assertEqual(leaving.value_secret(SOURCE['src/sign.ts'] + SOURCE['README.md']), '')

    def test_the_yes_carries_out_the_plan_of_the_look_and_refuses_another(self):
        look = self.c.look_next()
        name = shlex.split(look.split('\n')[0])[-1]
        self.assertEqual(name, self.c.name())
        self.assertIn('--folder %s' % self.c.home.resolve(), look)
        code, out, err = self.c.yes(self.c.name(), plan='in-place-0123456789')  # the other plan's name
        self.assertEqual(code, 1)
        self.assertIn('This is not the plan the look printed', err)
        self.assertFalse(self.c.home.exists())
        self.assertEqual(self.c.gh.repos, {})

    def test_a_yes_for_a_new_home_asks_about_the_records_first_and_says_what_to_do(self):
        with mock.patch.object(base.approvals, 'open_store', return_value=(None, None)):
            code, out, err = self.c.yes(self.c.name())
        self.assertEqual(code, 1)
        self.assertIn('Two ways: name a place now', err)
        self.assertIn('run `factory setup` in the old project once and merge its settings pull request', err)
        self.assertNotIn('Reading', out)  # before the look's heavy pass
        self.assertFalse(self.c.home.exists())

    def test_declining_the_checks_says_so_and_names_what_to_run_by_hand(self):
        self.c.add({'Makefile': 'test:\n\ttrue\n'})
        code, out, err = self.c.yes(self.c.name())  # the answer to that question is not a yes
        self.assertEqual(code, 0, out + err)
        self.assertIn('your answer to the question above was not yes', out)
        self.assertIn('To run them yourself, in the new folder: make test.', out)
        self.assertNotIn('you did not say yes', out)

    def test_each_long_step_says_what_it_is_doing_before_it_starts(self):
        code, out, err = self.c.yes(self.c.name())
        for words in ('Checking the repository name', 'Making the new private repository', 'Sending the files'):
            self.assertIn(words, out)
        self.assertLess(out.index('Making the new private repository'), out.index('private repository made'))
        self.assertLess(out.index('Sending the files'), out.index('pushed to'))

    def test_the_look_names_the_records_place_and_the_exact_command_only_when_main_names_none(self):
        text = self.c.look_next(whole=True)  # the records are named (set-up was run there): nothing more to say
        self.assertIn('Never touched: the old repository', text)
        self.assertNotIn('--records', text)
        with mock.patch.object(base.approvals, 'open_store', return_value=(None, None)):
            text = self.c.look_next(whole=True)
        self.assertIn('Never touched: the old repository', text)  # true as written: nothing is added there
        place = self.c.home.resolve().parent / '.factory-records' / self.c.home.name / 'approvals'
        self.assertIn('Your yes is kept in %s' % place, text)
        self.assertIn('--records %s --plan' % place, text)

    def test_the_kits_own_state_files_are_never_uncommitted_work_and_the_owners_own_are(self):
        note = self.c.root / '.factory' / 'state'
        note.mkdir(parents=True, exist_ok=True)
        (note / 'pushed-abc').write_text('x')
        (self.c.root / '.factory' / 'runs').mkdir(exist_ok=True)
        (self.c.root / '.factory' / 'runs' / 'r.log').write_text('x')
        out = []
        newhome.make(self.c.root, 'HEAD', self.c.home, (), (), out.append, ask=lambda q: 'c')  # 'c' would refuse
        self.assertFalse([x for x in out if 'Uncommitted work' in x], out)
        shutil.rmtree(self.c.home)
        (self.c.root / 'mine.txt').write_text('my own work')
        out = []
        with self.assertRaises(newhome.FactoryError):
            newhome.make(self.c.root, 'HEAD', self.c.home, (), (), out.append, ask=lambda q: 'c')
        self.assertTrue([x for x in out if 'Uncommitted work is NOT copied' in x and 'mine.txt' in x])
        self.assertFalse([x for x in out if 'pushed-abc' in x])

    def test_the_whole_list_goes_to_a_named_file_when_the_look_is_cut(self):
        self.c.add(
            {'keys/k%d.txt' % i: 'T=' + 'ghp_' + 'aB3dE5gH7jK9mN1pQ3sT5vW7yZ9bC1dE3f%02d' % i for i in range(12)}
        )
        text = self.c.look_next(whole=True)
        self.assertIn('and 7 more', text)
        self.assertRegex(text, r'all 14 paths, each with its reason, are in the file \S+-left-out\.txt')
        named = re.search(r'in the file (\S+-left-out\.txt)', text).group(1)
        listed = Path(named).read_text()
        self.assertEqual(Path(named).parent, self.c.root.parent)  # beside the answers file, the one place a look writes
        self.assertIn('  left out, tracked files that hold what looks like a secret', listed)  # with its reasons
        self.assertEqual(sum(1 for x in listed.splitlines() if x.startswith('    keys/')), 12)  # none cut


if __name__ == '__main__':
    unittest.main()
