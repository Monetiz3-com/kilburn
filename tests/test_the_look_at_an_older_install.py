"""The look at a project an older version of the kit set up: its lines are true about what the owner said, about a
copy that holds only part of the history, about what it could not read and about old instruction files."""

import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from freshstart import deploysigns, look, older, oldkeys, signscan, surfacenames
from test_page import commit as push_file
from test_w22_fs_35_look import look as run_look
from test_w22_fs_35_look import project

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk import surfacerules, words

TRAIN = {'approvers': ['someone'], 'squash_marks': [], 'verdict_authors': []}
OLDER = {
    'repo': 'acme/widgets',
    'local_origin': True,
    'mode': 'practice',
    'owner_approval': 'risk',
    'models': {},
    'acceptance_paths': ['tests/'],
    'acceptance_tests': ['tests/test_a.py'],
    'acceptance_test_cmd': 'pytest {path}',
    'grade_setup_cmd': 'pip install -e .',
    'accounts': dict(CFG['accounts']),
    'train': TRAIN,
}
TIMER = "on:\n  schedule:\n    - cron: '*/10 * * * *'\njobs: {}\n"
OLD_FILES = {'.factory/config.json': json.dumps(OLDER, indent=2), '.github/workflows/old.yml': TIMER, 'CLAUDE.md': 'x'}


def history_keys(kit):
    """Every name that was a key of the settings' defaults in any revision of the kit's history: the module's own
    `DEFAULTS` and the earlier generation's `DEFAULT_CONFIG`."""
    import ast

    earlier = 'scripts/factory' + 'kit/common.py'  # the generation before this one: its path is only history now
    where = ('scripts/sfk/common.py', 'scripts/factory.py', earlier, 'extras/' + 'leg' + 'acy/' + earlier)
    revs = subprocess.run(
        ['git', '-C', str(kit), 'log', '--all', '--format=%H', '--', *where], capture_output=True, text=True
    ).stdout.split()
    ask = ''.join('%s:%s\n' % (r, w) for r in revs for w in where)
    got = subprocess.run(['git', '-C', str(kit), 'cat-file', '--batch'], input=ask.encode(), capture_output=True).stdout
    out, pos = set(), 0
    while pos < len(got):
        head, _, rest = got[pos:].partition(b'\n')
        if head.endswith(b'missing'):
            pos += len(head) + 1
            continue
        size = int(head.split()[2])
        body = got[pos + len(head) + 1 : pos + len(head) + 1 + size]
        pos += len(head) + 1 + size + 1
        try:
            tree = ast.parse(body.decode('utf-8', 'replace'))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict):
                if any(getattr(t, 'id', '') in ('DEFAULTS', 'DEFAULT_CONFIG') for t in n.targets):
                    out |= {k.value for k in n.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
    return out


def main(root, *argv, gh=None, typed='no'):
    """(exit code, stdout, stderr) of one command in `root`, with no terminal and no real GitHub."""
    out, err, gh = io.StringIO(), io.StringIO(), gh or FakeGitHub()
    with (
        mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}),
        mock.patch('factory.GitHub', lambda *a, **k: gh),
        mock.patch('sfk.github.GitHub', lambda *a, **k: gh),
        mock.patch('builtins.input', typed if callable(typed) else lambda *a: typed),
        redirect_stdout(out),
        redirect_stderr(err),
    ):
        code = factory.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Older(unittest.TestCase):
    def older(self, settings=None, files=None):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        body = json.dumps(dict(OLDER, **(settings or {})), indent=2)
        for name, text in dict(OLD_FILES, **{'.factory/config.json': body}, **(files or {})).items():
            push_file(root, name, text, 1_800_000_000)
        return root


class TheDoor(Older):
    def test_the_look_runs_with_and_without_an_answers_file_and_names_the_key_as_part_of_the_older_install(self):
        root = self.older()
        code, text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})
        self.assertEqual(code, 0, text)
        self.assertIn('an older install of this kit: yes', text)
        self.assertIn('settings of the older install that this version does not know: train', text)
        code, text, err = main(root, 'fresh', '--look')  # asked at a terminal: the question is answered by `input`
        self.assertEqual(code, 0, err)
        self.assertIn('settings of the older install that this version does not know: train', text)

    def test_the_look_runs_where_the_key_is_one_an_older_version_wrote(self):
        root = self.older({'poll_minutes': 10})
        code, text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})
        self.assertEqual(code, 0, text)
        self.assertIn('does not know: train, poll_minutes', text)

    def test_the_look_names_at_most_five_unknown_settings_and_counts_the_rest(self):
        old = 'agent_cpus agent_pids wip_cap gates_on old_checks hosted_check'.split()
        root = self.older(dict.fromkeys(old, 1))
        text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})[1]
        self.assertRegex(text, r'does not know: (\w+, ){4}\w+ and 2 more')  # train and six more: seven
        self.assertNotIn('old_checks', text)

    def test_the_look_writes_nothing_with_such_a_file(self):
        root = self.older()
        before = (root / '.factory' / 'config.json').read_bytes()
        self.assertEqual(run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})[0], 0)  # the helper checks the tree
        self.assertEqual((root / '.factory' / 'config.json').read_bytes(), before)

    def test_every_other_command_is_still_refused_and_says_this_project_is_an_older_install(self):
        root = self.older()
        for argv in (['status'], ['plan', 'check'], ['adopt'], ['fresh', '--state', str(root)]):
            with self.subTest(argv):
                code, out, err = main(root, *argv)
                self.assertEqual(code, 1, out)
                self.assertIn('set up with an older version of the kit', err)
                self.assertIn('factory fresh --look', err)
                self.assertIn('train', err)
                self.assertNotIn('did you mean', err)

    def test_doctor_still_prints_its_findings_and_says_the_same_sentence(self):
        root = self.older()
        code, out, err = main(root, 'doctor')
        self.assertEqual(code, 1)
        self.assertIn('PROBLEM This project was set up with an older version of the kit', out)
        self.assertIn('factory fresh --look', out)
        self.assertGreater(out.count('PROBLEM'), 1)  # it goes on past this problem

    def test_a_folder_the_look_would_not_call_an_older_install_keeps_the_old_sentence(self):
        root = Path(tempfile.mkdtemp())  # no git: the look says "no history to read" and calls nothing older
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        Path(root, '.factory').mkdir()
        Path(root, '.factory', 'config.json').write_text(json.dumps(dict(OLDER, mian='x')))
        err = main(root, 'status')[2]
        self.assertIn('is not a setting the kit knows (did you mean main?)', err)
        self.assertNotIn('set up with an older version', err)

    def test_a_wrong_kind_of_setting_beside_the_unknown_key_is_refused_by_the_look_too(self):
        root = self.older({'parallel': 'many'})
        self.assertEqual(main(root, 'fresh', '--look')[0], 1)  # the look is no way in while something else is wrong
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(root)}):
            said = words.settings_unusable('train is not a setting the kit knows')
        self.assertNotIn('set up with an older version of the kit', said)


class TheUpgrade(Older):
    def yes(self, root, gh):
        gh.pushed.setdefault('main', {})['.factory/config.json'] = (root / '.factory' / 'config.json').read_text()
        said = root / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no', 'outside_wiring': 'no'}))
        looked = main(root, 'fresh', '--look', '--answers', str(said), gh=gh)[1]
        plan = looked.split('--plan ')[1].split()[0]  # the yes is for the plan of the look, whose line says it
        return main(root, 'fresh', '--yes', '--answers', str(said), '--plan', plan, gh=gh)

    def test_yes_leaves_the_unknown_key_out_keeps_the_old_file_beside_and_says_so_in_one_sentence(self):
        root, gh = self.older({'wip_cap': 1}), FakeGitHub()
        old = (root / '.factory' / 'config.json').read_text()
        code, out, err = self.yes(root, gh)
        self.assertEqual(code, 0, out + err)
        (files,) = [f for b, f in gh.pushed.items() if b.startswith('factory/setup')]
        new = json.loads(files['.factory/config.json'])
        self.assertNotIn('train', new)
        self.assertNotIn('wip_cap', new)
        self.assertEqual(new['repo'], 'acme/widgets')  # what this version knows is carried as it was
        self.assertEqual(new['acceptance_test_cmd'], 'pytest {path}')
        (copy,) = [f for f in files if f.startswith('.factory/config.json.older-')]
        self.assertEqual(files[copy], old)  # the owner can read exactly what was there
        self.assertIn('Left out of the new settings: train, wip_cap.', out)
        self.assertIn(copy, out)

    def test_the_yes_is_not_judged_by_the_old_files_values_and_says_to_run_set_up_next(self):
        root, gh = (
            self.older({'accounts': {}}),
            FakeGitHub(),
        )  # settings this version would refuse, in the file it upgrades
        code, out, err = self.yes(root, gh)
        self.assertEqual(code, 0, out + err)
        self.assertIn('Your settings were kept as they are. Run `factory setup` next', out)

    def test_right_after_set_up_the_yes_says_only_what_is_true_of_the_settings_pull_request_it_finds_open(self):
        from onboarding import publish

        root, gh = self.older(), FakeGitHub()
        gh.pushed.setdefault('main', {})['.factory/config.json'] = (root / '.factory' / 'config.json').read_text()
        known = {k: v for k, v in json.loads((root / '.factory' / 'config.json').read_text()).items() if k != 'train'}
        publish.open_settings_pr(gh, 'main', [('.factory/config.json', json.dumps(known) + '\n')], lambda *_: None)
        said = root / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no', 'outside_wiring': 'no'}))
        plan = main(root, 'fresh', '--look', '--answers', str(said), gh=gh)[1].split('--plan ')[1].split()[0]
        code, out, err = main(root, 'fresh', '--yes', '--answers', str(said), '--plan', plan, gh=gh)
        self.assertEqual(code, 0, out + err)
        self.assertIn("Set-up's settings pull request is open", out)
        self.assertNotIn('Run `factory setup` next', out)  # set-up was just run
        self.assertNotIn('Left out of the new settings: train', out)  # the pull request holds no such key

    def test_yes_on_a_file_with_no_unknown_key_says_nothing_of_it_and_adds_no_copy(self):
        root, gh = self.older(), FakeGitHub()
        (root / '.factory' / 'config.json').write_text(json.dumps({k: v for k, v in OLDER.items() if k != 'train'}))
        code, out, err = self.yes(root, gh)
        self.assertEqual(code, 0, out + err)
        (files,) = [f for b, f in gh.pushed.items() if b.startswith('factory/setup')]
        self.assertEqual([f for f in files if 'older-' in f], [])
        self.assertNotIn('Left out of the new settings', out)


class WhatTheOwnerSaid(Older):
    def deploying(self):
        return self.older(files={'deploy.sh': 'echo go\n'})

    def test_a_key_the_answers_file_does_not_hold_is_never_called_the_owners_answer(self):
        root = self.deploying()
        text = run_look(root, {'new_repo': 'yes'})[1]
        line = [x for x in text.splitlines() if 'a deploy wired outside' in x][0]
        self.assertIn('yes (not said: taken as not sure, so treated as yes)', line)
        self.assertNotIn('your answer', line)
        text = run_look(root, {'outside_wiring': 'no'})[1]
        self.assertIn('may be made: unsure (not said: taken as not sure, so treated as no)', text)

    def test_a_key_the_file_holds_is_the_owners_answer(self):
        text = run_look(self.deploying(), {'new_repo': 'yes', 'outside_wiring': 'no'})[1]
        self.assertIn('a deploy wired outside the repository: no (your answer)', text)
        self.assertIn('a new private repository may be made: yes (your answer)', text)

    def test_the_first_day_guide_and_the_set_up_skill_have_the_chat_ask_both_questions_and_write_both_keys(self):
        kit = Path(__file__).resolve().parent.parent
        for page in ('docs/FIRST-DAY.md', 'skills/flow/setup.md'):
            text = (kit / page).read_text()
            self.assertIn('`new_repo`', text, page)
            self.assertIn('`outside_wiring`', text, page)
            self.assertIn('outside the repository', text, page)


class WhatTheLookCouldNotRead(Older):
    def test_a_copy_that_holds_part_of_the_history_says_so_and_is_not_counted_as_one_commit(self):
        tmp, root = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for i in range(3):
            push_file(root, 'f%d.txt' % i, 'x', 1_800_000_000 + i)
        copy = Path(tmp) / 'shallow'
        sh('git', 'clone', '-q', '--depth', '1', 'file://%s' % (Path(tmp) / 'origin.git'), str(copy))
        text = run_look(copy, {'new_repo': 'no'})[1]
        line = [x for x in text.splitlines() if 'commits of history' in x][0]
        self.assertIn('only part of the history', line)
        self.assertNotRegex(line, r'history: 1 ')
        facts = look.shape(copy)[0]
        self.assertGreaterEqual(facts['commits'], 10**9)  # more than any number, as `older.commits` counts it

    def test_many_unread_files_are_five_names_and_a_count_and_files_that_are_not_text_are_a_group(self):
        signs = ['not read: p%d.png (not plain text)' % i for i in range(26)]
        signs += ['not read: big%d.json (it is longer than is read)' % i for i in range(7)] + ['x.sh']
        said = look.unread(signs)
        self.assertIn('26 files that are not text were not read', said)
        self.assertIn('not read: big0.json (it is longer than is read), not read: big1.json', said)
        self.assertIn('and 2 more', said)
        self.assertNotIn('p1.png', said)
        self.assertNotIn('x.sh', said)
        self.assertLess(len(said), 400)
        self.assertEqual(look.unread(['not read: a.png (not plain text)']), '1 file that is not text was not read')
        self.assertEqual(look.unread([]), '')

    def test_the_look_prints_that_line_for_a_project_with_many_pictures(self):
        pics = {'img/p%d.png' % i: 'deploy \0 kubectl apply' for i in range(12)}
        root = self.older(files=pics)
        sh('git', '-C', str(root), 'add', '-A')
        text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})[1]
        for line in (x for x in text.splitlines() if 'were not read' in x):
            self.assertLess(len(line), 600, line)
            self.assertNotIn('png (not plain text); not read: ', line)

    def test_doctor_lists_old_instruction_files_nobody_chose_about_by_whole_names_five_and_a_count(self):
        names = ['sub%d/CLAUDE.md' % i for i in range(9)]
        self.assertEqual(surfacenames.few(names), ', '.join(names[:5]) + ' and 4 more')
        self.assertEqual(surfacenames.few(names[:5]), ', '.join(names[:5]))
        said = surfacenames.found(names, 200_000)[0]
        self.assertIn('sub4/CLAUDE.md and 4 more', said)
        self.assertNotIn('sub5', said)
        root = self.older(files={n: 'rules' for n in names})
        cfg = dict(factory.load_config(root), agent_surfaces=[], surface_choice='')
        said = surfacerules.stop(cfg, root, 'refs/remotes/origin/main')
        self.assertRegex(said, r'CLAUDE\.md and \d+ more')
        self.assertNotRegex(said, r'CLAUDE\.m[^d]')


class WhatTheLookNamesFirst(Older):
    def test_a_very_large_project_gets_the_same_short_line_in_a_moment(self):
        signs = ['not read: p%d.png (not plain text)' % i for i in range(60000)]
        signs += ['not read: c%d.json (it is longer than is read)' % i for i in range(60000)]
        began = time.time()
        said = look.unread(signs)
        self.assertLess(time.time() - began, 3)  # one pass over each list, not one pass for each entry
        self.assertIn('60000 files that are not text were not read', said)
        self.assertIn('and 59995 more', said)
        self.assertLess(len(said), 400)

    def test_with_no_settings_and_an_old_way_of_working_the_sentence_names_the_look_as_the_first_step(self):
        tmp, root = project({'CLAUDE.md': 'rules', '.claude/settings.json': '{}'})
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        for argv, where in ((['status'], 2), (['adopt'], 2), (['doctor'], 1)):
            with self.subTest(argv):
                said = main(root, *argv)[where]
                self.assertIn('There are no settings in this folder yet', said)
                self.assertIn('Run `factory fresh --look` first', said)

    def test_with_no_settings_and_no_old_way_the_sentence_is_as_it_was(self):
        tmp, root = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        said = main(root, 'status')[2]
        self.assertIn('There are no settings in this folder yet', said)
        self.assertNotIn('factory fresh --look', said)


class WhatTheAnswersMean(Older):
    def test_must_stay_is_read_yes_no_or_not_sure_as_the_other_answers_are(self):
        root = self.older()
        for word, stays in (('yes', True), ('no', False), ('not sure', True), (True, True), (False, False)):
            with self.subTest(word):
                text = run_look(root, {'new_repo': 'yes', 'must_stay': word, 'outside_wiring': 'no'})[1]
                self.assertIn('the repository must stay: %s (your answer' % ('yes' if stays else 'no'), text)
        code, text = run_look(root, {'new_repo': 'yes', 'must_stay': 'maybe'})
        self.assertEqual(code, 1)  # a word it does not know is said, never read as yes

    def test_a_look_with_no_settings_says_set_up_first_and_the_yes_says_it_in_its_first_second(self):
        tmp, root = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        text = run_look(root, {'new_repo': 'no'})[1]
        self.assertRegex(
            text, r'Next: No settings are on this project yet, so first: factory setup\. Then: run the look'
        )
        with mock.patch('freshstart.looking.decide', side_effect=AssertionError('it read the project')):
            code, out, err = main(root, 'fresh', '--yes')
        self.assertEqual((code, 'run set-up first' in out), (1, True), err)

    def test_a_look_with_settings_keeps_its_next_line(self):
        text = run_look(self.older(), {'new_repo': 'no', 'outside_wiring': 'no'})[1]
        self.assertIn('Next: To stay in place with these duties: factory fresh --yes', text)


class TheFirstDayOfAnEmptyProject(Older):
    def empty(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        sh('git', 'init', '-q', '--bare', str(tmp / 'origin.git'))
        sh('git', 'init', '-q', str(tmp / 'project'))
        sh('git', '-C', str(tmp / 'project'), 'remote', 'add', 'origin', str(tmp / 'origin.git'))
        return tmp / 'project'

    def test_an_empty_project_with_an_empty_origin_is_a_new_project_with_a_real_next_step(self):
        text = run_look(self.empty(), {'new_repo': 'yes', 'project': 'new'})[1]
        self.assertIn('This is a new project', text)
        self.assertIn('a sign that something deploys: no', text)
        self.assertIn('Next: To start the project: factory setup', text)
        self.assertNotIn('say what this folder is', text)

    def hidden(self):
        """An empty folder whose origin lists nothing (every ref hidden) while it holds a deploying workflow."""
        root = self.empty()
        other = root.parent / 'other'
        sh('git', 'clone', '-q', str(root.parent / 'origin.git'), str(other))
        for name, text in {'.github/workflows/deploy.yml': 'on: push\njobs: {}\n'}.items():
            Path(other, name).parent.mkdir(parents=True, exist_ok=True)
            Path(other, name).write_text(text)
        sh('git', '-C', str(other), 'add', '-A')
        sh('git', '-C', str(other), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'a')
        sh('git', '-C', str(other), 'push', '-q', 'origin', 'HEAD:main')
        sh('git', '-C', str(root.parent / 'origin.git'), 'config', 'uploadpack.hideRefs', 'refs')
        # where `git init` names the first branch `main` the origin's HEAD is a commit, and is listed unless hidden
        sh('git', '-C', str(root.parent / 'origin.git'), 'config', '--add', 'uploadpack.hideRefs', 'HEAD')
        return root

    def signs(self, root, new=False):
        with signscan.fetching():
            return deploysigns.signs(root, {}, new)

    def test_an_origin_that_lists_nothing_is_nothing_to_read_only_on_the_owners_word_for_a_folder_with_no_file(self):
        root = self.hidden()
        self.assertIn(signscan.SHOWS_NO_BRANCH, self.signs(root))  # no word: not read, and said so
        self.assertEqual(self.signs(root, True), [])  # the owner said new; no file at all, nothing hidden
        sh(
            'git',
            '-C',
            str(root),
            '-c',
            'user.name=t',
            '-c',
            'user.email=t@t',
            'commit',
            '-q',
            '--allow-empty',
            '-m',
            'a',
        )
        self.assertIn(signscan.SHOWS_NO_BRANCH, self.signs(root, True))  # a commit here: not new

    def test_any_file_in_any_folder_ignored_or_not_makes_the_folder_not_new_and_is_named(self):
        for name, text in (
            ('.claude/hooks/ship.sh', 'gcloud run deploy x\n'),  # only a tool folder
            ('.factory/config.json', '{}'),  # only the kit's settings file
            ('deploy.sh', 'scp a b\n'),  # a file in git's private exclude file
            ('a/b/c/d.txt', 'x'),
        ):
            with self.subTest(name):
                root = self.hidden()
                Path(root, name).parent.mkdir(parents=True, exist_ok=True)
                Path(root, name).write_text(text)
                Path(root, '.git', 'info', 'exclude').write_text(name + '\n')
                said = self.signs(root, True)
                self.assertIn(signscan.SHOWS_NO_BRANCH, said)
                self.assertTrue(any('holds' in x and name.split('/')[0] in x for x in said), said)

    def test_the_owners_word_reaches_the_scan_only_from_the_answer_never_from_the_defaults(self):
        root, seen = self.hidden(), []
        real = signscan._tree
        with mock.patch.object(signscan, '_tree', lambda r, new=False: seen.append(new) or real(r, new)):
            run_look(
                root, {'new_repo': 'yes'}
            )  # the owner said nothing: the defaults say `project: new`, and do not count
            run_look(root, {'new_repo': 'yes', 'project': 'existing'})
            run_look(root, {'new_repo': 'yes', 'project': 'new'})
        from sfk.common import DEFAULTS

        self.assertEqual(DEFAULTS['project'], 'new')
        self.assertEqual([x for x in seen if x is True or x is False][:3], [False, False, True])

    def test_one_that_cannot_be_asked_is_still_not_read_and_the_look_takes_the_owners_word(self):
        root = self.empty()
        text = run_look(root, {'new_repo': 'yes', 'project': 'new'})[1]
        self.assertIn('This is a new project', text)
        self.assertIn('Next: To start the project: factory setup', text)
        sh('git', '-C', str(root), 'remote', 'set-url', 'origin', str(root.parent / 'nowhere.git'))
        self.assertTrue(any(x.startswith('not read') for x in self.signs(root, True)))

    def test_a_folder_that_is_not_under_git_names_git_init_before_set_up(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        text = run_look(root, {'new_repo': 'yes'})[1]
        self.assertRegex(text, r'Next: Run `git init` here yourself.*Then: To start the project: factory setup')

    def test_the_look_of_a_project_whose_settings_wait_for_their_merge_says_so_in_its_next_line(self):
        tmp, root = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'HEAD:factory/setup-1')
        self.assertRegex(run_look(root, {'new_repo': 'no'})[1], r'Next: The settings wait in the pull request.*Then: ')

    def test_the_yes_while_the_settings_pull_request_is_open_says_that_and_not_set_up_first(self):
        root = self.empty()
        origin = root.parent / 'origin.git'
        sh(
            'git',
            '-C',
            str(root),
            '-c',
            'user.name=t',
            '-c',
            'user.email=t@t',
            'commit',
            '-q',
            '--allow-empty',
            '-m',
            'a',
        )
        sh('git', '-C', str(root), 'push', '-q', 'origin', 'HEAD:main', 'HEAD:factory/setup-1')
        self.assertTrue((origin / 'refs' / 'heads' / 'factory').exists() or sh('git', '-C', str(origin), 'branch'))
        said = main(root, 'fresh', '--yes')[1]
        self.assertIn('settings wait in the pull request set-up opened', said)
        self.assertNotIn('run set-up first', said)


class TheSmallWords(Older):
    def test_an_empty_answers_file_says_what_was_not_said_for_each_key(self):
        text = run_look(self.older(), {})[1]
        self.assertIn(
            'a new private repository may be made: unsure (not said: taken as not sure, so treated as no)', text
        )
        self.assertNotIn('unsure (your answer)', text)

    def test_the_yes_with_no_terminal_does_not_send_the_owner_to_set_up(self):
        root = self.older()
        for argv in (['fresh', '--yes'], ['fresh', '--look']):
            with self.subTest(argv):
                code, out, err = main(root, *argv, typed=mock.Mock(side_effect=EOFError))
                self.assertEqual(code, 1)
                self.assertIn('--answers FILE', err)
                self.assertNotIn('set-up asks', err)

    def test_asking_a_remote_with_no_address_says_the_folder_has_no_remote(self):
        tmp, root = project()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        err = io.StringIO()
        with mock.patch.object(older, 'address', lambda r: ''), mock.patch('sys.stderr', err):
            err.isatty = lambda: True
            older.remote_head(root)
        self.assertIn('this folder has no remote', err.getvalue())
        self.assertNotIn('remote at  ', err.getvalue())


class TheDoorIsNarrow(Older):
    def test_only_a_name_on_the_list_of_removed_settings_is_an_older_installs_key(self):
        for key in ('agent_denny', 'AGENT_DENY', 'Mode', 'moed', 'adopt', 'allow'):  # misspellings and cuts: refused
            root = self.older({key: ['x']})
            for argv in (['fresh', '--look'], ['fresh', '--yes'], ['status']):
                with self.subTest(key, argv=argv):
                    code, out, err = main(root, *argv)
                    self.assertEqual(code, 1)
                    self.assertIn('%s is not a setting the kit knows' % key, err)
                    self.assertNotIn('set up with an older version of the kit', err)
        for key in ('gate_services_deadline_minutes', 'runner_login', 'RUNNER_LOGIN', 'poll_minutes'):  # older: passed
            with self.subTest(key):
                self.assertEqual(run_look(self.older({key: 1}), {'new_repo': 'no', 'outside_wiring': 'no'})[0], 0)

    def test_the_list_holds_no_setting_this_version_has_and_every_name_the_history_removed(self):
        from sfk.common import DEFAULTS

        self.assertEqual(sorted(k for k in oldkeys.NAMES if k in DEFAULTS), [])
        self.assertTrue(all(k == k.lower() for k in oldkeys.NAMES))
        kit = Path(__file__).resolve().parent.parent
        if (
            subprocess.run(
                ['git', '-C', str(kit), 'rev-parse', '--is-shallow-repository'], capture_output=True, text=True
            ).stdout.strip()
            != 'false'
        ):
            self.skipTest('this copy holds only part of the history')
        old = history_keys(kit)
        self.assertGreater(len(old), 40)
        self.assertEqual(
            sorted(k for k in old if k not in DEFAULTS and k != 'grade_wrapper' and k not in oldkeys.NAMES), []
        )

    def test_a_stamp_that_is_present_and_wrong_keeps_the_door_shut_with_the_sentence_for_a_hand_changed_file(self):
        root = self.older({'kit_setup': 'not the digest of this file'})
        for argv in (['fresh', '--look'], ['fresh', '--yes']):
            with self.subTest(argv):
                code, out, err = main(root, *argv)
                self.assertEqual(code, 1)
                self.assertIn('train is not a setting the kit knows', err)
                self.assertNotIn('set up with an older version of the kit', err)

    def test_names_are_escaped_cut_and_never_said_when_they_look_like_a_secret(self):
        secret = 'ghp_' + 'a1B2c3D4e5' * 4
        for key, said in (
            (secret, 'a setting whose name looks like a secret'),
            ('api_token_' + secret, 'a setting whose name looks like a secret'),
            ('\x1b[2Jscreen' + '_x' * 30, '\\x1b[2Jscreen'),
        ):
            for argv in (['status'], ['fresh', '--look'], ['fresh', '--yes']):
                with self.subTest(key[:12], argv=argv):
                    code, out, err = main(self.older({key: 1, 'train': 1}), *argv)
                    self.assertEqual(code, 1)
                    self.assertNotIn(secret, err + out)
                    self.assertNotIn('\x1b', err + out)
                    self.assertNotIn('x' * 41, err + out)
                    self.assertIn(said, err)

    def test_the_look_says_first_what_the_yes_would_refuse_except_for_the_upgrade_which_keeps_the_old_values(self):
        root = self.older({'accounts': {}})
        answers = {'new_repo': 'no', 'outside_wiring': 'no'}
        text = run_look(root, answers)[1]  # an older install: the upgrade is not judged by the file it is upgrading
        self.assertNotIn('would refuse', text)
        self.assertIn('Next: To stay in place with these duties: factory fresh --yes', text)
        with mock.patch.object(
            look, 'installed', lambda *a, **k: False
        ):  # the same settings of a project that is not an older install
            text = run_look(root, answers)[1]
        self.assertRegex(text, r'Next: The yes would refuse these settings \(.*accounts.*\): run set-up again.*Then: ')

    def test_a_dated_copy_never_overwrites_a_file_already_tracked_at_its_name(self):
        gh, root = FakeGitHub(), self.older()
        first = '%s.older-%s' % ('.factory/config.json', __import__('datetime').date.today())
        gh.pushed.setdefault('main', {})[first] = 'mine'
        gh.pushed['main']['.factory/config.json'] = (root / '.factory' / 'config.json').read_text()
        said = root / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no', 'outside_wiring': 'no'}))
        plan = main(root, 'fresh', '--look', '--answers', str(said), gh=gh)[1].split('--plan ')[1].split()[0]
        code, out, err = main(root, 'fresh', '--yes', '--answers', str(said), '--plan', plan, gh=gh)
        self.assertEqual(code, 0, out + err)
        (files,) = [f for b, f in gh.pushed.items() if b.startswith('factory/setup')]
        self.assertIn(first + '-2', files)
        self.assertNotIn(first, files)
        self.assertIn(first + '-2', out)

    def test_not_sure_for_must_stay_says_it_was_treated_as_yes(self):
        text = run_look(self.older(), {'new_repo': 'no', 'must_stay': 'not sure', 'outside_wiring': 'no'})[1]
        self.assertIn('the repository must stay: yes (your answer: not sure, treated as yes)', text)

    def test_doctor_says_the_older_install_once_naming_the_keys(self):
        root = self.older({'poll_minutes': 10})
        out = main(root, 'doctor')[1]
        self.assertEqual(out.count('set up with an older version of the kit'), 1)
        self.assertIn('train, poll_minutes', out)

    def test_a_settings_file_with_a_byte_order_mark_is_read(self):
        root = self.older()
        path = root / '.factory' / 'config.json'
        path.write_bytes(b'\xef\xbb\xbf' + path.read_bytes())
        code, text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})
        self.assertEqual(code, 0, text)
        self.assertIn('an older install of this kit: yes', text)


class TheMarkOnMain(Older):
    def test_a_settings_file_on_main_that_begins_with_a_byte_order_mark_is_read_by_the_one_reader(self):
        import base64

        from adoption import adopt
        from onboarding import publish

        from sfk.github import GitHub

        body = b'\xef\xbb\xbf' + json.dumps(OLDER).encode()
        got = {'type': 'file', 'content': base64.b64encode(body).decode(), 'sha': 'x'}
        builder = GitHub('acme/widgets', 'token')
        sent, said = [], []
        with (
            mock.patch.object(GitHub, 'api', lambda self, *a, **k: got),
            mock.patch.object(publish, 'open_settings_pr', lambda b, main, files, out, own=None: sent.append(files)),
        ):
            self.assertEqual(builder.file_on('main', '.factory/config.json')[0][0], '{')
            adopt.write_settings({'main': 'main'}, self.older(), builder, {'mode': 'real'}, said.append, (), ('train',))
        self.assertEqual(said, [])
        self.assertEqual(json.loads(sent[0][0][1])['mode'], 'real')
        self.assertNotIn('train', json.loads(sent[0][0][1]))


class TheSentencesAboutNames(Older):
    def test_beside_an_old_name_or_one_within_two_edits_the_sentence_suggests_no_current_name(self):
        for key in ('poll_minutes', 'poll_minute', 'pol_minutes', 'POLL_MINUTES'):
            with self.subTest(key):
                root = self.older({key: 5, 'agent_denny': 1})  # the second is refused: the old name is shown beside it
                err = main(root, 'status')[2]
                self.assertIn('%s is not a setting the kit knows (an older version of the kit wrote it)' % key, err)
                self.assertNotIn('rollback_minutes', err)
        err = main(self.older({'agent_denny': 1}), 'status')[2]
        self.assertIn('agent_denny is not a setting the kit knows (did you mean agent_deny?)', err)  # still suggested

    def test_the_dated_copy_is_the_old_file_byte_for_byte_a_byte_order_mark_included(self):
        gh, root = FakeGitHub(), self.older()
        text = '\ufeff' + (root / '.factory' / 'config.json').read_text()
        gh.pushed.setdefault('main', {})['.factory/config.json'] = text
        said = root / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no', 'outside_wiring': 'no'}))
        looked = main(root, 'fresh', '--look', '--answers', str(said), gh=gh)[1]
        plan = looked.split('--plan ')[1].split()[0]
        code, out, err = main(root, 'fresh', '--yes', '--answers', str(said), '--plan', plan, gh=gh)
        self.assertEqual(code, 0, out + err)
        (files,) = [f for b, f in gh.pushed.items() if b.startswith('factory/setup')]
        (copy,) = [f for f in files if '.older-' in f]
        self.assertEqual(files[copy].encode(), text.encode())

    def test_a_long_random_name_and_a_key_shape_without_a_boundary_are_not_said(self):
        from sfk.common import shown_key

        hidden = 'a setting whose name looks like a secret'
        for name in (
            'f' * 8 + '0123456789abcdef' * 2,  # hex
            '123e4567-e89b-12d3-a456-426614174000',  # a UUID
            'Zm9vYmFyMTIzNDU2Nzg5MA',  # base64 with digits, no word
            'my_aws_AKIAIOSFODNN7EXAMPLE_for_prod',  # the cloud key shape, joined by underscores, words about it
            'x9K2mQ7vB4nT1zR8wL3pD5',  # mixed digits through letters
        ):
            with self.subTest(name):
                self.assertEqual(shown_key(name), hidden)
        for name in ('gate_services_deadline_minutes', 'runner_login', 'poll_minutes', 'train'):
            self.assertEqual(shown_key(name), name)


class ANestedKey(Older):
    LINE = '%s inside %s is not a setting the kit knows; it is kept as it is and does nothing'

    def project(self, nested):
        root = self.older(nested)
        path = root / '.factory' / 'config.json'
        body = {k: v for k, v in json.loads(path.read_text()).items() if k != 'train'}  # no older key: doctor goes on
        path.write_text(json.dumps(body))
        sh('git', '-C', str(root), 'commit', '-qam', 'settings', '--author=t <t@t>')
        return root

    def test_a_key_nested_in_a_known_object_is_said_in_one_line_by_the_look_and_doctor_and_not_refused(self):
        secret = 'ghp_' + 'a1B2c3D4e5' * 4
        root = self.project({'sandbox': {'old': 1, secret: 2}, 'accounts': {'builder': 'a', 'gone_role': 'x'}})
        text = run_look(root, {'new_repo': 'no', 'outside_wiring': 'no'})[1]
        for key, where in (
            ('old', 'sandbox'),
            ('gone_role', 'accounts'),
            ('a setting whose name looks like a secret', 'sandbox'),
        ):
            self.assertIn(self.LINE % (key, where), text)
        self.assertNotIn(secret, text)
        code, out, err = main(root, 'doctor')
        self.assertIn('info    ' + self.LINE % ('old', 'sandbox'), out)
        self.assertNotIn(secret, out + err)
        self.assertNotIn('not a setting the kit knows (', out)  # said, not refused

    def test_such_a_key_is_neither_refused_nor_dropped_and_is_carried_as_it_is(self):
        from sfk import common

        for key, nested in (('sandbox', {'old': 1}), ('accounts', {'old_role': 'x'}), ('models', {'old_model': {}})):
            with self.subTest(key):
                cfg = common.merge(common.DEFAULTS, {key: nested})
                self.assertEqual([p for p in common.kind_problems(cfg) if 'old' in p], [])  # not refused
        root, gh = self.older({'sandbox': {'old': 1}}), FakeGitHub()
        gh.pushed.setdefault('main', {})['.factory/config.json'] = (root / '.factory' / 'config.json').read_text()
        said = root / 'answers.json'
        said.write_text(json.dumps({'new_repo': 'no', 'outside_wiring': 'no'}))
        looked = main(root, 'fresh', '--look', '--answers', str(said), gh=gh)[1]
        code, out, err = main(
            root, 'fresh', '--yes', '--answers', str(said), '--plan', looked.split('--plan ')[1].split()[0], gh=gh
        )
        self.assertEqual(code, 0, out + err)
        (files,) = [f for b, f in gh.pushed.items() if b.startswith('factory/setup')]
        self.assertEqual(json.loads(files['.factory/config.json'])['sandbox'], {'old': 1})  # carried


class TheLastSmallWords(Older):
    def test_the_project_answer_is_read_after_trimming_and_case_and_any_other_value_is_refused(self):
        for word in ('New', ' new ', 'NEW', 'existing'):
            with self.subTest(word):
                code, text = run_look(self.empty(), {'new_repo': 'no', 'project': word})
                self.assertEqual(code, 0, text)
        for word in (['new'], 'newish', '', None, 1, 'yes'):
            with self.subTest(word):
                code, text = run_look(self.empty(), {'new_repo': 'no', 'project': word})
                self.assertEqual(code, 1)
                err = main(
                    self.empty(), 'fresh', '--look', '--answers', self.answers({'new_repo': 'no', 'project': word})
                )[2]
                self.assertIn('project in the answers file must be new or existing', err)

    def answers(self, body):
        path = Path(tempfile.mkdtemp()) / 'answers.json'
        path.write_text(json.dumps(body))
        return str(path)

    def empty(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        sh('git', 'init', '-q', '--bare', str(tmp / 'origin.git'))
        sh('git', 'init', '-q', str(tmp / 'project'))
        sh('git', '-C', str(tmp / 'project'), 'remote', 'add', 'origin', str(tmp / 'origin.git'))
        return tmp / 'project'

    def test_a_folder_holding_only_a_link_even_a_dangling_one_is_not_new(self):
        root = self.empty()
        Path(root, 'tool').symlink_to(root / 'nowhere')  # a link that leads nowhere
        self.assertEqual(signscan._held(root), ['tool'])
        self.assertEqual(signscan._held(self.empty()), [])

    def test_a_long_unbroken_run_is_hidden_and_ordinary_long_names_stay_shown(self):
        from sfk.common import shown_key

        hidden = 'a setting whose name looks like a secret'
        for name in ('abcdefghijklmnopqrstuvwxyz', 'qwertyuiopasdfghjklzxcvbnm', 'x_' + 'k' * 20 + '_y'):
            self.assertEqual(shown_key(name), hidden, name)
        for name in (
            'gate_services_deadline_minutes',
            'acceptance_test_runner_files',
            'pull-request-size-fail-limit',
            'old_checks_for_release_branch',
            'owner_decides_file_in_review',
            'tools_registry_schema_version',
            'contract_max_proposed_ratio',
            'merge_required_reviewer_roles',
            'github-cache-seconds-per-page',
        ):
            self.assertEqual(shown_key(name), name)


class AnEmptyFolderAndItsWord(Older):
    def empty(self):
        return TheLastSmallWords.empty(self)

    def test_without_the_word_an_empty_folder_that_must_stay_says_where_to_give_it_and_with_it_reaches_a_call(self):
        root = self.empty()
        text = run_look(root, {'new_repo': 'no', 'must_stay': 'yes'})[1]
        self.assertIn('I do not know', text)
        self.assertIn('put `project: new`', text.split('Next:')[1])  # the circle's way out is named
        text = run_look(root, {'new_repo': 'no', 'must_stay': 'yes', 'project': 'new'})[1]
        self.assertIn('This is a new project', text)
        self.assertIn('the repository must stay: no (set aside: the folder is empty and you said it is new)', text)


if __name__ == '__main__':
    unittest.main()
