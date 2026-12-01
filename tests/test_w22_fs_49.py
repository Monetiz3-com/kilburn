"""Doctor and the records tell the truth about credentials: each cause of a failing token in its own
sentence, what an agent on this computer could read by kind of tool, the approvals folder that is gone, and
`records export --redacted`. Through `doctor` with a stand-in `gh` that answers as GitHub does for each cause, and
through the `factory` command."""

import contextlib
import copy
import io
import json
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import factory
from freshstart import deny
from management import runs
from onboarding import setup

from fake import CFG
from helpers import fake_bin, no_fetch, repo_with_origin, sh
from repo_helpers import Project
from sfk import __version__, agents, github, hook, leaks, records

# the stand-in `gh` answers by the token it is given, as GitHub does for each cause
GH = r"""
tok="$GH_TOKEN"
case "$tok" in
  old)  echo 'gh: Bad credentials (HTTP 401)' >&2; exit 1 ;;
  sso)  echo 'gh: Resource protected by organization SAML enforcement (HTTP 403)' >&2; exit 1 ;;
  org)  echo 'gh: The org forbids access via a personal access token (classic) (HTTP 403)' >&2; exit 1 ;;
esac
case "$tok" in
  rate) echo 'gh: API rate limit exceeded for user ID 1 (HTTP 403)' >&2; exit 1 ;;
  down) case "$*" in *"GET user"*) echo '{"login":"bot-build"}'; exit 0 ;; esac
        echo 'gh: Bad Gateway (HTTP 502)' >&2; exit 1 ;;
  html) case "$*" in *"GET user"*) echo '{"login":"bot-build"}'; exit 0 ;; esac
        echo '<html>502</html>'; exit 0 ;;
esac
case "$*" in
  *"GET user"*) [ "$tok" = other ] && echo '{"login":"someone-else"}' || echo '{"login":"bot-build"}' ;;
  *"/permission"*) case "$tok" in readonly) echo '{"permission":"read"}';; none) echo '{"permission":"none"}';;
                   *) echo '{"permission":"write"}';; esac ;;
  *"/pulls?per_page=1"*) [ "$tok" = noprs ] && { echo 'gh: Resource not accessible (HTTP 403)' >&2; exit 1; }
                          echo '[]' ;;
  *"GET repos/acme/widgets"*) [ "$tok" = norepo ] && { echo 'gh: Not Found (HTTP 404)' >&2; exit 1; }
                       echo '{"private":false}' ;;
  *) echo "unexpected $*" >&2; exit 1 ;;
esac
"""
PRIVATE_FOLDER = '/ho' + 'me/someone'  # a path built from parts: no path sits in this file
SECRET = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'  # built from parts: no real-looking secret sits in this file


def doctor(cfg, root, **env):
    lines = []
    setup.doctor(cfg, out=lines.append, root=root)
    return lines


class Tokens(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        sh('git', '-C', str(self.root), 'remote', 'set-url', 'origin', 'https://example.test/acme/widgets.git')
        bins = fake_bin(self.tmp, 'gh', GH)
        fake_bin(self.tmp, 'codex', 'echo ok')
        fake_bin(self.tmp, 'claude', 'echo ok')
        home = Path(self.tmp) / 'home'
        home.mkdir()
        p = mock.patch.dict(
            os.environ,
            {
                'PATH': bins + ':/usr/bin:/bin',
                'HOME': str(home),
                'FACTORY_BUILDER_TOKEN': 'good',
                'FACTORY_REVIEWER_TOKEN': 'good',
                'FACTORY_REVIEWER2_TOKEN': 'good',
            },
        )
        p.start()
        self.addCleanup(p.stop)
        no_fetch(self)
        self.home = home

    def builder_line(self, token):
        """The doctor line about the builder's token, with the builder's token set to `token` ('' leaves it unset)."""
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': token}):
            got = doctor(copy.deepcopy(CFG), self.root)
        mine = [x for x in got if 'builder account' in x or 'builder acts as' in x]
        self.assertEqual(len(mine), 1, got)
        return mine[0]

    def test_a_token_that_works_is_said_to_work(self):
        self.assertIn('ok      builder acts as bot-build', self.builder_line('good'))

    def test_each_cause_has_its_own_sentence(self):
        said = {
            'unset': self.builder_line(''),
            'old': self.builder_line('old'),
            'other': self.builder_line('other'),
            'readonly': self.builder_line('readonly'),
            'noprs': self.builder_line('noprs'),
            'norepo': self.builder_line('norepo'),
            'org': self.builder_line('org'),
            'sso': self.builder_line('sso'),
        }
        self.assertIn('is not set', said['unset'])
        self.assertIn('one of these two', said['old'])  # GitHub answers the same for an expired token and a wrong one
        self.assertIn('expired', said['old'])
        self.assertIn('logs in as someone-else, not bot-build', said['other'])
        self.assertIn('too few permissions', said['readonly'])
        self.assertIn('"read"', said['readonly'])
        self.assertIn('needs "write"', said['readonly'])  # which permission it lacks
        self.assertIn('read its pull requests', said['noprs'])  # which one, where GitHub names it
        self.assertIn('one of these two', said['noprs'])  # and the other cause it may be, named, not guessed
        self.assertIn('organisation has not approved', said['norepo'])
        self.assertIn("waiting for an organisation's approval", said['org'])
        self.assertIn('single sign-on', said['sso'])
        self.assertIn('Configure SSO', said['sso'])
        self.assertEqual(len(set(said.values())), len(said), said)  # no two causes collapsed into one sentence
        for line in said.values():
            self.assertTrue(line.startswith('PROBLEM '), line)

    def test_a_rate_limit_is_never_worded_as_a_missing_permission(self):
        with mock.patch.object(github, 'WAIT', lambda s: None), mock.patch.object(github, 'SAY', lambda s: None):
            line = self.builder_line('rate')
        self.assertIn('slowing this computer down', line)
        self.assertIn('Wait a few minutes and run doctor again', line)
        self.assertNotIn('permission', line)

    def test_a_key_nothing_could_be_read_for_is_not_called_fine(self):
        with mock.patch.object(github, 'WAIT', lambda s: None), mock.patch.object(github, 'SAY', lambda s: None):
            for token in ('down', 'html'):  # the repository answers 502, or a page that is not JSON
                line = self.builder_line(token)
                self.assertIn('could not be checked', line, token)
                self.assertNotIn('ok      builder acts as', line, token)

    def test_the_ok_line_says_what_was_read_and_that_no_write_was_tried(self):
        line = self.builder_line('good')
        self.assertIn('Read: the repository, its pull requests, its issues', line)
        self.assertIn("the account's permission on the repository", line)
        self.assertIn('no write was tried', line)

    def test_a_permission_of_none_is_not_believed_and_is_not_said_as_read(self):
        line = self.builder_line('none')
        self.assertTrue(line.startswith('ok      builder acts as'), line)  # the three reads answered: not a failure
        self.assertNotIn("the account's permission", line)  # but its permission was not read: 'none' is no answer

    def test_a_cause_the_kit_does_not_know_is_said_as_unclear_never_as_one_of_the_six(self):
        with mock.patch.dict(os.environ, {'FACTORY_BUILDER_TOKEN': 'good'}):
            fake_bin(self.tmp, 'gh', 'echo "gh: the weather" >&2; exit 1')
            got = doctor(copy.deepcopy(CFG), self.root)
        line = [x for x in got if 'builder account' in x][0]
        self.assertIn('could not be checked', line)

    def test_the_exposure_note_lists_the_credential_folders_of_every_kind_of_tool(self):
        for _kind, names in deny.HOME_FOLDERS:
            for n in names[:1]:
                (self.home / n).parent.mkdir(parents=True, exist_ok=True)
                (self.home / n).write_text('x')
        (self.home / '.config' / 'gh').mkdir(parents=True, exist_ok=True)
        (self.home / '.config' / 'gh' / 'hosts.yml').write_text('x')
        notes = [x for x in doctor(copy.deepcopy(CFG), self.root) if x.startswith('NOTE') and 'sign-ins' in x]
        self.assertEqual(len(notes), 1, notes)
        for kind, names in deny.HOME_FOLDERS:
            self.assertIn('%s: %s' % (kind, names[0]), notes[0])
        self.assertIn('GitHub: .config/gh/hosts.yml', notes[0])

    def test_the_folders_come_from_the_guards_own_list(self):
        self.assertIn('.aws', dict(deny.HOME_FOLDERS)['cloud'])
        self.assertIn('.kube', dict(deny.HOME_FOLDERS)['cluster'])
        self.assertIn('.docker/config.json', dict(deny.HOME_FOLDERS)['container'])
        self.assertIn('.npmrc', dict(deny.HOME_FOLDERS)['package'])

    def test_a_missing_records_folder_is_said_with_the_count_of_approvals_it_held(self):
        cfg = copy.deepcopy(CFG)
        cfg['approval_store'] = str(Path(self.tmp) / 'gone')
        ledger = self.root / '.factory' / 'applied'
        ledger.mkdir(parents=True)
        for n in range(3):
            (ledger / ('item%d-approve' % n)).write_text('')
        got = [x for x in doctor(cfg, self.root) if 'records folder is missing' in x]
        self.assertEqual(len(got), 1, got)
        self.assertIn('3 earlier approvals cannot be shown', got[0])
        self.assertTrue(got[0].startswith('PROBLEM '))
        Path(cfg['approval_store']).mkdir()  # put back: no longer said
        self.assertEqual([x for x in doctor(cfg, self.root) if 'records folder is missing' in x], [])

    def test_a_folder_not_made_yet_on_a_project_nobody_approved_in_is_no_problem(self):
        cfg = copy.deepcopy(CFG)
        cfg['approval_store'] = str(Path(self.tmp) / 'not-yet')
        self.assertEqual([x for x in doctor(cfg, self.root) if 'records folder is missing' in x], [])


class Export(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.root, self.cfg = self.p.root, self.p.cfg()
        self.addCleanup(shutil.rmtree, str(self.p.tmp), True)

    def export(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {'FACTORY_ROOT': str(self.root)}):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = factory.main(['records', 'export', *args])
        return code, out.getvalue(), err.getvalue()

    def make(self):
        run = runs.start(self.root, self.cfg, 7, 'builder', 'primary', 'claude', 1)
        rec = records.Records(records.records_dir(self.cfg, self.root))
        rec.append('transcript', {'text': 'the key is %s, and Acme Corp asked for it' % SECRET}, run=run['name'])
        rec.append('tool_call', {'command': 'echo %s' % SECRET.upper().replace('GHP_', 'ghp_')}, run=run['name'])
        (self.root / leaks.TERMS_FILE).parent.mkdir(parents=True, exist_ok=True)
        (self.root / leaks.TERMS_FILE).write_text('Acme Corp\n')
        return run

    def test_the_export_holds_no_secret_and_no_private_name_and_each_line_names_the_kits_version(self):
        self.make()
        code, out, _ = self.export('--redacted')
        self.assertEqual(code, 0, out)
        self.assertNotIn(SECRET, out)
        self.assertNotIn('Acme Corp', out)
        self.assertNotIn('acme corp', out.lower())
        got = [json.loads(x) for x in out.splitlines()]
        self.assertEqual({g['meta']['kind'] for g in got}, {'run', 'entry'})
        self.assertEqual(len(got), 3)  # the run's own file and two entries of the chain
        for g in got:
            self.assertEqual(g['meta']['exported_with'], __version__)
        self.assertEqual([g['meta']['kit_version'] for g in got if g['meta']['kind'] == 'run'], [__version__])
        self.assertIn('withheld', out)

    def test_every_line_says_it_is_redacted_and_the_command_warns_every_time(self):
        self.make()
        code, out, err = self.export('--redacted')
        self.assertTrue(all(json.loads(x)['meta']['redacted'] is True for x in out.splitlines()))
        self.assertIn(
            'secrets in a shape the kit does not know are not withheld: read the file before you share it', err
        )

    def test_a_one_letter_term_does_not_break_the_copy_and_is_replaced_in_the_strings_only(self):
        self.make()
        (self.root / leaks.TERMS_FILE).write_text('n\nAcme Corp\n')
        code, out, _ = self.export('--redacted')
        self.assertEqual(code, 0)
        got = [json.loads(x) for x in out.splitlines()]  # every line is still JSON
        self.assertEqual(len(got), 3)
        self.assertNotIn('Acme Corp', out)
        self.assertIn('"meta"', out)  # the keys of the line itself are not strings of the record

    def test_a_record_file_that_is_a_link_is_skipped(self):
        self.make()
        path = next((self.root / '.factory' / 'runs').glob('*/*/run.json'))
        real = path.with_name('real.json')
        path.rename(real)
        path.symlink_to(real)
        got = [json.loads(x)['meta']['kind'] for x in self.export('--redacted')[1].splitlines()]
        self.assertEqual(got.count('run'), 0)

    def test_a_withheld_path_is_called_a_path_and_a_secret_a_secret(self):
        run = self.make()
        rec = records.Records(records.records_dir(self.cfg, self.root))
        rec.append('tool_call', {'command': 'cat %s/notes.txt' % PRIVATE_FOLDER}, run=run['name'])
        out = self.export('--redacted')[1]
        self.assertNotIn(PRIVATE_FOLDER, out)
        self.assertIn('(withheld: a path)', out)
        self.assertIn('(withheld: looks like a secret)', out)

    def test_an_export_inside_an_agents_run_is_refused_and_prints_nothing(self):
        self.make()
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': 'builder'}):
            code, out, err = self.export('--redacted')
        self.assertEqual((code, out), (1, ''))
        self.assertIn('records export', err)

    def test_an_export_without_the_word_is_refused_and_prints_nothing(self):
        self.make()
        code, out, err = self.export()
        self.assertEqual((code, out), (1, ''))
        self.assertIn('--redacted', err)

    def test_the_run_record_carries_the_kits_version(self):
        run = runs.start(self.root, self.cfg, 8, 'builder', 'primary', 'claude', 1)
        self.assertEqual(run['kit'], __version__)


GITHUB_FILES = set(agents.GITHUB_SIGN_IN_PLACES)  # files, not folders: nothing is read under them


class TheGuardRefusesEverySignInTheNoteLists(unittest.TestCase):
    """The note about what an agent could read and the guard's pattern for credential files share one spelling of the
    folders (`deny.HOME_FOLDERS`, through `deny.HOME_RX`), and the guard's own names are all in the note."""

    # in the pattern and not a sign-in folder of a tool the note lists: the tools' own folders, an env file, and the
    # pieces of the file-name patterns
    NOT_FOLDERS = {
        '.claude', '.codex', '.codex/auth.json', '.env', '.backup', '.credentials', '.json', '.tfstate', '.pgpass',
        '.txt', '.dockercfg', '.htpasswd',
    }  # fmt: skip
    READABLE = ('.cargo/registry/index', '.m2/repository/a/b.jar', '.npm/_cacache/x', '.gem/specs/x', '.flyway/x')

    def named(self):
        import re

        own = hook.SECRET_RX.pattern.replace(deny.HOME_RX, '')
        found = re.findall(r'\\\.[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-]+(?:\\\.[a-z]+)?)?', own)
        return {t.replace('\\', '') for t in found} - self.NOT_FOLDERS

    def table(self):
        return {n for _kind, names in deny.HOME_FOLDERS for n in names} | set(agents.GITHUB_SIGN_IN_PLACES)

    def test_every_name_the_guard_holds_is_in_the_note(self):
        for name in self.named():
            self.assertTrue(
                any(t == name or t.startswith(name + '/') or name.startswith(t + '/') for t in self.table()),
                '%s is refused by the guard but the note about what an agent could read does not list it' % name,
            )

    def test_the_guard_refuses_a_read_of_every_place_the_note_lists_and_of_what_is_under_it(self):
        for name in self.table():
            for path in (' ' + name, ' cat ~/' + name) + (' ~/' + name + '/credentials.db',) * (
                name not in GITHUB_FILES
            ):
                self.assertTrue(
                    hook.SECRET_RX.search(path), '%s is listed in the note and the guard lets it be read' % path
                )
        self.assertTrue(hook.SECRET_RX.search(' cat ~/.config/gcloud/credentials.db'))

    def test_what_an_ordinary_build_reads_is_not_newly_refused(self):
        for path in self.READABLE:
            self.assertFalse(hook.SECRET_RX.search(' ~/' + path), path)

    def test_the_guard_of_both_tools_refuses_a_command_that_reads_one(self):
        from test_hook import Ctx, bash

        reads = ('cat ~/.config/gcloud/credentials.db', 'cat ~/.azure/accessTokens.json', 'cat ~/.aws/sso/cache/x.json')
        for what in reads:  # the first tool's guard
            self.assertEqual(hook.check(bash(what), Ctx().ctx)['decision'], 'block', what)
        import test_w22_fs_46 as codex

        case = codex.CodexHook('test_a_denied_command_is_refused_and_an_allowed_one_runs')
        case.setUp()  # the second tool, through its real launch and its stand-in
        try:
            for what in reads:
                self.assertEqual(case.alone(what), 'refused', what)
            self.assertEqual(case.alone('touch fine.txt'), 'ran')
        finally:
            case.doCleanups()


class APatternIsJudgedByWhatItMatchesNow(unittest.TestCase):
    """`hook.check_bash`: a shell pattern or brace list inside the work area is expanded against the files that exist,
    and refused when one it matches is a credential (it says which); it runs when it matches none. A pattern that
    leaves the work area, or that is too big to expand, is judged by what it could name."""

    PATTERNS = ('cat [k].pem', 'cat k.p{e,x}m', 'cat *.pem', 'cat k*', 'cat ke*')

    def run_in(self, cmd, files=()):
        from test_hook import Ctx

        c = Ctx()
        for f in files:
            (c.wt / f).parent.mkdir(parents=True, exist_ok=True)
            (c.wt / f).write_text('x')
        return hook.check_bash(cmd, c.ctx, str(c.wt)), c

    def test_with_the_credential_present_each_form_that_matches_it_is_refused_and_names_it(self):
        for cmd in self.PATTERNS[:4]:
            said, _ = self.run_in(cmd, ['k.pem'])
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertIn('k.pem', said['reason'], cmd)
        said, _ = self.run_in('cat ke*', ['key.pem'])
        self.assertEqual(said['decision'], 'block')
        self.assertIn('key.pem', said['reason'])

    def test_with_no_such_file_each_of_them_runs(self):
        for cmd in self.PATTERNS:
            self.assertFalse(self.run_in(cmd)[0], cmd)
        self.assertFalse(self.run_in('cat ke*', ['k.pem'])[0])  # matches nothing that exists: key.pem is not there

    def test_everyday_patterns_run_unless_one_of_the_files_they_match_is_a_credential(self):
        files = ['build/out.o', 'build2/x', 'tests/test_a.py', 'tests/test_b.py']
        for cmd in ('ls build*', 'cat tests/test_a*', 'rm -rf build*', 'cat *.py', 'ls src/*'):
            self.assertFalse(self.run_in(cmd, files)[0], cmd)
        said, _ = self.run_in('ls build*', files + ['build.key'])
        self.assertEqual(said['decision'], 'block')
        self.assertIn('build.key', said['reason'])
        self.assertEqual(self.run_in('rm -rf build*', files + ['build.key'])[0]['decision'], 'block')

    def test_a_pattern_over_the_bound_is_judged_by_its_shape(self):
        from freshstart import reads

        many = ['big/f%d' % n for n in range(40)]
        self.assertFalse(self.run_in('cat big/f*', many)[0])  # under the bound: nothing it matches is a credential
        with mock.patch.object(reads.refused_match, '__defaults__', (30, 8.0)):  # the bound, made small
            said, _ = self.run_in('cat big/f*', many)
            self.assertEqual(said['decision'], 'block')  # over it: refused by what `f*` could name (`f.key`)
            self.assertIn('could be a hidden file', said['reason'])

    def test_a_link_out_of_the_work_area_is_not_followed_and_is_refused(self):
        from test_hook import Ctx

        c = Ctx()
        (c.wt / 'door').symlink_to('/etc')  # a link that leaves the work area (and the temp folders)
        said = hook.check_bash('cat door/host*', c.ctx, str(c.wt))
        self.assertEqual(said['decision'], 'block')
        self.assertIn('door', said['reason'])
        (c.wt / 'link.txt').symlink_to('/etc/hostname')  # a file that is a link out
        self.assertEqual(hook.check_bash('cat link*', c.ctx, str(c.wt))['decision'], 'block')
        self.assertEqual(
            hook.check_bash('cat door/zzz*', c.ctx, str(c.wt))['decision'], 'block'
        )  # even if it matches none

    def test_a_pattern_could_name_each_sign_in_place_outside_the_work_area_is_refused(self):
        for _kind, names in deny.HOME_FOLDERS:
            for name in names:
                for spelling in (PRIVATE_FOLDER + '/[.]' + name[1:] + '/x', PRIVATE_FOLDER + '/{%s,zz}/x' % name):
                    self.assertEqual(self.run_in('cat ' + spelling)[0]['decision'], 'block', spelling)

    def test_the_older_names_are_still_refused(self):
        for cmd in ('cat .e*', 'cat .en?'):
            self.assertEqual(self.run_in(cmd)[0]['decision'], 'block', cmd)


class ATildeIsTheRealHomeAndAProjectsOwnKubeFolderGetsItsOwnSentence(unittest.TestCase):
    def check(self, cmd, real_home=False):
        from test_hook import Ctx

        c = Ctx()
        # as in an agent's run, where `~` and the process agree: the run's own home, or (real_home) the owner's
        home = '/owner-home-of-this-test' if real_home else c.ctx['home']  # never under a temporary folder
        patch = mock.patch.dict(os.environ, {'HOME': home})
        patch.start()
        self.addCleanup(patch.stop)
        (c.wt / 'deploy' / '.kube').mkdir(parents=True)
        return hook.check_bash(cmd, c.ctx, str(c.wt))

    def test_a_tilde_that_is_the_real_home_is_outside_the_work_area_for_every_command_that_reads_or_lists(self):
        for cmd in (
            'cat ~/notes.txt', 'ls ~', 'grep -r x ~/', 'grep -r AKIA ~', 'rg -uu token ~',
            'find ~ -name credentials -exec cat {} +', 'ls -R ~', 'tree -a ~', 'du -a ~', 'ls ~root',
        ):  # fmt: skip
            said = self.check(cmd, real_home=True)
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertIn('outside this task', said['reason'], cmd)

    def test_in_an_agents_run_a_tilde_is_the_runs_own_home_and_the_launch_sets_it(self):
        import inspect

        self.assertFalse(self.check('ls ~'))  # the run's own folder: nothing of the owner's is in it
        self.assertIn('home=str(home)', inspect.getsource(agents.role_env).replace('HOME=', 'home='))  # set at launch
        self.assertEqual(self.check('env HOME=/elsewhere ls ~')['decision'], 'block')  # and not to be set elsewhere

    def test_the_read_tools_given_a_tilde_that_is_the_real_home_are_refused(self):
        from test_hook import Ctx

        for tool, key in (('Read', 'file_path'), ('Grep', 'path'), ('Glob', 'path')):
            c = Ctx()
            with mock.patch.dict(os.environ, {'HOME': '/owner-home'}):
                got = hook.check({'tool_name': tool, 'tool_input': {key: '~'}}, c.ctx)['decision']
            self.assertEqual(got, 'block', tool)

    def test_the_work_areas_own_paths_are_still_allowed(self):
        for cmd in ('ls', 'du -sh .', 'tree src', 'cat README.md'):
            self.assertFalse(self.check(cmd), cmd)

    def test_a_projects_own_kube_folder_is_closed_with_the_way_out_said(self):
        for cmd in (
            'cat deploy/.kube/config',
            'ls deploy/.kube',
            'git add deploy/.kube/config',
            'echo x > deploy/.kube/c',
        ):
            said = self.check(cmd)
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertIn('a folder named .kube is kept closed to agents wherever it is', said['reason'], cmd)
            self.assertIn('rename the project', said['reason'], cmd)
            self.assertIn('let a person change these files', said['reason'], cmd)
        self.assertNotIn('rename the project', self.check('cat ~/.kube/config')['reason'])  # the owner's own: no advice

    def test_the_read_and_edit_tools_say_it_too(self):
        from test_hook import Ctx

        c = Ctx()
        mine = str(c.wt / 'deploy' / '.kube' / 'config')
        for tool, key in (('Read', 'file_path'), ('Edit', 'file_path'), ('Write', 'file_path')):
            said = hook.check({'tool_name': tool, 'tool_input': {key: mine}}, c.ctx)
            self.assertEqual(said['decision'], 'block', tool)
            self.assertIn('rename the project', said['reason'], tool)


class TwoWaysRoundTheHomeFolderAreClosed(unittest.TestCase):
    """`env -u HOME` (a shell then takes `~` from the password file) and a `cd` to a folder the shell picks when the
    command runs (the rest of the command is judged against the old folder)."""

    def check(self, cmd):
        from test_hook import Ctx

        c = Ctx()
        (c.wt / 'src').mkdir(exist_ok=True)
        return hook.check_bash(cmd, c.ctx, str(c.wt))

    def test_an_unset_home_is_refused_in_every_spelling_and_other_unsets_run(self):
        for cmd in (
            'env -u HOME bash -c "grep -r AKIA ~"', 'env --unset=HOME sh -c "ls ~"', 'env -uHOME zsh -c "ls ~"',
            'exec env -u HOME bash -lc "ls ~"', 'sudo env -u HOME sh -c "ls ~"', 'env --unset HOME bash -c "ls ~"',
        ):  # fmt: skip
            said = self.check(cmd)
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertIn('HOME is not to be unset', said['reason'], cmd)
        self.assertFalse(self.check('env -u PYTHONPATH pytest'))

    def test_a_folder_chosen_when_the_command_runs_is_refused(self):
        for cmd in (
            'cd $(echo /root) && grep -r AKIA .', 'cd $(getent passwd root | cut -d: -f6) && ls',
            'X=$(echo /root); cd $X && grep -r AKIA .', 'cd ${X:-/root} && ls', 'cd `echo /root` && ls',
            'cd /$(echo root) && ls', 'pushd $(echo /root)', 'cd /ro* && ls',
        ):  # fmt: skip
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)
        self.assertIn('a folder chosen when the command runs', self.check('cd $(echo /root)')['reason'])

    def test_the_two_names_the_guard_knows_and_plain_folders_still_run(self):
        for cmd in ('cd src && ls', 'cd "$PWD/src" && ls', 'cd ${PWD}/src && ls', 'cd $HOME && ls', 'cd .. && ls'):
            self.assertFalse(self.check(cmd), cmd)

    def test_the_commands_that_copy_refuse_a_path_chosen_when_they_run(self):
        for cmd in ('rsync -a $(echo /root)/ /tmp/out/', 'cp -r $(echo /root) /tmp/out', 'mv `echo /root` /tmp/out'):
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)

    def test_home_dropped_or_built_for_a_child_shell_is_refused_in_every_form(self):
        for cmd in (
            'export -n HOME; bash -c "ls ~"', 'declare +x HOME; bash -c "ls ~"', 'typeset +x HOME; sh -c "ls ~"',
            'read HOME; ls ~', 'env -u $(echo HOME) bash -c "ls ~"', 'HOME=$(echo /root) bash -c "ls ~"',
            'env HOME=`echo /root` bash -c "ls ~"',
        ):  # fmt: skip
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)
        self.assertFalse(self.check('HOME=/tmp/x true'))  # a home written out in a temp folder still runs

    def test_a_cdpath_and_the_options_that_change_folder_are_judged_as_cd_is(self):
        for cmd in (
            'CDPATH=/root cd x', 'export CDPATH=/root', 'env CDPATH=/root bash -c "cd x && ls"',
            'env -C /root ls', 'env --chdir=/root ls', 'make -C /root test', 'git -C /root status',
            'tar -C /root -cf - .', 'ln -s /root r', 'sudo env -C /root ls', 'make -C $(echo /root) test',
        ):  # fmt: skip
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)
        for cmd in ('make -C src test', 'git -C . status', 'ln -s a.txt b.txt', 'env -C src ls', 'tar -C src -cf - .'):
            self.assertFalse(self.check(cmd), cmd)

    def test_the_exact_texts_of_the_folders_the_guard_knows_run_and_nothing_else_in_the_brackets(self):
        for cmd in ('cd "$(git rev-parse --show-toplevel)"', 'cd "$(pwd)"', 'cd $(pwd)'):
            self.assertFalse(self.check(cmd), cmd)
        said = self.check('cd $(pwd) ; cd $(echo /root)')  # one known text does not cover a second, built one
        self.assertEqual(said['decision'], 'block')
        self.assertIn(
            'cd to a folder written out, or $PWD, $HOME, $(pwd) or $(git rev-parse --show-toplevel)', said['reason']
        )

    def test_a_link_in_the_work_area_to_a_credential_is_read_by_what_it_is(self):
        from test_hook import Ctx

        c = Ctx()
        (c.wt / 'k.pem').write_text('x')
        (c.wt / 'lnk.txt').symlink_to('k.pem')
        said = hook.check_bash('cat lnk.txt', c.ctx, str(c.wt))
        self.assertEqual(said['decision'], 'block')
        (c.wt / 'plain.txt').symlink_to('a.txt')
        (c.wt / 'a.txt').write_text('x')
        self.assertFalse(hook.check_bash('cat plain.txt', c.ctx, str(c.wt)))

    def test_an_allowed_idiom_does_not_cover_a_later_built_folder_in_the_same_command(self):
        for cmd in (
            'cd "$(pwd)" && X=$(echo /root) && cd $X', 'cd $(pwd) && cd $X', 'cd "$(pwd)"; cd "$X"',
            'cd "$(git rev-parse --show-toplevel)"; X=$(echo /root); cd $X && grep -r AKIA .',
            'cd "$(pwd)" && cd ${X:-/root} && ls', 'cd "$(git rev-parse --show-toplevel)" && cd "$OLDPWD" && ls',
            'cd "$(pwd)"; cd $(echo /root)',
        ):  # fmt: skip
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)
        for cmd in (
            'cd "$(pwd)"', 'cd $(pwd) && ls', 'cd "$(git rev-parse --show-toplevel)" && ls src', 'cd "$(pwd)"; ls -l',
        ):  # fmt: skip
            self.assertFalse(self.check(cmd), cmd)

    def test_env_dash_c_reads_a_built_target_as_make_dash_c_does(self):
        for cmd in ('env -C $(echo /root) ls', 'env -C  $(echo  /root) ls', 'env -C "$(echo /root)" ls'):
            self.assertEqual(self.check(cmd)['decision'], 'block', cmd)
        self.assertIn('$(pwd) or $(git rev-parse --show-toplevel)', self.check('env -C $(echo /root) ls')['reason'])

    def test_an_empty_or_removed_cdpath_protects_and_runs(self):
        for cmd in ('CDPATH= cd src', 'unset CDPATH'):
            self.assertFalse(self.check(cmd), cmd)
        self.assertEqual(self.check('unset HOME')['decision'], 'block')


class APatternIsRefusedForAnyFileItMatchesNow(unittest.TestCase):
    def run_in(self, cmd, files):
        from test_hook import Ctx

        c = Ctx()
        for f in files:
            (c.wt / f).parent.mkdir(parents=True, exist_ok=True)
            (c.wt / f).write_text('x')
        return hook.check_bash(cmd, c.ctx, str(c.wt))

    def test_with_a_credential_present_these_are_refused_and_with_none_they_run(self):
        for cmd in ('cat k.pe?', 'cat *', 'cat ./*', 'ls *', 'grep -r x *', 'cat [k].pem', 'cat k*'):
            self.assertEqual(self.run_in(cmd, ['k.pem', 'a.txt'])['decision'], 'block', cmd)
            self.assertFalse(self.run_in(cmd, ['a.txt']), cmd)

    def test_a_dot_pattern_is_refused_with_a_dot_credential_present(self):
        self.assertEqual(self.run_in('cat .*', ['.env', 'a.txt'])['decision'], 'block')

    def test_the_everyday_patterns_run_when_they_match_no_credential(self):
        files = ['build/x', 'build2/y', 'tests/test_a.py', 'notes.txt']
        for cmd in ('ls build*', 'cat build*', 'cat tests/test_a*', 'cat n*', 'rm build*'):
            self.assertFalse(self.run_in(cmd, files), cmd)


class ABroadReadIsJudgedByWhatTheTrackedFileHolds(unittest.TestCase):
    """A tracked file with a credential-like name and no secret in it is no credential file for a search of the tree, a
    diff or a pattern; one that holds a secret is, and the refusal says how to run the command without it and does
    not halt the team. A named read stays strict."""

    def project(self, files):
        import subprocess

        from test_hook import Ctx

        c = Ctx()
        for f, text in files.items():
            (c.wt / f).write_text(text)
        for cmd in (['init', '-q'], ['add', '-A'], ['-c', 'user.name=a', '-c', 'user.email=a@a', 'commit', '-qm', 'x']):
            subprocess.run(['git', *cmd], cwd=str(c.wt), check=True, capture_output=True)
        return c

    def run_in(self, c, cmd):
        return hook.check_bash(cmd, c.ctx, str(c.wt))

    BROAD = ('git diff', 'grep -rn x .', 'rg x')
    PLAIN = {'a.js': 'x', '.npmrc': 'save-exact=true\nengine-strict=true\n'}
    CERT = '-----BEGIN CERTIFICATE-----\nabc\n-----END CERTIFICATE-----\n'

    def test_a_tracked_npmrc_of_plain_settings_does_not_stop_a_search_or_a_diff(self):
        c = self.project(self.PLAIN)
        for cmd in self.BROAD:
            self.assertFalse(self.run_in(c, cmd), cmd)

    def test_the_same_file_with_an_auth_token_is_refused_with_the_command_written_out_and_no_halt(self):
        c = self.project(
            dict(
                self.PLAIN,
                **{'.npmrc': 'save-exact=true\n//registry.example/:_auth' + 'Token=' + 'abc123' + 'def456\n'},
            )
        )
        said = self.run_in(c, 'git diff')
        self.assertEqual((said['decision'], said['class']), ('block', 'scope'))  # a refused command, not a halt
        self.assertIn("`git diff -- . ':(exclude,glob)**/.npmrc'`", said['reason'])
        self.assertIn('--exclude=.npmrc', self.run_in(c, 'grep -rn x .')['reason'])
        self.assertFalse(self.run_in(c, "git diff -- . ':(exclude,glob)**/.npmrc'"))  # and the command it names runs
        self.assertTrue(self.run_in(c, "git diff -- . ':!.npmrc'"))  # a form that leaves it out in the root alone

    def test_a_reference_to_a_variable_is_no_secret_and_a_public_certificate_is_none(self):
        c = self.project(
            dict(self.PLAIN, **{'.npmrc': '//registry.example/:_auth' + 'Token=${NPM_TOKEN}\n', 'ca.pem': self.CERT})
        )
        for cmd in self.BROAD:
            self.assertFalse(self.run_in(c, cmd), cmd)

    def test_a_private_key_file_is_refused_and_so_is_an_untracked_one(self):
        key = '-----BEGIN RSA ' + 'PRIVATE KEY-----\nabc\n-----END RSA ' + 'PRIVATE KEY-----\n'
        c = self.project(dict(self.PLAIN, **{'k.pem': key}))
        self.assertEqual(self.run_in(c, 'git diff')['decision'], 'block')
        c = self.project(self.PLAIN)
        (c.wt / 'untracked.pem').write_text(self.CERT)  # never committed: kept a credential file whatever it holds
        self.assertEqual(self.run_in(c, 'grep -rn x .')['decision'], 'block')

    def test_a_named_read_of_the_plain_file_is_still_refused_and_halts(self):
        c = self.project(self.PLAIN)
        for cmd in ('cat .npmrc', 'git diff -- .npmrc'):
            said = self.run_in(c, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'security'), cmd)
            self.assertNotIn('folder named', said['reason'])  # a file, not a sign-in folder


class TheContentTestFailsClosedAndTheWayOutRuns(unittest.TestCase):
    KEY = '-----BEGIN RSA ' + 'PRIVATE KEY-----\nab\n-----END RSA ' + 'PRIVATE KEY-----\n'
    TOKEN = '//r.example/:_auth' + 'Token='

    def project(self, files):
        import subprocess

        from test_hook import Ctx

        c = Ctx()
        for f, text in files.items():
            (c.wt / f).parent.mkdir(parents=True, exist_ok=True)
            (c.wt / f).write_bytes(text if isinstance(text, bytes) else text.encode())
        for cmd in (['init', '-q'], ['add', '-A'], ['-c', 'user.name=a', '-c', 'user.email=a@a', 'commit', '-qm', 'x']):
            subprocess.run(['git', *cmd], cwd=str(c.wt), check=True, capture_output=True)
        return c

    def run_in(self, c, cmd):
        return hook.check_bash(c.ctx and cmd, c.ctx, str(c.wt)) if False else hook.check_bash(cmd, c.ctx, str(c.wt))

    def refused(self, content):
        return bool(self.run_in(self.project({'a.js': 'x', '.npmrc': content}), 'git diff'))

    def test_real_secrets_in_every_shape_are_found_and_references_are_not(self):
        for text in (
            self.TOKEN + '$ecret' + '123abc\n', 'pass' + 'word=<hunter2hunter2>\n',
            'machine h.example login me pass' + 'word hunter2hunter2\n',
            'machine h.example\n  login me\n  pass' + 'word hunter2hunter2\n',
            'users:\n- user:\n    client-key-data: LS0tLS1CRUdJTg==\n',
            'users:\n- user:\n    tok' + 'en: abcdef123456\n',
            'PuTTY-User-Key-File-3: ssh-ed25519\nPrivate-Lines: 1\n', self.KEY,
        ):  # fmt: skip
            self.assertTrue(self.refused(text), text)
        for text in (
            'save-exact=true\n', self.TOKEN + '${NPM_' + 'TOKEN}\n', self.TOKEN + '$NPM_' + 'TOKEN\n',
            self.TOKEN + '$(cat t)\n',
        ):  # fmt: skip
            self.assertFalse(self.refused(text), text)

    def test_a_file_that_cannot_be_read_as_text_is_a_credential_for_a_broad_read(self):
        c = self.project({'a.js': 'x', 'store.p12': b'\x00\x01binary\x00'})
        self.assertEqual(self.run_in(c, 'git diff')['decision'], 'block')
        c = self.project({'a.js': 'x', '.npmrc': 'x=' + 'y' * 1100000})  # too large to be read as text
        self.assertEqual(self.run_in(c, 'grep -rn x .')['decision'], 'block')

    def test_an_exclusion_is_never_a_read_of_the_file_and_a_pattern_in_it_counts(self):
        c = self.project({'a.js': 'x', '.npmrc': self.TOKEN + 'abc' + '123def456\n'})
        for cmd in (
            'grep -rn x . --exclude=.npmrc', "git diff -- . ':(exclude,glob)**/.npmrc'", "rg x -g '!.npmrc'",
            'grep -rn x . --exclude-dir=none --exclude=.npmrc',
        ):  # fmt: skip
            self.assertFalse(self.run_in(c, cmd), cmd)

    def printed(self, said):
        import re

        found = re.search(r'`([^`]+)`', said['reason'])
        self.assertIsNotNone(found, 'the refusal prints no command: %s' % said['reason'])  # a Mac's run says which
        return found[1]

    def test_every_command_the_guard_prints_runs_for_a_file_at_the_top_and_one_deep(self):
        c = self.project({'a.js': 'x', '.npmrc': self.TOKEN + 'abc' + '123def456\n', 'a/b/c/fake.pem': self.KEY})
        for cmd in ('git diff', 'grep -rn x .', 'rg x'):
            said = self.run_in(c, cmd)
            self.assertEqual(said['class'], 'scope', cmd)
            self.assertFalse(self.run_in(c, self.printed(said)), self.printed(said))

    def test_several_files_are_named_in_one_refusal_and_one_command_leaves_them_all_out(self):
        import subprocess

        files = {'a.js': 'x\n'}
        names = ['k%d.pem' % n for n in range(5)]
        for n, name in enumerate(names):
            files['d%d/%s' % (n % 3, name)] = self.KEY
        c = self.project(files)
        for name in names:  # a change to each, so that a diff would show it
            path = next(c.wt.glob('**/' + name))
            path.write_text(self.KEY + 'more\n')
        (c.wt / 'a.js').write_text('changed\n')
        said = self.run_in(c, 'git diff')
        self.assertEqual(said['decision'], 'block')
        for name in names:
            self.assertIn(name, said['reason'].split(': run it')[0])  # the sentence names every one
        way = self.printed(said)
        self.assertFalse(self.run_in(c, way), way)
        out = subprocess.run(way, shell=True, cwd=str(c.wt), capture_output=True, text=True)  # real git
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('a.js', out.stdout)
        self.assertNotIn('.pem', out.stdout)

    def test_past_ten_files_no_command_is_printed_and_the_sentence_says_to_name_the_folders(self):
        files = {'a.js': 'x\n'}
        for n in range(12):
            files['f%d/k%d.pem' % (n % 2, n)] = self.KEY
        said = self.run_in(self.project(files), 'git diff')
        self.assertEqual(said['class'], 'scope')
        self.assertNotIn('`', said['reason'])
        self.assertIn('name the folders to search', said['reason'])

    def test_a_copy_a_clone_and_an_xargs_of_the_tree_are_broad_reads(self):
        c = self.project({'a.js': 'x', '.npmrc': self.TOKEN + 'abc' + '123def456\n'})
        for cmd in ('cp -r . /tmp/cc', 'rsync -a . /tmp/cc/', 'git clone . /tmp/cl', 'git ls-files | xargs cat',
                    'git ls-files -0 | xargs -0 cat', 'ls -a | xargs -I{} cat {}'):  # fmt: skip
            self.assertEqual(self.run_in(c, cmd)['class'], 'scope', cmd)
        plain = self.project({'a.js': 'x', '.npmrc': 'save-exact=true\n'})
        for cmd in (
            'cp -r . /tmp/cc',
            'git clone . /tmp/cl',
            'git ls-files | xargs cat',
            'cp a.js /tmp/x',
            'echo x | xargs echo',
        ):
            self.assertFalse(self.run_in(plain, cmd), cmd)

    def test_the_docker_and_htpasswd_files_are_named_and_a_tfvars_file_is_judged_by_what_it_holds(self):
        c = self.project({'a.js': 'x', 'ok.tfvars': 'region = "eu-west-1"\n'})
        self.assertFalse(self.run_in(c, 'git diff'))
        c = self.project({'a.js': 'x', 'prod.tfvars': 'db_pass' + 'word = "hunter2hunter2"\n'})
        self.assertEqual(self.run_in(c, 'git diff')['decision'], 'block')
        for name in ('.dockercfg', '.htpasswd'):
            self.assertEqual(self.run_in(self.project({'a.js': 'x'}), 'cat ' + name)['decision'], 'block', name)


class RealEntry(unittest.TestCase):
    """Through `hook.decide` (the entry the pretool script calls, with the classifier): one command, a fresh context."""

    KEY = '-----BEGIN RSA ' + 'PRIVATE KEY-----\nab\n-----END RSA ' + 'PRIVATE KEY-----\n'
    TOKEN = '//r.example/:_auth' + 'Token=abc123' + 'def456\n'

    def project(self, files, then=None):
        import subprocess

        from test_hook import Ctx

        c = Ctx()

        def git(*a):
            argv = ['git', '-c', 'user.name=a', '-c', 'user.email=a@a', *a]
            subprocess.run(argv, cwd=str(c.wt), check=True, capture_output=True)

        for f, text in files.items():
            (c.wt / f).parent.mkdir(parents=True, exist_ok=True)
            (c.wt / f).write_bytes(text if isinstance(text, bytes) else text.encode())
        git('init', '-q')
        git('add', '-A')
        git('commit', '-qm', 'x')
        for f, text in (then or {}).items():
            (c.wt / f).write_text(text)
        return c

    def decide(self, files, cmd, then=None):
        from test_hook import bash

        c = self.project(files, then)
        return hook.decide(bash(cmd), c.ctx), c

    def printed(self, said):
        import re

        found = re.search(r'`([^`]+)`', said['reason'])
        self.assertIsNotNone(found, 'the refusal prints no command: %s' % said['reason'])  # a Mac's run says which
        return found[1]

    def run_printed(self, files, cmd):
        from test_hook import bash

        said, c = self.decide(files, cmd)
        self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        again = hook.decide(bash(self.printed(said)), c.ctx)
        self.assertEqual(again['decision'], 'allow', '%s -> %s: %s' % (cmd, self.printed(said), again.get('reason')))


class TheRealEntryRunsThePrintedWayOutAndJudgesTheTipAndMore(RealEntry):
    def test_the_printed_command_runs_for_a_dot_named_file_and_a_deep_one_in_every_tool(self):
        files = {
            'a.js': 'x',
            '.npmrc': self.TOKEN,
            'test/fixtures/fake.pem': self.KEY,
            'pkg/.npmrc': 'save-exact=true\n',
        }
        for cmd in ('git diff', 'git grep x', 'git log -p', 'grep -rn x .', 'rg x', 'git archive -o /tmp/o.tar HEAD'):
            self.run_printed(files, cmd)

    def test_the_sentence_says_that_plain_files_of_the_same_name_are_left_out_and_counts_past_ten(self):
        said, _ = self.decide({'a.js': 'x', '.npmrc': self.TOKEN, 'pkg/.npmrc': 'save-exact=true\n'}, 'git diff')
        self.assertIn('leaves out every file of those names', said['reason'])
        many = {'a.js': 'x'}
        many.update({'f%d/k%d.pem' % (n % 3, n): self.KEY for n in range(13)})
        said, _ = self.decide(many, 'git diff')
        self.assertIn('and 3 more', said['reason'])
        self.assertNotIn('`', said['reason'])

    def test_a_name_the_shell_reads_as_more_than_a_name_prints_no_command_and_does_not_halt(self):
        for name in ("q'uote.key", 'a b.key', 'a"b.key', 'a$b.key', 'br[1].key', 'br{1}.key', 'st*r.key', 'q?.key'):
            said, _ = self.decide({'a.js': 'x', name: self.KEY}, 'git diff')
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), name)
            self.assertNotIn('`', said['reason'], name)
            self.assertIn('name the folders to search', said['reason'], name)

    def test_the_tip_is_judged_as_well_as_the_disk(self):
        for cmd in ('git diff', 'git show HEAD', 'git grep x HEAD', 'git log -p'):
            said, _ = self.decide({'a.js': 'x', '.npmrc': self.TOKEN}, cmd, then={'.npmrc': 'save-exact=true\n'})
            self.assertEqual(said['decision'], 'block', cmd)  # the disk is plain and the tip holds the token
        said, _ = self.decide({'a.js': 'x', '.npmrc': 'save-exact=true\n'}, 'git diff', then={'.npmrc': self.TOKEN})
        self.assertEqual(said['decision'], 'block')  # and the other way
        said, _ = self.decide({'a.js': 'x', '.npmrc': 'save-exact=true\n'}, 'git diff', then={'a.js': 'y'})
        self.assertEqual(said['decision'], 'allow')

    def test_an_archive_a_recursive_diff_and_a_pipeline_are_judged_like_a_copy(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            'git archive HEAD | tar -x',
            'git archive -o /tmp/o.tar HEAD',
            'diff -r . /tmp/zz_none',
            'diff -ru . ../x',
        ):
            self.assertEqual(self.decide(files, cmd)[0]['class'], 'scope', cmd)
        said, _ = self.decide(files, 'git archive HEAD | tar -x')
        self.assertNotIn('`', said['reason'])
        self.assertIn('put the exclusion on the command that reads', said['reason'])

    def test_a_folder_outside_the_tree_is_looked_through_and_a_big_one_is_refused(self):
        from freshstart import reads
        from test_hook import bash

        c = self.project({'a.js': 'x'})
        copy = c.tmp / 'copy'
        (copy / 'sub').mkdir(parents=True)
        patch = mock.patch.object(hook, 'TMP_DIRS', hook.TMP_DIRS + (str(c.tmp.resolve()),))
        patch.start()  # a read in the test's own folder is allowed
        self.addCleanup(patch.stop)
        (copy / 'sub' / '.npmrc').write_text(self.TOKEN)
        self.assertEqual(hook.decide(bash('grep -rn x %s' % copy), c.ctx)['class'], 'scope')
        (copy / 'sub' / '.npmrc').write_text('save-exact=true\n')
        c = self.project({'a.js': 'x'})
        self.assertEqual(hook.decide(bash('grep -rn x %s' % copy), c.ctx)['decision'], 'allow')
        for n in range(40):
            (copy / ('f%d.txt' % n)).write_text('x')
        c = self.project({'a.js': 'x'})
        with mock.patch.object(reads.outside, '__defaults__', (30, 8.0)):
            said = hook.decide(bash('grep -rn x %s' % copy), c.ctx)
        self.assertEqual(said['decision'], 'block')
        self.assertIn('too big to look through', said['reason'])

    def test_the_names_and_shapes_the_content_test_reads(self):
        for text in (
            'PASS' + 'PHRASE=hunter2hunter2\n', 'AWS_ACCESS_' + 'KEY=AKIAexample12345\n', 'AU' + 'TH=hunter2hunter2\n',
            'BEA' + 'RER: hunter2hunter2\n', 'CREDEN' + 'TIALS=hunter2hunter2\n',
            'SENTRY_D' + 'SN=https://k' + '@o.example/1\n',
            'tok' + 'ens = ["abc123def456", "ghi789"]\n', 'pass' + 'word:\n  - hunter2hunter2\n',
            'user:$apr1$' + 'abcdefgh$ijklmnopqrstuvwxyz0123\n', 'user:{SHA}' + 'W6ph5Mm5Pz8GgiULbPgzG37mj9g=\n',
            'save-exact=true\nnote=' + 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8\n',
        ):  # fmt: skip
            self.assertEqual(self.decide({'a.js': 'x', '.npmrc': text}, 'git diff')[0]['decision'], 'block', text)
        for text in ('author = Jane Doe\n', 'registry=https://registry.example/\n', 'AUTH=${AUTH_VALUE}\n'):
            self.assertEqual(self.decide({'a.js': 'x', '.npmrc': text}, 'git diff')[0]['decision'], 'allow', text)

    def test_a_htpasswd_file_a_bare_value_and_odd_names_are_credential_files(self):
        bare = 'a3f9c2d7e1b04856a3f9c2d7e1b04856a3f9c2d7e1b04856\n'
        for name, text in (
            ('.htpasswd', 'user:$apr1$abcdefgh$ijklmnopqrstuvwxyz0123\n'),
            ('id.key', bare),
            ('a$b.key', self.KEY),
            ('br[1].key', self.KEY),
        ):
            self.assertEqual(self.decide({'a.js': 'x', name: text}, 'git diff')[0]['decision'], 'block', name)
        said, _ = self.decide({'a.js': 'x', 'br[1].key': self.KEY}, "cat 'br[1].key'")
        self.assertIn(said['decision'], ('block', 'stop'))  # a named read halts

    def test_literal_pathspecs_and_a_ripgrep_config_make_an_exclusion_untrusted(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN, 'd/k.pem': self.KEY}
        for cmd in (
            "GIT_LITERAL_PATHSPECS=1 git diff -- . ':(exclude,glob)**/.npmrc' ':(exclude,glob)**/k.pem'",
            "git --literal-pathspecs diff -- . ':(exclude,glob)**/.npmrc' ':(exclude,glob)**/k.pem'",
            "RIPGREP_CONFIG_PATH=/x rg y -g '!k.pem'",
        ):
            self.assertEqual(self.decide(files, cmd)[0]['decision'], 'block', cmd)

    def test_the_secret_scan_of_the_kit_is_what_finds_a_token_under_a_name_the_content_test_does_not_know(self):
        from sfk import leaks

        said, _ = self.decide(
            {'a.js': 'x', '.npmrc': 'save-exact=true\nnote=' + 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8\n'},
            'git diff',
        )
        self.assertEqual(said['decision'], 'block')
        with mock.patch.object(leaks, 'scan_text', lambda *a, **k: []):
            said, _ = self.decide(
                {'a.js': 'x', '.npmrc': 'save-exact=true\nnote=' + 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8\n'},
                'git diff',
            )
        self.assertEqual(said['decision'], 'allow')  # without the scan the shape under that name passes: the pin


class MagicPathspecsADirectoryChangeTheCacheAndTheBounds(RealEntry):
    """The same real entry, for: a pathspec's magic, a read in a folder the line moves to, the tip's cache, the bounds
    of a folder outside the tree, more shapes of a secret, and an exclusion word inside a quoted program."""

    def test_a_magic_pathspec_with_a_glob_reads_the_file_without_naming_it(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN, 'pkg/.npmrc': 'save-exact=true\n'}
        for cmd in (
            "git diff -- ':(icase)*RC'",
            "git diff -- ':!x' ':(icase)*C'",
            "git grep x -- ':(glob,icase)**/*RC'",
            "git log -p -- ':(top)*rc'",
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        self.run_printed(files, "git diff -- ':(icase)*RC'")
        for cmd in ("git diff -- ':(icase).NPMRC'", "git show HEAD -- ':(icase)*.NPMRC'"):
            self.assertIn(self.decide(files, cmd)[0]['decision'], ('block', 'stop'), cmd)
        self.assertEqual(self.decide(files, "git diff -- ':(icase)README'")[0]['decision'], 'allow')
        self.assertEqual(self.decide(files, "git diff -- ':(icase)*.JS'")[0]['decision'], 'allow')

    def copy(self, c, name='copy', git=True, files=None):
        import subprocess

        patch = mock.patch.object(hook, 'TMP_DIRS', hook.TMP_DIRS + (str(c.tmp.resolve()),))
        patch.start()  # a read in the test's own folder is allowed: only the secret rule is under test
        self.addCleanup(patch.stop)
        copy = c.tmp / name
        copy.mkdir()
        for f, text in (files or {'a.js': 'x', '.npmrc': self.TOKEN}).items():
            (copy / f).write_text(text)
        if git:
            for a in (
                ['init', '-q'],
                ['add', '-A'],
                ['-c', 'user.name=a', '-c', 'user.email=a@a', 'commit', '-qm', 'x'],
            ):
                subprocess.run(['git', *a], cwd=str(copy), check=True, capture_output=True)
        return copy

    def test_a_directory_change_of_the_line_is_the_folder_a_broad_read_is_judged_in(self):
        from test_hook import bash

        for git in (False, True):
            for cmd in (
                'cd %s && grep -rn x .',
                'pushd %s && grep -rn x .',
                '(cd %s && grep -r x .)',
                'cd %s; rg --hidden x',
                'git -C %s grep --no-index x',
                'git -C %s grep x',
            ):
                c = self.project({'a.js': 'x'})
                copy = self.copy(c, git=git)
                said = hook.decide(bash(cmd % copy), c.ctx)
                self.assertEqual((said['decision'], said['class']), ('block', 'scope'), (git, cmd))
            c = self.project({'a.js': 'x'})
            copy = self.copy(c, git=git, files={'a.js': 'x', '.npmrc': 'save-exact=true\n'})
            for cmd in ('cd %s && grep -rn x .', 'cd %s && ls', 'git -C %s status'):
                self.assertEqual(hook.decide(bash(cmd % copy), c.ctx)['decision'], 'allow', (git, cmd))

    def test_no_command_is_printed_for_a_clone_or_a_form_that_keeps_what_was_refused(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            'git clone . ../elsewhere',
            'GIT_LITERAL_PATHSPECS=1 git diff',
            'git --literal-pathspecs diff',
            'RIPGREP_CONFIG_PATH=/x rg --hidden y',
            "grep -rn 'a$' .",
            'echo $X; grep -rn x .',
            'grep -rn x $(echo .)',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertNotIn('`', said['reason'], cmd)

    def test_the_tips_copies_are_read_in_one_call_however_many_files_there_are(self):
        import subprocess

        from test_hook import bash

        files = {'a.js': 'x', **{'d%d/.env' % n: 'save-exact=true\n' for n in range(6)}, '.npmrc': self.TOKEN}
        c = self.project(files)
        calls = []
        real = subprocess.run

        def counting(argv, *a, **k):
            calls.append(list(argv))
            return real(argv, *a, **k)

        with mock.patch.object(subprocess, 'run', counting):
            said = hook.decide(bash('git diff'), c.ctx)
        self.assertEqual(said['decision'], 'block')
        self.assertEqual(len([x for x in calls if 'cat-file' in x]), 1)
        from freshstart import reads

        plain = self.project({'a.js': 'x', '.env': 'save-exact=true\n'})
        self.assertEqual(hook.decide(bash('git diff'), plain.ctx)['decision'], 'allow')
        plain = self.project({'a.js': 'x', '.env': 'save-exact=true\n'})
        with mock.patch.object(reads, 'tips', lambda *a: None):  # git did not answer: fails closed
            self.assertEqual(hook.decide(bash('git diff'), plain.ctx)['decision'], 'block')

    def test_only_a_word_of_the_reading_command_itself_leaves_a_file_out(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            'grep -rn _auth . ; true --exclude=.npmrc',
            "rg --hidden _auth; echo -g '!.npmrc'",
            "git grep -n '' && git ls-files -- ':!.npmrc'",
            "git log -p && git log --oneline -- ':(exclude).npmrc'",
            "git show HEAD; git show HEAD -- ':(exclude,glob)**/.npmrc'",
            "echo '--exclude=.npmrc'; grep -rn _auth .",
            "printf '%s' '--exclude=.npmrc'; grep -rn _auth .",
            'grep -rn _auth . || true --exclude=.npmrc',
            'git grep _auth # --exclude=.npmrc',
            "git grep _auth # ':!.npmrc'",
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        plain, _ = self.decide(files, 'git grep _auth')
        commented, _ = self.decide(files, 'git grep _auth # --exclude=.npmrc')
        self.assertEqual(self.printed(commented), self.printed(plain))  # the same way out as the plain read
        self.run_printed(files, 'git grep _auth # a note')
        said, _ = self.decide(files, "git grep _auth -- . ':(exclude,glob)**/.npmrc' # a note")
        self.assertEqual(said['decision'], 'allow')  # its own word, before a comment, still leaves it out

    def test_the_way_out_is_printed_only_for_a_line_of_one_command_and_goes_after_its_words(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            '(git grep x)',
            '{ git grep x; }',
            'git grep x | head',
            'cd .; git grep x; cd -',
            'git grep x && echo done',
            'git diff 2>&1 | head',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertNotIn('`', said['reason'], cmd)
            self.assertIn('put the exclusion on the command that reads', said['reason'], cmd)
        self.run_printed(files, 'git diff 2>&1')
        self.run_printed(files, 'git grep x # a note; with a semicolon')

    def test_env_dash_c_and_a_tilde_plus_move_to_a_folder_the_read_is_judged_in(self):
        from test_hook import bash

        for cmd in (
            'env -C %s git grep x',
            'env -C %s grep -rn x .',
            'env --chdir=%s grep -rn x .',
            'env -C %s FOO=1 git grep x',
        ):
            c = self.project({'a.js': 'x'})
            copy = self.copy(c)
            said = hook.decide(bash(cmd % copy), c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        c = self.project({'a.js': 'x'})
        copy = self.copy(c, files={'a.js': 'x', '.npmrc': 'save-exact=true\n'})
        for cmd in ('env -C %s git grep x', 'env -C %s ls'):
            self.assertEqual(hook.decide(bash(cmd % copy), c.ctx)['decision'], 'allow', cmd)
        for cmd in ('cd ~+/../other && git grep x', 'cd ~- && git grep x'):
            c = self.project({'a.js': 'x'})
            said = hook.decide(bash(cmd), c.ctx)
            self.assertEqual(said['decision'], 'block', cmd)

    def test_a_refused_folder_outside_the_tree_prints_no_command(self):
        from test_hook import bash

        c = self.project({'a.js': 'x'})
        copy = self.copy(c, git=False)
        said = hook.decide(bash('grep -rn x %s' % copy), c.ctx)
        self.assertEqual((said['decision'], said['class']), ('block', 'scope'))
        self.assertNotIn('`', said['reason'])

    def test_a_command_after_a_bracket_and_a_semicolon_is_a_command_of_its_own(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            '(true); git grep _auth',
            'true; (true); git grep _auth',
            '(cd /tmp); git grep _auth',
            'git grep _auth',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)

    def test_only_the_exclusion_the_kit_prints_at_the_end_is_honoured(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN, 'k.pem': self.KEY}
        both = ' --exclude=.npmrc --exclude=k.pem'
        for cmd in (
            'grep -rn _auth . --exclude=.npmrc',
            'grep -rn _auth . --exclude=k.pem',
            "grep -rn _auth . --exclude='.np*' --exclude=k.pem",
            'grep -rn _auth -- . --exclude=.npmrc' + ' --exclude=k.pem',
            'grep -rn _auth . -- --exclude=.npmrc' + ' --exclude=k.pem',
            "rg --hidden _auth -- . -g '!.npmrc' -g '!k.pem'",
            "rg --hidden _auth -g '!.npmrc' -g '!k.pem' -g '*rc'",
            "rg --hidden _auth -g '!.npmrc'",
            'grep -rn -e _auth -e --exclude=.npmrc .',
            'git grep -e _auth -e --exclude=.npmrc',
            'grep -rn _auth . --label' + both,
            'grep -rn _auth . -e' + both,
            'grep -rnf' + both,
            "git grep _auth -- . ':(exclude)**/.npmrc' ':(exclude)**/k.pem'",
            "git grep _auth -- . ':!.npmrc' ':!k.pem'",
            "git grep _auth ':(exclude,glob)**/.npmrc' ':(exclude,glob)**/k.pem'",
            "git grep _auth -- ':(exclude,glob)**/.npmrc' ':(exclude,glob)**/k.pem' .",
            'grep -rn _auth' + both + ' .',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        for cmd in (
            'grep -rn _auth .' + both,
            'grep -rn _auth . --exclude=k.pem --exclude=.npmrc',
            "rg --hidden _auth -g '!.npmrc' -g '!k.pem'",
            "rg --hidden _auth -g '!k.pem' -g '!.npmrc'",
            "git grep _auth -- . ':(exclude,glob)**/.npmrc' ':(exclude,glob)**/k.pem'",
            "git grep _auth -- . ':(exclude,glob)**/k.pem' ':(exclude,glob)**/.npmrc'",
        ):
            self.assertEqual(self.decide(files, cmd)[0]['decision'], 'allow', cmd)

    def linked(self, secret=True, plain=False):
        """A project with `lnk` leading to a folder outside the tree and `lnhome` to the folder that holds it."""
        c = self.project({'a.js': 'x', 'plain/c.js': 'z'})
        files = {'b.js': 'y', **({'.env': self.TOKEN} if secret else {})}
        out = self.copy(c, name='pz_out', git=False, files=files)
        (c.wt / 'lnk').symlink_to(out)
        (c.wt / 'lnhome').symlink_to(c.tmp)
        return c

    def hit(self, c, cmd):
        from test_hook import bash

        return hook.decide(bash(cmd.replace('TMP', str(c.tmp))), c.ctx)

    def test_a_glob_or_a_brace_list_is_expanded_as_the_shell_does_and_every_result_is_judged_as_typed(self):
        for cmd in (
            'grep -r x lnk*',
            'grep -r x ln?',
            'grep -r x l[n]k',
            'grep -r x ./lnk*',
            'grep -r x lnhome/pz_*',
            'grep -r x {plain,lnk}',
            'grep -r x TMP/pz_*',
            'rg --hidden x lnk*',
            'find lnk* -exec cat {} +',
            'git grep --no-index x lnk*',
            'git grep x -- lnk*',
        ):
            said = self.hit(self.linked(), cmd)
            if 'TMP' in cmd:  # the folder of the test may hold a hidden part, which a pattern is refused for by itself
                self.assertIn(said['decision'], ('block', 'stop'), cmd)
            else:
                self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        for cmd in ('grep -r x lnk*', 'grep -r x {plain,lnk}', 'grep -r x lnhome/pz_*'):
            self.assertEqual(self.hit(self.linked(secret=False), cmd)['decision'], 'allow', cmd)  # nothing to hide
        said = self.hit(self.linked(), 'grep -r x ~-/lnk')
        self.assertEqual(said['class'], 'scope')  # the folder the shell was in is not known
        self.assertIn('write the folder out', said['reason'])

    def test_a_pattern_that_makes_too_many_paths_is_not_judged(self):
        from freshstart import reads

        with mock.patch.object(reads.expand, '__defaults__', (3,)):
            c = self.project({'a.js': 'x', **{'d%d/f.js' % n: 'y' for n in range(8)}})
            for n in range(8):
                (c.wt / ('w%d' % n)).write_text('z')
            said = self.hit(c, 'grep -r x w*')
        self.assertEqual((said['decision'], said['class']), ('block', 'scope'))
        self.assertIn('name the folders to search', said['reason'])

    def test_a_tilde_plus_is_the_folder_the_shell_is_in(self):
        for cmd in ('grep -r x ~+/lnk', 'grep -r x ~+/lnk/', 'cd ~+ && grep -r x lnk'):
            said = self.hit(self.linked(), cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)

    def test_a_reader_given_its_paths_by_xargs_or_find_is_judged_over_the_links_it_could_be_given(self):
        for cmd in (
            'echo lnk | xargs grep -r x',
            'xargs -I{} grep -r x {}',
            'ls | xargs grep -r x',
            'ls -d lnk* | xargs grep -r x',
            'find . -maxdepth 1 -type l -exec grep -r x {} +',
            "find . -name 'ln*' -exec grep -r x {} +",
            'find . -type l -exec cat {} +',
        ):
            said = self.hit(self.linked(), cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        for cmd in (
            'echo a.js | xargs grep -r x',
            'ls | xargs grep -r x',
            "find . -name '*.js' -exec grep -r x {} +",
            "find . -maxdepth 1 -name 'zz*' -exec grep -r x {} +",
            'find . -name x',
        ):
            self.assertEqual(self.hit(self.linked(secret=False), cmd)['decision'], 'allow', cmd)
        self.assertEqual(self.hit(self.linked(), "find . -name 'zz*' -exec grep -r x {} +")['decision'], 'allow')

    def test_a_reader_that_follows_links_is_judged_over_the_links_below_its_paths_and_a_link_made_here_is_refused(self):
        for cmd in (
            'grep -R x .',
            'grep --dereference-recursive x .',
            'rg -L --hidden x .',
            'rg --follow --hidden x .',
            'tar -ch . -f /tmp/zz.tar',
            'cp -rL . /tmp/zz-copy',
            'rsync -rL ./ /tmp/zz-copy',
            'find -L . -exec cat {} +',
        ):
            said = self.hit(self.linked(), cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertEqual(self.hit(self.linked(secret=False), cmd)['decision'], 'allow', cmd)
        for cmd in (
            'ln -s /tmp/zz mk && grep -R x .',
            'ln -sf /tmp/zz mk; rg -L x .',
            'ln -s /tmp/zz mk && cp -rL . /tmp/zz-copy',
        ):
            said = self.hit(self.linked(secret=False), cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertIn('make the link in one command', said['reason'], cmd)
        self.assertEqual(self.hit(self.linked(), 'grep -R x plain')['decision'], 'allow')  # below its own paths only
        self.assertEqual(self.hit(self.linked(), 'find . -name x')['decision'], 'allow')  # a listing of names
        self.assertEqual(self.hit(self.linked(), 'find -L . -name x')['decision'], 'allow')
        c = self.linked(secret=False)  # a link below the depth find is given leads to a folder with a secret
        deep = self.copy(c, name='pz_deep', git=False, files={'.env': self.TOKEN})
        (c.wt / 'lnhome').unlink()  # (it leads to the folder that holds `deep`)
        (c.wt / 'plain' / 'deep').symlink_to(deep)
        self.assertEqual(self.hit(c, 'find . -maxdepth 1 -type l -exec grep -r x {} +')['decision'], 'allow')
        self.assertEqual(self.hit(c, 'find . -maxdepth 2 -type l -exec grep -r x {} +')['decision'], 'block')
        self.assertEqual(self.hit(c, 'find . -type l -exec grep -r x {} +')['decision'], 'block')

    def test_tar_and_zip_follow_links_too_and_a_pattern_may_follow_the_dashes(self):
        for cmd in (
            'tar chf /tmp/zz.tar plain',
            'tar czhf /tmp/zz.tgz .',
            'tar -h -cf /tmp/zz.tar .',
            'tar --dereference -cf /tmp/zz.tar .',
            'zip -r /tmp/zz.zip .',
            'zip /tmp/zz.zip -r .',
        ):
            said = self.hit(self.linked(secret=False), 'ln -s /tmp/zz mk; ' + cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertIn('make the link in one command', said['reason'], cmd)
        for cmd in (
            'tar chf /tmp/zz.tar .',
            'tar czhf /tmp/zz.tgz .',
            'tar --dereference -cf /tmp/zz.tar .',
            'zip -r /tmp/zz.zip .',
        ):
            self.assertEqual(self.hit(self.linked(), cmd)['decision'], 'block', cmd)
            self.assertEqual(self.hit(self.linked(secret=False), cmd)['decision'], 'allow', cmd)
        for cmd in ('zip -ry /tmp/zz.zip .', 'zip -y -r /tmp/zz.zip .', 'tar cf /tmp/zz.tar .'):  # links kept as links
            self.assertEqual(self.hit(self.linked(), cmd)['decision'], 'allow', cmd)
        c = self.project({'a.js': 'x', '.npmrc': self.TOKEN, 'plain/c.js': 'z'})  # a pattern after the dashes
        self.assertEqual(hook.decide(__import__('test_hook').bash('grep -rn -- -x plain'), c.ctx)['decision'], 'allow')
        said = hook.decide(__import__('test_hook').bash('grep -rn -- -x .'), c.ctx)
        self.assertEqual((said['decision'], said['class']), ('block', 'scope'))
        self.assertNotIn('`', said['reason'])  # no command can stand after a bare `--`

    def test_the_links_of_a_big_folder_are_refused_past_their_count_and_their_time(self):
        from freshstart import reads

        for limit, seconds in ((3, 5.0), (20000, 0.0)):
            c = self.linked(secret=False)
            for n in range(10):
                (c.wt / ('w%d.txt' % n)).write_text('z')
            with mock.patch.object(reads.links, '__defaults__', (limit, seconds)):
                said = self.hit(c, 'grep -R x .')
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), (limit, seconds))
            self.assertIn('too many to look through', said['reason'])

    def test_a_grep_is_read_as_getopt_reads_it(self):
        from test_hook import bash

        spellings = (
            'grep --directories=rec _auth %s',
            'grep --dir=recurse _auth %s',
            'grep --director=recurse _auth %s',
            'grep --dir rec _auth %s',
            'grep --dereference-rec _auth %s',
            'grep --recurs _auth %s',
            'grep --rec _auth %s',
            'grep -e _auth -d recurse %s',
            'grep -e _auth -d recurse',
            'grep -m 1 -r _auth',
            'grep -r -A 3 _auth',
            'grep -r --max-count 1 _auth',
            'grep -r --include=x _auth',
            'grep -rn -m1 _auth',
            'grep -d recurse -e _auth',
            'grep $X _auth',
            'ugrep --recurs _auth %s',
        )
        for cmd in spellings:
            c = self.project({'a.js': 'x', '.npmrc': self.TOKEN})
            said = hook.decide(
                bash(cmd.replace(' %s', '') if cmd.endswith('%s') and False else cmd % '.' if '%s' in cmd else cmd),
                c.ctx,
            )
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            if '%s' in cmd:
                c = self.project({'a.js': 'x'})
                copy = self.copy(c, name='g%d' % len(cmd), git=False, files={'a.js': 'x', '.npmrc': self.TOKEN})
                said = hook.decide(bash(cmd % copy), c.ctx)
                self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        for cmd in (
            'grep --dir=skip _auth .',
            'grep --dev=recurse _auth a.js',  # an action of --devices, no search of a tree
            'grep -d re _auth .',  # `re` could be read or recurse: grep refuses it
            'grep -A 3 _auth a.js',
            'grep -m 1 -e _auth a.js',
            'grep --exclude-dir=x _auth a.js',
            'grep --reg _auth a.js',
        ):
            c = self.project({'a.js': 'x', '.npmrc': self.TOKEN})
            self.assertEqual(hook.decide(bash(cmd), c.ctx)['decision'], 'allow', cmd)

    def test_a_substitution_among_the_words_of_a_search_is_not_judged(self):
        for cmd in (
            'grep $(echo -r) _auth .',
            'grep `echo -r` _auth .',
            'rg $(echo --hidden) _auth .',
            'grep $(echo -r) _auth TMP/pz',
        ):
            said = self.hit(self.linked(secret=False), cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertIn('is not judged', said['reason'])
        self.assertEqual(self.hit(self.linked(secret=False), 'grep -n "$PAT" a.js')['decision'], 'allow')

    def test_every_spelling_of_a_recursive_search_is_a_tree_search(self):
        from test_hook import bash

        spellings = (
            'grep -d recurse _auth %s',
            'grep -d=recurse _auth %s',
            'grep -drecurse _auth %s',
            'grep -nd recurse _auth %s',
            'grep --directories=recurse _auth %s',
            'grep --directories recurse _auth %s',
            'egrep -d recurse _auth %s',
            'fgrep --directories=recurse _auth %s',
            'rgrep _auth %s',
            'zgrep -r _auth %s',
            'zegrep -R _auth %s',
            'ugrep -r _auth %s',
            'ug -r _auth %s',
            'grep --dereference-recursive _auth %s',
        )
        for cmd in spellings:
            c = self.project({'a.js': 'x', '.npmrc': self.TOKEN})
            said = hook.decide(bash(cmd % '.'), c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            c = self.project({'a.js': 'x'})
            copy = self.copy(c, name='out%d' % len(cmd), git=False, files={'a.js': 'x', '.npmrc': self.TOKEN})
            said = hook.decide(bash(cmd % copy), c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        self.run_printed({'a.js': 'x', '.npmrc': self.TOKEN}, 'rgrep _auth .')
        self.run_printed({'a.js': 'x', '.npmrc': self.TOKEN}, 'grep -d recurse _auth .')
        for cmd in ('grep -d skip _auth .', 'ugrep _auth .', 'grep -d read _auth a.js', 'grep _auth a.js'):
            c = self.project({'a.js': 'x', '.npmrc': self.TOKEN})
            self.assertEqual(hook.decide(bash(cmd), c.ctx)['decision'], 'allow', cmd)

    def test_a_link_is_judged_as_the_folder_it_leads_to(self):
        from test_hook import bash

        for kind in ('outside', 'inside'):
            for cmd in ('grep -r x ln', 'grep -r x ln/', 'grep -r x ./ln', 'rg --hidden x ln', 'cd ln && grep -r x .'):
                c = self.project({'a.js': 'x', 'real/.env': self.TOKEN, 'real/b.js': 'y'})
                if kind == 'outside':
                    target = self.copy(c, git=False, files={'b.js': 'y', '.env': self.TOKEN})
                else:
                    target = c.wt / 'real'
                (c.wt / 'ln').symlink_to(target)
                said = hook.decide(bash(cmd), c.ctx)
                self.assertEqual((said['decision'], said['class']), ('block', 'scope'), (kind, cmd))
                if 'cd ln' not in cmd:
                    self.assertIn('ln/.env' if kind == 'outside' else '.env', said['reason'], (kind, cmd))
            c = self.project({'a.js': 'x'})  # by the real name, as before
            target = self.copy(c, git=False, files={'b.js': 'y', '.env': self.TOKEN})
            said = hook.decide(bash('grep -r x %s' % target), c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'))
        c = self.project(
            {'a.js': 'x', 'real/.env': self.TOKEN}
        )  # the folder the command runs in is itself reached by a link
        (c.wt / 'ln').symlink_to(c.wt / 'real')
        (c.tmp / 'via').symlink_to(c.wt)
        for cmd in ('grep -r x ln', 'grep -r x real'):
            call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(c.tmp / 'via')}
            said = hook.check(call, c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
        c = self.project({'a.js': 'x'})  # a link to a folder with nothing to hide is read
        target = self.copy(c, git=False, files={'b.js': 'y'})
        (c.wt / 'ln').symlink_to(target)
        for cmd in ('grep -r x ln', 'cd ln && grep -r x .'):
            self.assertEqual(hook.decide(bash(cmd), c.ctx)['decision'], 'allow', cmd)

    def test_a_redirection_that_ends_the_command_is_no_part_of_the_tail_and_the_way_out_goes_before_it(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            'grep -rn x . --exclude=.npmrc 2>/dev/null',
            'grep -rn x . --exclude=.npmrc > out',
            'grep -rn x . --exclude=.npmrc 2>&1',
            'grep -rn x . --exclude=.npmrc >> out 2>&1',
            "rg --hidden x -g '!.npmrc' 2>&1",
            "git grep x -- . ':(exclude,glob)**/.npmrc' > out",
        ):
            self.assertEqual(self.decide(files, cmd)[0]['decision'], 'allow', cmd)
        for cmd in ('grep -rn x . -e --exclude=.npmrc 2>&1', 'grep -rn x . -- --exclude=.npmrc > out'):
            self.assertEqual(self.decide(files, cmd)[0]['decision'], 'block', cmd)
        for cmd in ('grep -rn x . 2>&1', 'grep -rn x . > out', 'git grep x 2>/dev/null', 'rg --hidden x >> out 2>&1'):
            said, _ = self.decide(files, cmd)
            self.assertRegex(
                self.printed(said), r'(--exclude=\.npmrc|-g .!\.npmrc.|\.npmrc.) *(>>? out|2>&1|2>/dev/null)', cmd
            )
            self.run_printed(files, cmd)

    def test_the_space_form_of_a_greps_exclude_is_no_read_of_the_name_it_leaves_out(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN, 'k.pem': self.KEY}
        for cmd in (
            'grep -rn _auth . --exclude .npmrc',
            'grep -rn _auth . --exclude-dir .npmrc',
            'env grep -rn _auth . --exclude .npmrc',
            'nice -n 5 env grep -rn _auth . --exclude .npmrc',
            'grep -rn _auth . --exclude .npmrc --exclude=.npmrc',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)  # no halt
            self.run_printed(files, cmd)
        self.assertEqual(
            self.decide(files, 'grep -rn _auth . --exclude .npmrc --exclude=.npmrc --exclude=k.pem')[0]['decision'],
            'allow',
        )
        said, _ = self.decide(files, 'grep -rn _auth .npmrc --exclude .npmrc')  # a real read of the name still halts
        self.assertEqual((said['decision'], said['class']), ('stop', 'security'))

    def test_a_refusal_of_a_wrong_place_gives_the_way_out_that_runs_and_none_where_none_can_stand(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            "git grep _auth -- '*' ':(exclude)**/.npmrc'",
            "git grep _auth -- . ':!.npmrc'",
            'grep -rn _auth --exclude=.npmrc .',
            "grep -rn _auth . --exclude='.np*'",
            "rg --hidden _auth -g '!.npmrc' -g '*rc'",
        ):
            self.run_printed(files, cmd)
        for cmd in (
            'grep -rn _auth -- . --exclude=.npmrc',
            'grep -rn _auth . -- --exclude=.npmrc',
            "rg --hidden _auth -- . -g '!.npmrc'",
            'grep -rn _auth . --label',
            'grep -rn _auth . -e',
        ):
            said, _ = self.decide(files, cmd)
            self.assertEqual(said['decision'], 'block', cmd)
            self.assertNotIn('`', said['reason'], cmd)

    def test_one_plain_change_of_folder_is_followed_and_more_is_refused_with_a_read_in_the_line(self):
        from test_hook import bash

        for cmd in (
            'cd %s; cd /tmp; cd -; git grep x',
            'pushd %s; pushd /tmp; popd; git grep x',
            'cd %s; (cd /tmp); git grep x',
            'cd %s && (cd /tmp) && grep -rn x .',
            '(cd %s); git grep x',
            'OLDPWD=/tmp; cd -; git grep x',
            'cd %s; cd /tmp; git grep x',
            'popd; git grep x',
            'cd -; git grep x',
            'OLDPWD=/tmp; git grep x',
            'cd %s; cd -; grep -rn x .',
        ):
            c = self.project({'a.js': 'x'})
            copy = self.copy(c, files={'a.js': 'x', '.npmrc': 'save-exact=true\n'})
            said = hook.decide(bash(cmd % copy if '%s' in cmd else cmd), c.ctx)
            self.assertEqual((said['decision'], said['class']), ('block', 'scope'), cmd)
            self.assertIn('change folder once, plainly', said['reason'], cmd)
        for cmd in (
            'cd %s && git grep x',
            'pushd %s; grep -rn x .',
            '(cd %s && grep -rn x .)',
            'cd %s && (git grep x)',
            'cd %s; cd /tmp',  # no read in it
            'cd %s; cd -',
        ):
            c = self.project({'a.js': 'x'})
            copy = self.copy(c, files={'a.js': 'x', '.npmrc': 'save-exact=true\n'})
            self.assertEqual(hook.decide(bash(cmd % copy), c.ctx)['decision'], 'allow', cmd)

    def test_the_one_call_for_the_tips_copies_fails_closed_when_git_does_not_answer(self):
        import subprocess

        from test_hook import bash

        real = subprocess.run

        def answering(what):
            def run(argv, *a, **k):
                if 'cat-file' in argv:
                    if what is None:
                        raise OSError('no git')
                    return subprocess.CompletedProcess(argv, 0, what, b'')
                return real(argv, *a, **k)

            return run

        for what in (None, b'', b'garbage\n', b'abc blob 99999\nshort\n'):
            plain = self.project({'a.js': 'x', '.env': 'save-exact=true\n'})
            with mock.patch.object(subprocess, 'run', answering(what)):
                self.assertEqual(hook.decide(bash('git diff'), plain.ctx)['decision'], 'block', what)
        plain = self.project({'a.js': 'x', '.env': 'save-exact=true\n'})
        self.assertEqual(hook.decide(bash('git diff'), plain.ctx)['decision'], 'allow')

    def test_a_folder_outside_the_tree_is_refused_past_its_count_and_past_its_time(self):
        from freshstart import reads
        from test_hook import bash

        c = self.project({'a.js': 'x'})
        copy = self.copy(c, git=False, files={'a.js': 'x'} | {'f%d.txt' % n: 'x' for n in range(40)})
        for limit, seconds in ((30, 8.0), (2000, 0.0)):
            with mock.patch.object(reads.outside, '__defaults__', (limit, seconds)):
                c = self.project({'a.js': 'x'})
                said = hook.decide(bash('grep -rn x %s' % copy), c.ctx)
            self.assertEqual(said['decision'], 'block', (limit, seconds))
            self.assertIn('(too big to look through)', said['reason'], (limit, seconds))
        c = self.project({'a.js': 'x'})
        self.assertEqual(hook.decide(bash('grep -rn x %s' % copy), c.ctx)['decision'], 'allow')  # within both bounds

    def test_more_shapes_a_space_split_value_and_a_list_in_a_file_named_for_secrets(self):
        for name, text in (
            ('k.key', 'pass' + 'word hunter2hunter2\n'),
            ('secrets.json', '{"keys": ["a1b2c3d4e5"]}\n'),
            ('secrets.yml', 'keys:\n  - a1b2c3d4e5\n'),
            ('credentials.json', '{"names": [\n "a1b2c3d4e5"\n]}\n'),
            ('secrets.toml', "keys = ['a1b2c3d4e5']\n"),
        ):
            said, _ = self.decide({'a.js': 'x', name: text}, 'git diff')
            self.assertEqual((said['decision'], name), ('block', name), text)
        for name, text in (('secrets.json', '{"title": "x"}\n'), ('secrets.yml', 'title: x\n'), ('k.key', 'a note\n')):
            said, _ = self.decide({'a.js': 'x', name: text}, 'git diff')
            self.assertEqual((said['decision'], name), ('allow', name), text)

    def test_an_exclusion_word_inside_the_text_of_a_program_is_not_blanked(self):
        files = {'a.js': 'x', '.npmrc': self.TOKEN}
        for cmd in (
            """python3 -c "print(open('--exclude=.npmrc'[10:]).read())" """,
            """python3 -c 'print(open("--exclude=.npmrc"[10:]).read())' """,
            """node -e "console.log(require('fs').readFileSync('--exclude=.npmrc'.slice(10)))" """,
        ):
            self.assertIn(self.decide(files, cmd)[0]['decision'], ('block', 'stop'), cmd)  # a named read halts
        self.run_printed(files, 'grep -rn x .')  # the word of the command itself is still blanked


if __name__ == '__main__':
    unittest.main()
