"""The deploy scan reads every tracked file of the default branch as the origin holds it: what deploys by name, from
another service's file, from a script anywhere, or through a workflow's own words is found; a file that holds no sign
and a bump of its version change nothing; a moved script does not empty the scan; more than can be read is said, and
the owner's "no" is then unproven."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import deploysigns, signscan

from helpers import repo_with_origin
from repo_helpers import commit_all, git_, write

SIGNS = {  # what the old scan missed: each is a project with this file, and no other sign
    'an action that deploys by name': {
        '.github/workflows/ci.yml': 'jobs:\n  a:\n    steps:\n      - uses: actions/deploy-pages@v4\n'
    },
    'a pages action': {
        '.github/workflows/ci.yml': 'jobs:\n  a:\n    steps:\n      - uses: peaceiris/actions-gh-pages@v3\n'
    },
    'a release action': {
        '.github/workflows/ci.yml': 'jobs:\n  a:\n    steps:\n      - uses: softprops/action-gh-release@v2\n'
    },
    'a workflow environment': {'.github/workflows/ci.yml': 'jobs:\n  a:\n    environment: production\n'},
    'a token for the cloud': {'.github/workflows/ci.yml': 'permissions:\n  id-token: write\n'},
    'a workflow named for it': {'.github/workflows/publish.yml': 'on: push\n'},
    'a composite action': {'.github/actions/ship/action.yml': 'runs:\n  steps:\n    - run: rsync -a . host:/srv\n'},
    'a Dockerfile': {'Dockerfile': 'FROM scratch\n'},
    'a compose file': {'docker-compose.yml': 'services: {}\n'},
    'a justfile': {'justfile': 'default:\n  echo hi\n'},
    'a Taskfile': {'Taskfile.yml': 'version: 3\n'},
    'a CircleCI file': {'.circleci/config.yml': 'version: 2\n'},
    'an Azure file': {'azure-pipelines.yml': 'trigger: none\n'},
    'a Bitbucket file': {'bitbucket-pipelines.yml': 'pipelines: {}\n'},
    'a Cloud Build file': {'cloudbuild.yaml': 'steps: []\n'},
    'a buildspec': {'buildspec.yml': 'version: 0.2\n'},
    'an appspec': {'appspec.yml': 'version: 0.0\n'},
    'a Travis file': {'.travis.yml': 'language: python\n'},
    'a render file': {'render.yaml': 'services: []\n'},
    'a terraform file': {'infra/main.tf': 'resource "x" "y" {}\n'},
    'a cluster manifest': {'k8s/web.yaml': 'apiVersion: apps/v1\nkind: StatefulSet\n'},
    'a script with no ending': {'bin/release': '#!/bin/sh\nrsync -a . host:/srv\n'},
    'a script in another language': {
        'tools/go.py': "import subprocess\nsubprocess.run(['rsync', '-a', '.', 'h:/x'])\n"
    },
    'a script four folders deep': {'a/b/c/d/e/run.sh': 'scp -r . host:/srv\n'},
    'a script under a vendor folder': {'vendor/x/run.sh': 'scp -r . host:/srv\n'},
    'a script in a hidden folder': {'.ci/run.sh': 'scp -r . host:/srv\n'},
    'a push to another remote': {'Makefile': 'ship:\n\tgit push heroku main\n'},
    'the heroku tool': {'tools/run.sh': 'heroku releases\n'},
    'twine': {'tools/up.sh': 'twine upload dist/*\n'},
    'ssh restart': {'tools/up.sh': 'ssh host "sudo systemctl restart app"\n'},
    'a post to a hook': {'tools/up.sh': 'curl -X POST https://example.com/hooks/abc\n'},
    'kubectl rollout': {'tools/up.sh': 'kubectl rollout restart deploy/web\n'},
    'kubectl set image': {'tools/up.sh': 'kubectl set image deploy/web web=img:2\n'},
    'ansible': {'tools/up.sh': 'ansible-playbook site.yml\n'},
    'compose up': {'tools/up.sh': 'docker compose up -d\n'},
    'gh release': {'tools/up.sh': 'gh release create v1\n'},
    'gh-pages': {'tools/up.sh': 'npx gh-pages -d build\n'},
    'a workflow of another repository': {
        '.github/workflows/ci.yml': 'jobs:\n  a:\n    uses: org/repo/.github/workflows/x.yml@v1\n'
    },
    'a cloud token in flow style': {'.github/workflows/ci.yml': 'permissions: { id-token: write }\n'},
    'write-all': {'.github/workflows/ci.yml': 'permissions: write-all\n'},
    'a file in a deploy folder': {'deploy/notes.txt': 'x\n'},
    'a file in a release folder': {'release/run.py': 'x = 1\n'},
    'a Makefile that runs a script that is a sign': {'Makefile': 'up:\n\t./bin/up\n', 'bin/up': 'rsync -a . h:/x\n'},
    'a package script that runs a script that is a sign': {
        'package.json': '{"scripts": {"up": "sh tools/push-live.sh"}}\n',
        'tools/push-live.sh': 'scp -r . h:/x\n',
    },
    'a project script under .factory': {'.factory/tools/up.sh': 'scp -r . h:/x\n'},
    'a verb in a file of any kind': {'src/job.rb': "system('doctl compute droplet list')\n"},
}
QUIET = {  # looks alike and is not a sign
    'plain source': {'src/app.py': 'print("hello")\n'},
    'notes that say deploy': {'README.md': 'How to deploy this: ask someone.\n', 'docs/a.txt': 'deploy and publish\n'},
    'a push to origin': {'tools/up.sh': 'git push -u origin main\n'},
    'the factory folder': {'.factory/config.json': '{"deploy_goes_live": "no"}\n'},
    'a plain workflow': {
        '.github/workflows/ci.yml': 'on: push\njobs:\n  t:\n    steps:\n      - uses: actions/checkout@v4\n'
    },
    'a word that holds az': {'src/lazy.py': 'lazy = 1\n'},
}


def project(files):
    tmp, root = repo_with_origin()
    write(root, files)
    commit_all(root, 'files')
    git_(root, 'push', '-q', 'origin', 'HEAD:main')
    git_(root, 'fetch', '-q', 'origin')
    return root


class WhatIsFound(unittest.TestCase):
    def test_each_miss_of_the_old_scan_is_a_sign(self):
        for name, files in SIGNS.items():
            with self.subTest(name):
                self.assertTrue(set(files) & set(deploysigns.signs(project(files))), name)

    def test_a_makefile_or_package_script_that_runs_a_script_that_is_a_sign_is_one_itself(self):
        got = signs_of({'Makefile': 'up:\n\t./bin/up\n', 'bin/up': 'rsync -a . h:/x\n'})
        self.assertEqual(got, ['Makefile', 'bin/up'])
        got = signs_of({'package.json': '{"scripts": {"up": "sh tools/go.sh"}}\n', 'tools/go.sh': 'scp a b\n'})
        self.assertEqual(got, ['package.json', 'tools/go.sh'])

    def test_a_script_whose_only_sign_is_one_of_the_short_words_is_found_at_any_edge_of_the_word(self):
        # `scp`, `aws`, `az` and `cdk` are found by a pattern with a word edge written in plain POSIX (a Mac's git
        # has no `\\b`): at the start of a line, after a space, after `;` or `&&`, in a path and at the end of a line
        for word in ('scp', 'aws', 'az', 'cdk'):
            for text in ('%s x y\n', 'echo 1; %s x\n', 'a && %s -r .\n', '/usr/bin/%s x\n', 'run %s\n', 'run %s'):
                files = {'tools/go.sh': text % word}
                self.assertEqual(signs_of(files), ['tools/go.sh'], (word, text))

    def test_a_short_word_inside_another_word_is_no_sign(self):
        for text in ('lazy = 1\n', 'my_scp_x = 1\n', 'awsome = 2\n', 'cdks = 3\n', 'xaz = 4\n'):
            self.assertEqual(signs_of({'src/job.rb': text}), [], text)

    def test_a_search_that_fails_or_finds_nothing_anywhere_says_it_did_not_read_and_never_no_signs(self):
        root = project({'tools/go.sh': 'scp -r . host:/srv\n', 'src/a.py': 'print(1)\n'})
        real = signscan.common.git

        def fails(root_, *args, **kw):
            if args[:1] == ('grep',):
                return mock.Mock(returncode=128, stdout='', stderr='fatal: bad pattern')
            return real(root_, *args, **kw)

        def finds_nothing(root_, *args, **kw):
            if args[:1] == ('grep',):
                return mock.Mock(returncode=1, stdout='', stderr='')
            return real(root_, *args, **kw)

        for stand_in in (fails, finds_nothing):
            with mock.patch.object(signscan.common, 'git', stand_in):
                got = signscan.signs(root, new=True)
            self.assertTrue([x for x in got if x.startswith('not read: the search of the files')], got)

    def test_what_looks_alike_is_not(self):
        for name, files in QUIET.items():
            with self.subTest(name):
                self.assertEqual(deploysigns.signs(project(files)), [], name)

    def test_a_folder_with_no_git_is_read_as_it_stands(self):
        root = Path(tempfile.mkdtemp())
        write(root, {'a/b/c/d/e/run.sh': 'scp -r . h:/x\n', 'src/app.py': 'x = 1\n'})
        self.assertEqual(deploysigns.signs(root), ['a/b/c/d/e/run.sh'])

    def test_more_files_than_are_read_are_said_and_the_answer_is_unproven(self):
        root = project({'a/%d.sh' % i: 'scp x y\n' for i in range(5)})
        with mock.patch.object(deploysigns, 'MAX', 3):
            found = deploysigns.signs(root)
        self.assertEqual(found[-1], 'not read: 2 more files were left (the first: a/3.sh, a/4.sh; kinds: 2 code)')
        self.assertEqual(len(found), 4)


def signs_of(files):
    return deploysigns.signs(project(files))


def unread(found):
    return [x for x in found if x.startswith('not read:')]


class WhatIsNotRead(unittest.TestCase):
    """A place that could not be read is never "no": it is an entry, and an answer that rests on it is "not sure"."""

    def test_a_file_longer_than_is_read_is_said(self):
        found = signs_of({'tools/big.sh': '# c\n' * 80000 + 'rsync a b\n'})
        self.assertEqual(unread(found), ['not read: tools/big.sh (it is longer than is read)'])

    def test_a_nul_byte_does_not_hide_a_verb(self):
        root = project({'src/a.py': 'x = 1\n'})
        (root / 'tools').mkdir()
        (root / 'tools' / 'up.bin').write_bytes(b'\x00\x01 rsync a b\n')
        commit_all(root, 'bin')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        self.assertEqual(deploysigns.signs(root), ['tools/up.bin', 'not read: tools/up.bin (not plain text)'])

    def test_names_with_an_accent_or_a_quote_are_found_as_they_are(self):
        found = signs_of({'tools/caf\u00e9.sh': 'scp a b\n', 'tools/a"b.sh': 'scp a b\n'})
        self.assertEqual(found, ['tools/a"b.sh', 'tools/caf\u00e9.sh'])

    def test_a_blob_that_cannot_be_given_is_said(self):
        real = subprocess.run

        def broken(cmd, *a, **k):
            if 'cat-file' in cmd and '--batch-check' in cmd:
                return subprocess.CompletedProcess(cmd, 0, b'0000 missing\n', b'')
            return real(cmd, *a, **k)

        root = project({'tools/up.sh': 'scp a b\n'})
        with mock.patch.object(signscan.subprocess, 'run', broken):
            found = deploysigns.signs(root)
        self.assertIn('not read: tools/up.sh (it cannot be read)', found)

    def test_a_search_that_failed_is_not_a_search_that_found_nothing(self):
        real = deploysigns.common.git

        def broken(root, *args, **k):
            if args[:1] == ('grep',):
                return subprocess.CompletedProcess(args, 128, '', 'fatal: bad object')
            return real(root, *args, **k)

        root = project({'src/a.py': 'x = 1\n'})
        with mock.patch.object(deploysigns.common, 'git', broken):
            self.assertTrue(unread(deploysigns.signs(root)))

    def test_submodules_are_said(self):
        self.assertTrue(any('.gitmodules' in x for x in unread(signs_of({'.gitmodules': '[submodule "a"]\n'}))))


class TheFetch(unittest.TestCase):
    """The origin is fetched only where a person waits for a careful answer; elsewhere the last fetch is read."""

    def spy(self):
        calls = []
        real = signscan.common.run

        def run(cmd, *a, **k):
            if 'fetch' in cmd:
                calls.append(cmd)
                return subprocess.CompletedProcess(cmd, 0, '', '')
            return real(cmd, *a, **k)

        patch = mock.patch.object(signscan.common, 'run', run)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def test_a_command_that_is_not_a_careful_one_makes_no_network_call(self):
        root = project({'deploy.sh': 'scp a b\n'})
        calls = self.spy()
        self.assertEqual(deploysigns.signs(root), ['deploy.sh'])
        self.assertEqual(deploysigns.digest(root).endswith(':1'), True)
        self.assertEqual(calls, [])

    def test_set_up_and_doctor_fetch_once_for_a_folder_and_a_recorded_no_fetches(self):
        root = project({'src/a.py': 'x = 1\n'})
        calls = self.spy()
        now = (
            signscan.time.time()
        )  # the read is kept for the minute it was made in: the clock is held, so that a minute
        with (
            mock.patch.object(signscan.time, 'time', lambda: now),
            signscan.fetching(),
        ):  # ending between them is no flake
            deploysigns.signs(root)
            deploysigns.signs(root)
        self.assertEqual(len(calls), 1)
        from onboarding import setup, wizard

        for fn in (wizard.run, setup.check_setup):
            self.assertTrue(hasattr(fn, '__wrapped__'), fn)  # both are decorated `waiting`

    def test_a_fetch_older_than_a_day_is_said_with_its_date_and_counts_as_a_sign(self):
        root = project({'src/a.py': 'x = 1\n'})
        self.assertEqual(deploysigns.signs(root), [])
        later = signscan.time.time() + 3 * signscan.DAY
        with mock.patch.object(signscan.time, 'time', lambda: later):
            found = deploysigns.signs(root)
        self.assertEqual(len(found), 1)
        self.assertRegex(
            found[0], r'^not read: the origin was last fetched on \d{4}-\d\d-\d\d: run doctor to look again$'
        )


class TheKitsOwnFolderInTheScan(unittest.TestCase):
    def test_the_settings_that_run_a_release_are_a_sign_by_their_key(self):
        found = signs_of({'.factory/config.json': '{"production_cmd": "./go.sh", "staging_cmd": "  ", "repo": "a/b"}'})
        self.assertEqual(found, ['settings: production_cmd'])
        self.assertEqual(
            signs_of({'.factory/config.json': '{"infra_apply_cmd": "tofu apply p"}'}), ['settings: infra_apply_cmd']
        )
        self.assertEqual(signs_of({'.factory/config.json': '{"production_cmd": ""}'}), [])

    def test_a_settings_file_that_cannot_be_read_is_said(self):
        self.assertTrue(unread(signs_of({'.factory/config.json': '{not json'})))

    def test_what_the_kit_generates_is_not_read_but_a_script_in_its_folders_is(self):
        files = {
            '.factory/page.json': '{"deploy": 1}',
            '.factory/state/pace.json': '{"deploy": 1}',
            '.factory/runs/1/log.txt': 'ran fine\n',
            '.factory/state/up.sh': 'scp a b\n',
            '.factory/agents/run.py': "import os\nos.system('rsync a b')\n",
        }
        self.assertEqual(signs_of(files), ['.factory/agents/run.py', '.factory/state/up.sh'])

    def test_a_makefile_that_calls_a_script_in_those_folders_is_followed(self):
        found = signs_of({'Makefile': 'up:\n\t.factory/state/up.sh\n', '.factory/state/up.sh': 'scp a b\n'})
        self.assertEqual(sorted(found), ['.factory/state/up.sh', 'Makefile'])

    def test_an_approvals_store_in_the_project_hides_only_its_own_records(self):
        root = project({'records/' + 'a' * 64 + '.json': '{"item": "deploy"}', 'records/up.sh': 'scp a b\n'})
        self.assertEqual(deploysigns.signs(root, {'approval_store': str(root / 'records')}), ['records/up.sh'])


class TheAnswerIsAboutTheProject(unittest.TestCase):
    def test_how_the_read_went_is_no_part_of_the_version_of_the_answer(self):
        root = project({'deploy.sh': 'scp a b\n'})
        now = deploysigns.digest(root)
        later = signscan.time.time() + 3 * signscan.DAY
        with mock.patch.object(signscan.time, 'time', lambda: later):
            self.assertTrue(any('last fetched' in x for x in deploysigns.signs(root)))  # said, and counts as not sure
            self.assertEqual(deploysigns.digest(root), now)  # but it is the same answer
        write(root, {'deploy.sh': 'scp a c\n'})
        commit_all(root, 'a file changed')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        self.assertNotEqual(deploysigns.digest(root), now)


class AFailedReadIsNotACleanOne(unittest.TestCase):
    def test_the_version_of_an_answer_differs_when_no_file_was_listed_or_searched(self):
        root = project({'src/a.py': 'x = 1\n'})
        clean = deploysigns.digest(root)
        real = signscan.common.git

        def git(r, *a, **k):
            if a[:1] in (('ls-tree',), ('grep',)):
                return subprocess.CompletedProcess(a, 128, '', 'fatal: bad object')
            return real(r, *a, **k)

        signscan.CACHE.clear()
        with mock.patch.object(signscan.common, 'git', git):
            failed = deploysigns.digest(root)
            self.assertTrue(deploysigns.read_failed(deploysigns.signs(root)))
        self.assertNotEqual(failed, clean)
        self.assertEqual(deploysigns.digest(root), clean)  # read again: the failure was not kept

    def test_the_version_differs_when_no_branch_of_the_origin_was_read(self):
        root = project({'src/a.py': 'x = 1\n'})
        clean = deploysigns.digest(root)
        for ref in git_(root, 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin').split():
            git_(root, 'update-ref', '-d', ref)
        signscan.CACHE.clear()
        signscan.TREES.clear()
        self.assertNotEqual(deploysigns.digest(root), clean)
        self.assertTrue(deploysigns.read_failed(deploysigns.signs(root)))

    def test_even_a_record_that_stands_for_the_failed_read_is_not_believed(self):
        from sfk import setupstops

        root = project({'src/a.py': 'x = 1\n'})
        real = signscan.common.git

        def git(r, *a, **k):
            if a[:1] in (('ls-tree',), ('grep',)):
                return subprocess.CompletedProcess(a, 128, '', 'fatal: bad object')
            return real(r, *a, **k)

        signscan.CACHE.clear()
        with (
            mock.patch.object(signscan.common, 'git', git),
            mock.patch.object(setupstops, 'deploy_no_recorded', lambda c, r: True),
        ):
            self.assertTrue(setupstops.deploy_unproven({'deploy_goes_live': 'no'}, root))


class TheOwnersAnswerKeepsItsValue(unittest.TestCase):
    def test_a_changed_release_command_is_another_version_of_the_answer(self):
        a = deploysigns.digest(signs_root({'production_cmd': 'true'}))
        b = deploysigns.digest(signs_root({'production_cmd': 'rsync -a . prod:/srv'}))
        self.assertNotEqual(a, b)
        self.assertEqual(a, deploysigns.digest(signs_root({'production_cmd': 'true'})))
        self.assertEqual(a.rsplit(':', 1)[1], b.rsplit(':', 1)[1])  # the same one entry

    def test_a_recorded_no_is_void_after_the_command_changes(self):
        from sfk import setupstops

        root = signs_root({'production_cmd': 'true'})
        cfg = {'deploy_goes_live': 'no', 'approval_store': str(root.parent / 'records'), 'owners': ['olive']}
        mark = mock.patch.object(setupstops, 'recorded', lambda cfg, root, item, version: version == self.known)
        self.known = deploysigns.digest(root, cfg)
        with mark:
            self.assertEqual(setupstops.deploy_unproven(cfg, root), [])  # the answer stands for these settings
            write(root, {'.factory/config.json': '{"production_cmd": "rsync -a . prod:/srv"}'})
            commit_all(root, 'the command changed')
            git_(root, 'push', '-q', 'origin', 'HEAD:main')
            self.assertEqual(setupstops.deploy_unproven(cfg, root), ['settings: production_cmd'])


def signs_root(settings):
    return project({'.factory/config.json': json.dumps(settings)})


class TheKitsOwnDataIsDataOnlyWhileItIs(unittest.TestCase):
    def test_a_file_that_a_shell_runs_is_not_data_whatever_its_ending(self):
        root = project(
            {
                'Makefile': 'up:\n\tsh .factory/state/x.txt\n\tsh .factory/runs/x.json\n\tsh .factory/runs/x.log\n',
                '.factory/state/x.txt': '#!/bin/sh\necho hello\n',
                '.factory/runs/x.json': '#!/bin/sh\necho hello\n',
                '.factory/runs/x.log': 'echo hello\nrsync a b\n',
            }
        )
        got = deploysigns.signs(root)
        for name in ('.factory/state/x.txt', '.factory/runs/x.json', '.factory/runs/x.log', 'Makefile'):
            self.assertIn(name, got)

    def test_a_utf8_mark_before_a_shebang_does_not_hide_it(self):
        root = project({'src/a.py': 'x = 1\n'})
        (root / '.factory' / 'state').mkdir(parents=True)
        (root / '.factory' / 'state' / 'x.txt').write_bytes(b'\xef\xbb\xbf#!/bin/sh\necho hi\n')
        commit_all(root, 'a script with a mark')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        self.assertEqual(deploysigns.signs(root), ['.factory/state/x.txt'])

    def test_data_that_is_data_stays_out(self):
        got = signs_of({'.factory/state/a.json': '{"deploy": 1}', '.factory/runs/b.jsonl': '{"a": 1}\n{"b": 2}\n'})
        self.assertEqual(got, [])
        self.assertEqual(signs_of({'.factory/state/a.json': '{not json'}), ['.factory/state/a.json'])
        self.assertEqual(signs_of({'.factory/state/b.jsonl': '{"a": 1}\nnot json\n'}), ['.factory/state/b.jsonl'])


class TheBounds(unittest.TestCase):
    def test_five_thousand_small_candidates_are_all_read(self):
        root = project({'src/%d/job.sh' % i: 'scp a b\n' for i in range(5000)})
        got = deploysigns.signs(root)
        self.assertEqual(len(got), 5000)
        self.assertEqual(unread(got), [])

    def test_a_set_over_the_byte_bound_says_how_many_and_names_five(self):
        root = project({'a/%02d.sh' % i: 'scp a b\n' for i in range(12)})
        with mock.patch.object(deploysigns, 'BYTES', 7 * 8):  # seven of the twelve fit
            got = deploysigns.signs(root)
        self.assertEqual(
            unread(got),
            [
                'not read: 5 more files were left '
                '(the first: a/07.sh, a/08.sh, a/09.sh, a/10.sh, a/11.sh; kinds: 5 code)'
            ],
        )
        self.assertEqual(len(got) - 1, 7)

    def test_more_candidates_than_the_count_bound_are_said_in_the_same_words(self):
        root = project({'a/%d.sh' % i: 'scp a b\n' for i in range(8)})
        with mock.patch.object(deploysigns, 'MAX', 6):
            self.assertEqual(
                unread(deploysigns.signs(root)),
                ['not read: 2 more files were left (the first: a/6.sh, a/7.sh; kinds: 2 code)'],
            )


class TheCache(unittest.TestCase):
    def greps(self):
        calls = []
        real = signscan.common.git

        def spy(root, *a, **k):
            calls.append(('grep', deploysigns.LOOSE in a) if a[:1] == ('grep',) else a[:1])
            return real(root, *a, **k)

        patch = mock.patch.object(signscan.common, 'git', spy)
        patch.start()
        self.addCleanup(patch.stop)
        return calls

    def count(self, calls):
        return sum(1 for c in calls if c == ('grep', True))  # the search for signs, not the check that a search works

    def test_one_tip_is_read_once_however_long_a_set_up_takes_and_in_every_careful_place(self):
        # a set-up reads the scan in several steps, each in a careful place of its own, and a read of a large project
        # takes most of a minute: what the tip holds does not change with the clock or with the place
        root = project({'deploy.sh': 'scp a b\n'})
        calls = self.greps()
        deploysigns.signs(root)
        deploysigns.signs(root)
        self.assertEqual(self.count(calls), 1)
        later = signscan.time.time() + 600
        with mock.patch.object(signscan.time, 'time', lambda: later):
            deploysigns.signs(root)
        for _ in range(5):
            with signscan.fetching():
                self.assertEqual(deploysigns.signs(root), ['deploy.sh'])
                deploysigns.digest(root)
        self.assertEqual(self.count(calls), 1)

    def test_a_new_tip_is_a_new_read(self):
        root = project({'deploy.sh': 'scp a b\n'})
        calls = self.greps()
        deploysigns.signs(root)
        write(root, {'tools/up.sh': 'rsync -a . h:/x\n'})
        commit_all(root, 'more')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertEqual(sorted(deploysigns.signs(root)), ['deploy.sh', 'tools/up.sh'])
        self.assertEqual(self.count(calls), 2)

    def test_a_checkout_with_no_origin_is_read_once_while_it_holds_the_same_and_again_when_it_changes(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(root), True)
        git_(root, 'init', '-q', '-b', 'main')
        write(root, {'tools/up.sh': 'scp a b\n', 'src/a.py': 'x = 1\n'})
        commit_all(root, 'files')
        calls = self.greps()
        self.assertEqual(deploysigns.signs(root), ['tools/up.sh'])
        deploysigns.signs(root)
        self.assertEqual(self.count(calls), 1)
        (root / 'src' / 'a.py').write_text('x = 22\n')  # a file edited and not committed: another state
        deploysigns.signs(root)
        self.assertEqual(self.count(calls), 2)
        deploysigns.signs(root)
        self.assertEqual(self.count(calls), 2)
        (root / 'tools' / 'up.sh').write_text('echo hi\n')  # the sign is gone
        self.assertEqual(deploysigns.signs(root), [])
        self.assertEqual(self.count(calls), 3)

    def test_a_same_size_edit_with_the_time_put_back_is_a_new_read(self):
        import os

        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(root), True)
        git_(root, 'init', '-q', '-b', 'main')
        write(root, {'tools/up.sh': 'echo hi\n', 'src/a.py': 'x = 1\n'})
        commit_all(root, 'files')
        (root / 'tools' / 'up.sh').write_text('echo ab\n')  # edited, not committed: it differs from the index
        calls = self.greps()
        self.assertEqual(deploysigns.signs(root), [])
        before = (root / 'tools' / 'up.sh').stat()
        (root / 'tools' / 'up.sh').write_text('scp ab\n\n')  # the size of what it was, and the time as it was:
        self.assertEqual(before.st_size, (root / 'tools' / 'up.sh').stat().st_size)
        os.utime(root / 'tools' / 'up.sh', ns=(before.st_atime_ns, before.st_mtime_ns))  # and the time as it was
        self.assertEqual(deploysigns.signs(root), ['tools/up.sh'])
        self.assertEqual(self.count(calls), 2)

    def test_a_change_staged_with_git_add_is_a_new_read_though_the_file_then_matches_the_index(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(root), True)
        git_(root, 'init', '-q', '-b', 'main')
        write(root, {'tools/up.sh': 'echo hi\n', 'src/a.py': 'x = 1\n'})
        commit_all(root, 'files')
        calls = self.greps()
        self.assertEqual(deploysigns.signs(root), [])
        (root / 'tools' / 'up.sh').write_text('rsync -a . h:/x\n')
        git_(root, 'add', 'tools/up.sh')  # the file now equals the index: only the index says it changed
        self.assertEqual(git_(root, 'ls-files', '-m'), '')
        self.assertEqual(deploysigns.signs(root), ['tools/up.sh'])
        self.assertEqual(self.count(calls), 2)

    def test_a_person_who_waits_hears_it_is_working_every_ten_seconds_and_not_oftener(self):
        self.assertEqual(signscan.BEAT, 10.0)

    def test_another_approvals_store_is_not_another_read(self):
        root = project({'deploy.sh': 'scp a b\n'})
        calls = self.greps()
        deploysigns.signs(root, {'approval_store': str(root / 'one')})
        deploysigns.signs(root, {'approval_store': str(root / 'two')})
        self.assertEqual(self.count(calls), 1)  # the store only says which of the kit's records are left out of it

    def test_a_careful_place_does_not_serve_what_was_read_before_its_fetch(self):
        root = project({'src/a.py': 'x = 1\n'})
        age = [signscan.time.time() - 3 * signscan.DAY]  # the last fetch is old until a careful place fetches
        patch = mock.patch.object(signscan, 'last_fetch', lambda root, ref: age[0])
        patch.start()
        self.addCleanup(patch.stop)
        stale = [x for x in deploysigns.signs(root) if 'last fetched' in x]
        self.assertEqual(len(stale), 1)
        with signscan.fetching():
            deploysigns.signs(root)
            age[0] = signscan.time.time()  # the fetch has been made
        self.assertEqual([x for x in deploysigns.signs(root) if 'last fetched' in x], [])  # the same minute

    def test_the_byte_bound_is_in_the_tens_of_megabytes(self):
        self.assertTrue(10**7 <= deploysigns.BYTES < 10**9)
        self.assertEqual(deploysigns.MAX, 20000)


class TheLocalBranch(unittest.TestCase):
    def repo(self, branches, head=None):
        root = project({'src/a.py': 'x = 1\n'})
        for ref in git_(root, 'for-each-ref', '--format=%(refname)', 'refs/remotes/origin').split():
            git_(root, 'update-ref', '--no-deref', '-d', ref)  # origin/HEAD itself, not the branch it names
        for b in branches:
            git_(root, 'update-ref', 'refs/remotes/origin/' + b, 'HEAD')
        if head:
            git_(root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/' + head)
        return root

    def test_the_fallbacks_in_their_order(self):
        for branches, head, want in (
            (['main', 'master', 'dev'], 'dev', 'dev'),  # the origin's own HEAD says
            (['trunk'], None, 'trunk'),  # the only branch that was fetched
            (['main', 'dev'], None, 'main'),  # of several, the only one of the usual names
            (['master', 'dev'], None, 'master'),
            (['main', 'master'], None, ''),  # both usual names: not clear
            (['dev', 'next'], None, ''),  # none of the usual names: not clear
            ([], None, ''),
        ):
            self.assertEqual(signscan._branch(self.repo(branches, head)), want, (branches, head))

    def test_a_head_that_names_a_branch_that_is_not_there_is_no_answer_and_the_fallbacks_go_on(self):
        # newer git (a Mac's, 2.48 and later) makes refs/remotes/origin/HEAD point at `main` on a fetch, and a branch
        # deleted afterwards leaves it pointing at nothing: made on purpose here, so a git that does not do it shows it
        for branches, want in ((['trunk'], 'trunk'), (['main', 'master'], ''), (['master', 'dev'], 'master'), ([], '')):
            root = self.repo(branches)
            git_(root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/gone')
            self.assertEqual(signscan._branch(root), want, branches)
        root = self.repo(['main', 'master'])
        git_(root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/gone')
        got = deploysigns.signs(root)
        self.assertTrue(any('could not be asked which branch is its default' in x for x in unread(got)), got)

    def test_the_one_helper_answers_with_the_branch_head_names_only_when_it_is_there_for_every_reader(self):
        from onboarding import setup

        from sfk import common

        root = self.repo(['main', 'dev'], head='dev')
        self.assertEqual((common.origin_head(root), setup.detect_main(root)), ('dev', 'dev'))
        git_(root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/gone')  # names a branch not there
        self.assertEqual((common.origin_head(root), setup.detect_main(root)), ('', ''))
        git_(
            root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/heads/main'
        )  # one that points outside origin's refs
        self.assertEqual((common.origin_head(root), setup.detect_main(root)), ('', ''))
        git_(root, 'symbolic-ref', '--delete', 'refs/remotes/origin/HEAD')  # and none at all
        self.assertEqual((common.origin_head(root), setup.detect_main(root)), ('', ''))

    def test_when_it_is_not_clear_the_answer_is_not_sure_and_says_why(self):
        got = deploysigns.signs(self.repo(['main', 'master']))
        self.assertTrue(any('could not be asked which branch is its default' in x for x in unread(got)), got)


class TheGuards(unittest.TestCase):
    def test_a_name_with_a_newline_is_said_and_does_not_shift_the_files_after_it(self):
        root = project({'tools/a\nb.sh': 'scp a b\n', 'tools/zz.sh': 'scp a b\n', 'tools/zzz.sh': 'echo hi\n'})
        got = deploysigns.signs(root)
        self.assertIn('not read: tools/a\nb.sh (it cannot be read)', got)
        self.assertIn('tools/zz.sh', got)
        self.assertNotIn('tools/zzz.sh', got)
        self.assertEqual(unread(got), ['not read: tools/a\nb.sh (it cannot be read)'])

    def test_a_utf16_file_and_a_bom_are_said_as_not_plain_text(self):
        root = project({'src/a.py': 'x = 1\n'})
        (root / '.github' / 'workflows').mkdir(parents=True)
        (root / '.github' / 'workflows' / 'ci.yml').write_bytes('on: push\nenvironment: prod\n'.encode('utf-16'))
        (root / 'tools').mkdir()
        (root / 'tools' / 'up.sh').write_bytes(b'\xef\xbb\xbfscp a b\n')  # a UTF-8 mark is plain text
        (root / 'tools' / 'w.sh').write_bytes('scp a b\n'.encode('utf-16'))  # a UTF-16 one is not
        (root / 'Makefile').write_bytes('up:\n\tsh tools/up.sh\n'.encode('utf-16-le'))
        commit_all(root, 'odd files')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        got = unread(deploysigns.signs(root))
        for name in ('.github/workflows/ci.yml', 'Makefile'):
            self.assertIn('not read: %s (not plain text)' % name, got)
        self.assertNotIn('not read: tools/up.sh (not plain text)', got)
        self.assertIn('tools/up.sh', deploysigns.signs(root))  # read with the mark dropped, and a sign
        self.assertNotIn('tools/w.sh', deploysigns.signs(root))  # a shell cannot run it: not found, not said


class TheCost(unittest.TestCase):
    """One pass reads many candidates with a count of git processes that does not grow with them."""

    def counted(self, n):
        root = project({'a/%d.sh' % i: 'scp a b\n' for i in range(n)})
        calls = []
        wrapped = {}
        for owner, name in ((signscan.common, 'git'), (signscan.common, 'run'), (signscan.subprocess, 'run')):
            real = getattr(owner, name)
            wrapped[(owner, name)] = real

            def spy(*a, _real=real, **k):
                calls.append(a)
                return _real(*a, **k)

            patch = mock.patch.object(owner, name, spy)
            patch.start()
            self.addCleanup(patch.stop)
        self.assertEqual(len(deploysigns.signs(root)), n)
        first = len(calls)
        deploysigns.digest(root)  # the same tip: read once, shared
        return first, len(calls) - first

    def test_the_processes_do_not_grow_with_the_candidates_and_digest_shares_the_scan(self):
        few, again = self.counted(5)
        self.assertLessEqual(few, 30)
        self.assertLessEqual(again, 4)
        many, _ = self.counted(60)
        self.assertEqual(few, many)

    def test_the_default_branch_is_not_asked_of_the_remote_outside_the_careful_places(self):
        root = project({'src/a.py': 'x = 1\n'})
        asked = []

        def head(root):
            asked.append(root)
            return 'main'

        now = (
            signscan.time.time()
        )  # the answer is kept for the minute it was asked in: the clock is held, so that a minute
        with mock.patch('freshstart.older.trunk', head), mock.patch.object(signscan.time, 'time', lambda: now):
            self.assertEqual(deploysigns.signs(root), [])  # ending between the two reads is no flake
            self.assertEqual(asked, [])
            with signscan.fetching():
                deploysigns.signs(root)
                deploysigns.signs(root)
            self.assertEqual(len(asked), 1)  # once for the folder in one careful place

    def test_a_fresh_clone_has_the_date_of_its_own_remote_ref(self):
        origin = project({'src/a.py': 'x = 1\n'})
        clone = Path(tempfile.mkdtemp()) / 'c'
        git_(origin, 'clone', '-q', str(origin.parent / 'origin.git'), str(clone))
        self.assertEqual(deploysigns.signs(clone), [])


class TheKitsOwnFolder(unittest.TestCase):
    def test_two_file_names_do_not_make_a_project_a_kit(self):
        found = signs_of(
            {'scripts/factory.py': 'x = 1\n', 'scripts/sfk/common.py': 'x = 1\n', 'deploy.sh': 'scp a b\n'}
        )
        self.assertEqual(found, ['deploy.sh'])

    def test_only_the_folder_of_the_kit_that_runs_is_left_out_and_only_when_the_project_does_not_track_it(self):
        root = project({'src/a.py': 'x = 1\n'})
        (root / 'kit' / 'scripts' / 'freshstart').mkdir(parents=True)
        (root / 'kit' / 'run.sh').write_text('scp a b\n')
        there = str(root / 'kit' / 'scripts' / 'freshstart' / 'deploysigns.py')
        with mock.patch.object(signscan, '__file__', there):
            self.assertEqual(deploysigns.signs(root), [])  # inside the project, not tracked by it
            commit_all(root, 'the project tracks it')
            git_(root, 'push', '-q', 'origin', 'HEAD:main')
            self.assertEqual(deploysigns.signs(root), ['kit/run.sh'])


class TheDefaultBranch(unittest.TestCase):
    def test_the_settings_do_not_name_the_branch_the_origin_does(self):
        root = project({'deploy.sh': 'scp a b\n'})
        self.assertEqual(deploysigns.signs(root, {'main': 'other'}), ['deploy.sh'])

    def test_an_origin_that_cannot_be_fetched_is_said(self):
        root = project({'src/a.py': 'x = 1\n'})
        git_(root, 'remote', 'set-url', 'origin', '/nonexistent/origin.git')
        with signscan.fetching():
            self.assertTrue(any('could not be fetched' in x for x in unread(deploysigns.signs(root))))

    def test_an_unknown_default_branch_is_said(self):
        root = project({'src/a.py': 'x = 1\n'})
        git_(root, 'update-ref', '-d', 'refs/remotes/origin/main')
        with mock.patch('freshstart.older.trunk', lambda root: 'nowhere'):
            self.assertTrue(any('default branch' in x for x in unread(deploysigns.signs(root))))


class TheOrigin(unittest.TestCase):
    def test_the_default_branch_as_the_origin_holds_it_decides_not_the_checkout(self):
        root = project({'.github/workflows/ci.yml': 'on: push\n', 'deploy.sh': 'scp x y\n'})
        write(root, {'deploy.sh': None})  # a checkout with the script deleted, or on another branch
        self.assertEqual(deploysigns.signs(root), ['deploy.sh'])
        quiet = project({'src/a.py': 'x = 1\n'})
        write(quiet, {'extra.sh': 'scp x y\n'})
        git_(quiet, 'add', 'extra.sh')  # tracked here, not on the origin's main
        self.assertEqual(deploysigns.signs(quiet), [])


class TheVersionOfTheAnswer(unittest.TestCase):
    def test_a_file_with_no_sign_does_not_change_it_and_a_changed_sign_does(self):
        root = project(
            {'package.json': '{"version": "1.0.0"}\n', 'deploy.sh': 'scp x y\n', 'Makefile': 'all:\n\techo 1\n'}
        )
        first = deploysigns.digest(root)
        write(root, {'package.json': '{"version": "1.0.1"}\n', 'Makefile': 'all:\n\techo 2\n'})
        commit_all(root, 'bump')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertEqual(deploysigns.digest(root), first)
        write(root, {'deploy.sh': 'scp x z\n'})
        commit_all(root, 'change')
        git_(root, 'push', '-q', 'origin', 'HEAD:main')
        git_(root, 'fetch', '-q', 'origin')
        self.assertNotEqual(deploysigns.digest(root), first)


if __name__ == '__main__':
    unittest.main()
