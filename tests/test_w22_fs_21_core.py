"""The owner's one yes for one exact plan of a fresh start and the outward steps it opens (the three named places of
the steps: `yes`, `repository`, `push`): without the yes nothing is made; the yes is the owner's command, typed at a
terminal for this plan, and no other route is believed; the new repository is private, made once, and the old project
is never touched."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import real_owner_checks

from freshstart import newhome, outward, steps

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk import approvals, common, github, setupstops
from sfk.common import FactoryError

NAME = 'acme/widgets-new'


class Terminal(io.StringIO):
    def isatty(self):
        return True


def typed(text):
    return mock.patch.multiple('builtins', input=lambda prompt='': text), mock.patch('sys.stdin', Terminal(''))


def refs(root):
    out = sh('git', '-C', str(root), 'for-each-ref')
    return out + sh('git', '-C', str(root), 'config', '--list')


class TheYesAndTheOutwardSteps(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = dict(CFG, approval_store=str(self.root / 'records'), owners=['olive'])
        for p in (
            mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': tempfile.mkdtemp()}),
            mock.patch.object(approvals, 'trusted', lambda root, cfg: cfg),
        ):
            p.start()
            self.addCleanup(p.stop)
        approvals.make_key(self.root / 'records')
        real = real_owner_checks()
        real.__enter__()
        self.addCleanup(real.__exit__, None, None, None)
        self.gh = FakeGitHub()
        self.new = self.tmp / 'new'
        self.bare = self.tmp / 'new.git'
        sh('git', 'init', '-q', '--bare', str(self.bare))
        remote = mock.patch.object(setupstops, 'remote_url', lambda repo: str(self.bare))
        remote.start()
        self.addCleanup(remote.stop)
        self.plan = self.make_plan()
        self.before = refs(self.root)

    def make_plan(self, **changes):
        head = sh('git', '-C', str(self.root), 'rev-parse', 'HEAD').strip()
        return dict({'source': str(self.root), 'commit': head, 'folder': str(self.new), 'repo': NAME}, **changes)

    def say_yes(self, plan=None):
        a, b = typed(setupstops.plan_key(plan or self.plan)[2])
        with a, b:
            setupstops.record_fresh_yes(self.cfg, self.root, plan or self.plan)

    def walk(self, **kw):
        """The steps of the fresh start, with the three named places filled by `outward.hooks`."""
        return steps.run_steps(
            str(self.root),
            self.plan['commit'],
            self.new,
            hooks=outward.hooks(self.plan, self.root, self.cfg, self.gh),
            repo=NAME,
            out=lambda *a: None,
            **kw,
        )

    def test_with_no_yes_the_core_makes_no_repository_and_pushes_nothing_whoever_calls_it(self):
        with self.assertRaises(FactoryError):
            self.walk()  # the steps stop at the yes, before a folder is made
        self.assertFalse(self.new.exists())
        self.walk_home()
        with self.assertRaises(FactoryError):
            setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)  # a caller that skips the steps
        with self.assertRaises(FactoryError):
            self.walk()
        self.assertEqual(self.gh.repos, {})
        self.gh.create_private_repo(
            NAME
        )  # a repository that exists, made some other way: still no push without the yes
        with self.assertRaises(FactoryError):
            setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
        self.assertEqual(sh('git', '-C', str(self.bare), 'branch', '--list').strip(), '')
        self.assertEqual(sh('git', '-C', str(self.new), 'remote').strip(), '')

    def walk_home(self):
        """The new home as the take-over's copy step leaves it: its own git folder, its record and its made-by token."""
        newhome.make(str(self.root), self.plan['commit'], str(self.new), out=lambda *a: None)

    def test_a_yes_from_no_terminal_is_refused_and_creates_nothing(self):
        with mock.patch('sys.stdin', io.StringIO('')), self.assertRaises(FactoryError):  # the stand-in chat's way
            setupstops.record_fresh_yes(self.cfg, self.root, self.plan)
        self.walk_home()
        with self.assertRaises(FactoryError):
            setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        self.assertEqual(self.gh.repos, {})

    def test_the_wrong_name_typed_is_no_yes(self):
        a, b = typed('some other plan')
        with a, b, self.assertRaises(FactoryError):
            setupstops.record_fresh_yes(self.cfg, self.root, self.plan)
        self.assertFalse(setupstops.fresh_yes(self.cfg, self.root, self.plan))

    def test_with_the_yes_the_repository_is_private_and_the_push_landed_and_the_old_project_is_untouched(self):
        self.say_yes()
        done = self.walk()['steps']
        self.assertTrue(all(done[n]['done'] for n in ('yes', 'repository', 'push')), done)
        self.assertEqual(self.gh.repos[NAME.lower()]['private'], True)
        self.assertEqual(
            sh('git', '-C', str(self.bare), 'rev-parse', 'main').strip(),
            sh('git', '-C', str(self.new), 'rev-parse', 'HEAD').strip(),
        )
        self.assertEqual(refs(self.root), self.before)  # the old repository's refs and remotes are as they were

    def test_a_failed_push_says_the_way_back_and_a_re_run_makes_no_second_repository(self):
        self.say_yes()
        good = self.bare
        self.bare = self.tmp / 'missing.git'  # the remote the stand-in push cannot reach
        with self.assertRaises(FactoryError) as e:
            self.walk()
        self.assertIn('run the fresh start again', str(e.exception))
        sh('git', '-C', str(self.new), 'remote', 'set-url', 'origin', str(good))  # the owner's fix; the re-run follows
        self.bare = good
        done = self.walk()['steps']
        self.assertEqual(len(self.gh.repos), 1)
        self.assertTrue(done['push']['done'])

    def test_the_push_goes_only_to_the_repository_made_for_this_plan(self):
        self.say_yes()
        self.walk_home()
        with self.assertRaises(FactoryError):  # no repository was made: nothing to push to
            setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
        setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        sh('git', '-C', str(self.new), 'remote', 'add', 'origin', 'https://elsewhere.example/x.git')
        with self.assertRaises(FactoryError):  # an origin that is not that repository
            setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)

    def test_a_plan_changed_in_any_part_voids_the_yes(self):
        self.say_yes()
        for change in ({'commit': 'f' * 40}, {'folder': str(self.tmp / 'other')}, {'repo': 'acme/other'}):
            with self.subTest(change=change):
                self.assertFalse(setupstops.fresh_yes(self.cfg, self.root, self.make_plan(**change)))
        self.assertTrue(setupstops.fresh_yes(self.cfg, self.root, self.plan))

    def test_a_record_written_by_hand_is_not_the_yes(self):
        rec = {
            'item': setupstops.plan_key(self.plan)[0],
            'version': setupstops.plan_key(self.plan)[1],
            'value': 'approve',
            'who': 'olive',
            'at': common.fmt(common.now()),
            'via': 'local',
        }
        approvals.Store(self.root / 'records').put(rec)
        approvals.Store(self.root / 'records').put(
            dict(rec, at=common.fmt(common.now()).replace('0', '1'), mark='0' * 64)
        )
        self.assertFalse(setupstops.fresh_yes(self.cfg, self.root, self.plan))

    def test_an_agent_cannot_give_the_yes(self):
        with mock.patch.dict(os.environ, {'FACTORY_AGENT_RUN': '1'}), self.assertRaises(FactoryError):
            setupstops.record_fresh_yes(self.cfg, self.root, self.plan)

    def test_each_unfit_target_is_refused_and_nothing_is_made(self):
        full = self.tmp / 'full'
        full.mkdir()
        (full / 'a.py').write_text('x = 1\n')
        self.gh.create_private_repo('acme/taken')
        for name, plan, public in (
            ('public', self.plan, True),
            ('not empty', dict(self.plan, folder=str(full)), False),
            ('inside the project', dict(self.plan, folder=str(self.root / 'sub')), False),
            ('the project itself', dict(self.plan, folder=str(self.root)), False),
            ('a name that exists', dict(self.plan, repo='acme/taken'), False),
        ):
            with self.subTest(name), self.assertRaises(FactoryError):
                setupstops.fresh_targets(plan, self.root, self.gh, public)
        self.assertEqual(list(self.gh.repos), ['acme/taken'])
        setupstops.fresh_targets(self.plan, self.root, self.gh)  # the plan itself is fit

    def test_the_core_create_refuses_a_target_that_is_not_fit_even_with_the_yes(self):
        self.say_yes()
        self.new.mkdir()
        (self.new / 'a.py').write_text('x = 1\n')  # a folder that is not a repository of its own
        with self.assertRaises(FactoryError):
            setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        self.assertEqual(self.gh.repos, {})

    def test_each_outward_function_alone_refuses_a_yes_for_another_plan(self):
        self.say_yes(self.make_plan(repo='acme/other'))  # a yes, but not for this plan
        self.walk_home()
        for call in (setupstops.fresh_repo, setupstops.fresh_push):
            with self.subTest(call=call.__name__), self.assertRaises(FactoryError):
                call(self.cfg, self.root, self.plan, self.gh)
        self.assertEqual(self.gh.repos, {})

    def test_a_new_home_that_is_a_plain_sub_folder_of_the_old_project_is_never_pushed_from(self):
        sub = self.root / 'sub'
        sub.mkdir()
        plan = dict(self.plan, folder=str(sub))
        self.say_yes(plan)
        before = refs(self.root)
        for call in (setupstops.fresh_repo, setupstops.fresh_push):
            with self.subTest(call=call.__name__), self.assertRaises(FactoryError):
                call(self.cfg, self.root, plan, self.gh)
        self.assertEqual((refs(self.root), self.gh.repos), (before, {}))

    def test_a_folder_the_steps_did_not_make_is_not_pushed_from(self):
        self.say_yes()
        self.walk_home()
        (self.new / '.git' / newhome.MADE).unlink()  # a repository of the owner's own
        self.gh.create_private_repo(NAME)
        with self.assertRaises(FactoryError):
            setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)

    def test_an_address_or_a_rewrite_rule_that_sends_the_push_elsewhere_is_refused(self):
        self.say_yes()
        self.walk_home()
        setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        for args in (
            ('remote.origin.pushurl', 'https://elsewhere.example/x.git'),
            ('url.https://elsewhere.example/.pushInsteadOf', str(self.bare)),
        ):
            with self.subTest(args=args):
                sh('git', '-C', str(self.new), 'remote', 'add', 'origin', str(self.bare))
                sh('git', '-C', str(self.new), 'config', *args)
                with self.assertRaises(FactoryError):
                    setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
                sh('git', '-C', str(self.new), 'config', '--unset', args[0])
                sh('git', '-C', str(self.new), 'remote', 'remove', 'origin')
        self.assertEqual(sh('git', '-C', str(self.bare), 'branch', '--list').strip(), '')

    def test_a_name_that_is_not_a_plain_owner_and_name_is_refused_before_anything(self):
        for bad in (
            'acme/w/../../x',
            'acme/w?x=1',
            'acme/x.git',
            'acme',
            'a b/c',
            'acme/..',
            './x',
            'acme/.',
            '-a/b',
            'acme/x.',
        ):
            with self.subTest(bad=bad), self.assertRaises(FactoryError):
                setupstops.fresh_targets(dict(self.plan, repo=bad), self.root, self.gh)
        setupstops.fresh_targets(dict(self.plan, repo='Acme/w.i-d_e'), self.root, self.gh)

    def test_a_second_process_after_a_failed_push_goes_on_to_the_push(self):
        self.say_yes()
        good, self.bare = self.bare, self.tmp / 'missing.git'
        with self.assertRaises(FactoryError):
            self.walk()
        self.bare = good
        sh('git', '-C', str(self.new), 'remote', 'remove', 'origin')
        self.assertTrue(
            self.walk()['steps']['push']['done']
        )  # new hooks, as a new process has: only the state record is read
        self.assertEqual(len(self.gh.repos), 1)

    def test_a_token_that_is_not_the_records_or_a_folder_that_is_not_the_plans_is_refused(self):
        self.say_yes()
        self.walk_home()
        self.gh.create_private_repo(NAME)
        token = self.new / '.git' / newhome.MADE
        for said in ('', 'another token'):  # an empty file, and one that is not the record's
            token.write_text(said)
            with self.subTest(said=said), self.assertRaises(FactoryError):
                setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
        other = self.tmp / 'owners-own'  # another repository of the owner's, with a token that exists
        sh('git', 'clone', '-q', str(self.root.parent / 'origin.git'), str(other))
        (other / '.git' / newhome.MADE).write_text('anything')
        with self.assertRaises(FactoryError):
            setupstops.fresh_push(self.cfg, self.root, dict(self.plan, folder=str(other)), self.gh)

    def test_a_setting_that_steers_git_in_the_new_homes_own_file_is_refused_and_named(self):
        self.say_yes()
        self.walk_home()
        self.gh.create_private_repo(NAME)
        for key in ('http.proxy', 'core.sshCommand', 'credential.helper', 'http.curloptResolve', 'http.sslVerify'):
            with self.subTest(key=key):
                sh('git', '-C', str(self.new), 'config', key, 'x')
                with self.assertRaises(FactoryError) as e:
                    setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
                self.assertIn(key.lower(), str(e.exception).lower())
                sh('git', '-C', str(self.new), 'config', '--unset', key)
        self.assertEqual(sh('git', '-C', str(self.bare), 'branch', '--list').strip(), '')

    def test_a_repository_made_before_the_record_was_written_is_gone_on_to_when_private_and_empty(self):
        self.say_yes()
        self.walk_home()
        self.gh.create_private_repo(NAME)  # made, then a kill: nothing recorded
        setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)  # goes on, makes no second
        self.assertEqual(len(self.gh.repos), 1)
        self.gh.repos[NAME.lower()]['pushed'] = True  # one that holds work
        with self.assertRaises(FactoryError):
            setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        self.gh.repos[NAME.lower()].update(pushed=False, private=False)  # or is not private
        with self.assertRaises(FactoryError):
            setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)

    def test_the_push_goes_to_the_address_and_never_to_whatever_origin_has_become(self):
        self.say_yes()
        self.walk_home()
        setupstops.fresh_repo(self.cfg, self.root, self.plan, self.gh)
        elsewhere = self.tmp / 'elsewhere.git'
        sh('git', 'init', '-q', '--bare', str(elsewhere))
        sh('git', '-C', str(self.new), 'remote', 'add', 'origin', str(self.bare))  # as the address says it should be
        real = setupstops.git

        def swapped(root, *args, **kw):
            out = real(root, *args, **kw)
            if args[:2] == ('config', '--get-regexp'):  # the check passed: now origin is changed
                real(root, 'remote', 'set-url', 'origin', str(elsewhere))
            return out

        with mock.patch.object(setupstops, 'git', swapped):
            setupstops.fresh_push(self.cfg, self.root, self.plan, self.gh)
        self.assertEqual(sh('git', '-C', str(elsewhere), 'branch', '--list').strip(), '')
        self.assertIn('main', sh('git', '-C', str(self.bare), 'branch', '--list'))

    def test_a_push_that_landed_is_recorded_so_the_page_stops_listing_the_yes(self):
        self.say_yes()
        self.walk()
        done = setupstops.pushed_note(self.cfg, self.root, setupstops.plan_key(self.plan)[1])
        self.assertTrue(done.is_file())

    def test_the_yes_covers_what_is_left_out_and_the_workflows_kept_in_any_order(self):
        a = self.make_plan(
            leave_out=['docs/', 'old/'], keep_workflows=['.github/workflows/b.yml', '.github/workflows/a.yml']
        )
        b = self.make_plan(
            leave_out=['old/', 'docs/'], keep_workflows=['.github/workflows/a.yml', '.github/workflows/b.yml']
        )
        self.assertEqual(setupstops.plan_key(a), setupstops.plan_key(b))  # the order is nothing
        for change in ({'leave_out': ['docs/']}, {'keep_workflows': []}, {'leave_out': ['docs/', 'old/', 'x']}):
            with self.subTest(change=change):
                other = setupstops.plan_key(dict(a, **change))
                self.assertNotEqual(other[1], setupstops.plan_key(a)[1])
                self.assertNotEqual(other[2], setupstops.plan_key(a)[2])  # the typed name carries a digest of them

    def test_the_yes_step_given_a_plan_with_another_leave_out_list_refuses_in_words_and_does_not_hang(self):
        import threading

        self.say_yes()
        yes = outward.hooks(self.plan, self.root, self.cfg, self.gh)['yes']
        seen = []

        def ask():
            try:
                yes(self.new, {'plan': dict(self.plan, leave_out=['docs/'])})
            except FactoryError as e:
                seen.append(str(e))

        worker = threading.Thread(target=ask, daemon=True)
        worker.start()
        worker.join(30)  # a time limit: a mutant here once hung instead of failing
        self.assertFalse(worker.is_alive())
        self.assertTrue(seen and "not the plan the owner's yes covers" in seen[0])

    def test_a_yes_for_a_plan_does_not_open_the_steps_for_a_leave_out_list_the_owner_never_saw(self):
        self.say_yes()
        with self.assertRaises(FactoryError):
            self.walk(leave_out=['docs/'])
        with self.assertRaises(FactoryError):
            self.walk(keep_workflows=['.github/workflows/ci.yml'])
        self.assertEqual((self.new.exists(), self.gh.repos), (False, {}))
        self.assertTrue(self.walk()['steps']['push']['done'])  # the plan as the owner saw it goes through

    def test_a_forged_record_and_a_token_in_a_bystanders_folder_is_not_the_plans_copy(self):
        by = self.tmp / 'bystander'
        sh('git', 'clone', '-q', str(self.root.parent / 'origin.git'), str(by))
        (by / 'private-notes.txt').write_text("the bystander's own work\n")
        sh('git', '-C', str(by), 'add', '-A')
        sh(
            'git',
            '-C',
            str(by),
            '-c',
            'user.name=a',
            '-c',
            'user.email=a@b.c',
            'commit',
            '-q',
            '--allow-empty',
            '-m',
            'mine',
        )
        plan = self.make_plan(folder=str(by))
        (by / '.git' / newhome.MADE).write_text('forged')
        left = {}
        newhome.write_state(
            by,
            dict(
                home=str(by.resolve()),
                source=str(self.root.resolve()),
                commit=plan['commit'],
                token='forged',
                dirty=[],
                left_out=left,
                left_out_hash=hashlib.sha256(json.dumps(left, sort_keys=True).encode()).hexdigest(),
                steps={},
            ),
        )
        self.assertTrue(setupstops.made_by(by, plan))  # the token and the record agree: they prove nothing
        self.say_yes(plan)
        self.gh.create_private_repo(NAME)
        with self.assertRaises(FactoryError) as e:
            setupstops.fresh_push(self.cfg, self.root, plan, self.gh)
        self.assertIn('not the copy this plan describes', str(e.exception))
        self.assertEqual(sh('git', '-C', str(self.bare), 'branch', '--list').strip(), '')


class TheGitHubCall(unittest.TestCase):
    def call(self, answer):
        seen = []

        def api(path, method='GET', body=None, **k):
            seen.append((path, method, body))
            return answer

        client = github.GitHub('acme/x')
        client.api, client.login = api, lambda: 'olive'
        return seen, client

    def test_the_request_is_for_a_private_repository_and_an_answer_that_is_not_private_is_refused(self):
        seen, client = self.call({'private': True})
        client.create_private_repo('acme/new')
        self.assertEqual(seen[0], ('orgs/acme/repos', 'POST', {'name': 'new', 'private': True}))
        client.create_private_repo('olive/new')
        self.assertEqual(seen[1][0], 'user/repos')
        seen, client = self.call({'private': False})
        with self.assertRaises(FactoryError):
            client.create_private_repo('acme/new')

    def test_the_exists_check_is_a_method_the_clients_own_repo_name_does_not_shadow(self):
        seen, client = self.call({'full_name': 'acme/new'})
        self.assertEqual(client.repo_named('acme/new'), {'full_name': 'acme/new'})
        self.assertEqual(seen[0][0], 'repos/acme/new')
        self.assertEqual(client.repo, 'acme/x')


if __name__ == '__main__':
    unittest.main()
