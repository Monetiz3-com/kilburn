"""What `factory fresh --look` reads of a project and says of it, on fixtures shaped like two real projects: a very
large one (workflows, build specifications at the top, infrastructure code, a tool folder of an AI agent with hooks) and
a small one that holds an older install of the kit. Every test goes through the look's own command."""

import json
import shutil
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from freshstart import deploysigns, surfaces
from onboarding import wizard
from test_w22_fs_35_look import asked, commit, project

from helpers import repo_with_origin, trusted
from sfk import surfacerules
from sfk.common import DEFAULTS

WORKFLOW = '.github/workflows/'
SHIP = 'name: ship\non:\n  workflow_dispatch:\njobs:\n  go:\n    steps:\n      - run: gcloud run deploy api --image x\n'
BUILD = 'steps:\n  - name: gcloud\n    args: [run, deploy, api]\n'
ASK = {'new_repo': 'no'}
WIRED = {'new_repo': 'no', 'outside_wiring': 'yes'}


class Case(unittest.TestCase):
    def repo(self, files=None):
        tmp, root = project(files)
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        return root


class TheOrderAndTheStrengthOfSigns(Case):
    def big(self):
        files = {'a-notes/n%02d.log' % i: 'deploy ' * 14 for i in range(60)}  # documents first by path, 60 x 98 bytes
        files.update({'.env.example': 'DEPLOY_KEY=x\n', 'tests/test_deploy.py': 'assert "deploy"\n'})
        files.update({'data/rows.csv': 'deploy,1\n', WORKFLOW + 'ship.yml': SHIP, 'cloudbuild.yaml': BUILD})
        files.update(
            {'src/push.sh': 'gcloud run deploy web\n# ' + 'x' * 300, 'infra/main.tf': 'resource "x" "y" {}\n# deploy\n'}
        )
        return self.repo(files)

    def test_the_budget_is_spent_on_workflows_and_build_files_before_documents(self):
        with mock.patch.object(deploysigns, 'BYTES', 2400):  # a path-order read would end inside the notes
            text = asked(self.big(), ASK)
        line = next(x for x in text.splitlines() if 'looks like it deploys' in x)
        for strong in ('cloudbuild.yaml', WORKFLOW + 'ship.yml', 'src/push.sh'):
            self.assertIn(strong, line)

    def test_the_sentence_says_what_kinds_were_left_unread(self):
        with mock.patch.object(deploysigns, 'BYTES', 2400):
            text = asked(self.big(), ASK)
        left = next(x for x in text.splitlines() if 'more files were left' in x)
        self.assertIn('kinds: ', left)
        self.assertIn('documents, logs and data', left)
        self.assertNotIn('workflows', left)

    def test_the_strongest_three_are_named_with_the_count_of_those_that_only_mention_one(self):
        text = asked(self.big(), ASK)
        line = next(x for x in text.splitlines() if 'looks like it deploys' in x)
        found = [x for x in deploysigns.signs(self.big()) if not x.startswith('not read')]
        self.assertRegex(line, r'deploys: .* and %d more that only mention one\.' % (len(found) - 3))
        self.assertNotIn('.env.example', line.split(' and ')[0])
        self.assertNotIn('test_deploy', line.split(' and ')[0])

    def test_a_no_does_not_stand_over_files_that_were_not_read(self):
        with mock.patch.object(deploysigns, 'BYTES', 2400):
            seen = deploysigns.signs(self.big())
        self.assertTrue(any(x.startswith('not read: ') for x in seen))
        self.assertTrue(deploysigns.read_failed(['not read: the search of the files failed']))

    def test_setups_question_names_the_strongest_and_not_the_first_by_alphabet(self):
        from freshstart import signkinds

        root = self.big()
        found = deploysigns.signs(root)
        said = signkinds.said(found)
        self.assertTrue(said.startswith(('cloudbuild.yaml', WORKFLOW + 'ship.yml', 'src/push.sh')), said)
        from chatstart import setupsays

        self.assertIn(said, setupsays.hazard('unsure', found))


class TheOwnersAnswerIsBoundToTheSetNotTheOrder(Case):
    def test_a_change_of_order_alone_leaves_the_digest_and_a_change_of_the_set_changes_it(self):
        from freshstart import signkinds, signscan

        root = self.repo({WORKFLOW + 'ship.yml': SHIP, 'cloudbuild.yaml': BUILD})
        first = deploysigns.digest(root)
        with mock.patch.object(signkinds, 'ordered', lambda paths: sorted(paths, reverse=True)):
            signscan.CACHE.clear()
            self.assertEqual(deploysigns.digest(root), first)
        commit(root, {'src/push.sh': 'gcloud run deploy web\n'})
        self.assertNotEqual(deploysigns.digest(root), first)


class WhatIsWeakAndWhatIsNot(Case):
    def strengths(self, files):
        from freshstart import signkinds

        root = self.repo(files)
        found = deploysigns.signs(root)
        return {p: signkinds.strength(p) for p in found if not p.startswith('not read')}, found

    def test_an_example_a_test_a_log_and_a_record_that_only_hold_the_word_are_the_weakest(self):
        got, _ = self.strengths(
            {
                '.env.example': 'DEPLOY=1\n',
                'tests/test_it.py': 'deploy\n',
                'examples/note.sh': 'echo deploy\n',
                'notes/run.log': 'deploy\n',
                'data/rows.csv': 'deploy,1\n',
                '.claude/hooks/old.json': '{"deploy": 1}',
                'src/real.sh': 'echo deploy\n',
                'scripts/latest.sh': 'echo deploy\n',  # "test" inside "latest" is no test
                'scripts/inspector.sh': 'echo deploy\n',  # nor "spec" inside "inspector"
                'ops2/.envrc': 'echo deploy\n',  # nor `.env` as a prefix
            }
        )
        self.assertEqual(
            {p: v for p, v in got.items() if v == 0}.keys(),
            got.keys() - {'src/real.sh', 'scripts/latest.sh', 'scripts/inspector.sh', 'ops2/.envrc'},
        )
        self.assertEqual(
            [got[p] for p in ('src/real.sh', 'scripts/latest.sh', 'scripts/inspector.sh', 'ops2/.envrc')], [1] * 4
        )

    def test_a_file_that_runs_a_deploying_command_is_strong_wherever_it_sits_and_whatever_its_name_holds(self):
        run = {
            'tests/e2e/ship.sh': 'terraform apply -auto-approve\n',
            'examples/ship.sh': 'kubectl apply -f k.yaml\n',
            'docs/ship.sh': 'aws s3 sync . s3://prod\n',
            '.claude/hooks/ship.sh': 'kubectl apply -f k.yaml\n',
            'scripts/ship-latest.sh': 'kubectl apply -f k.yaml\n',  # "test" inside "latest"
            'scripts/inspector.sh': 'kubectl apply -f k.yaml\n',  # "spec" inside "inspector"
            'ops2/.envrc': 'aws s3 sync . s3://prod\n',  # `.env` as a prefix
        }
        got, found = self.strengths(run)
        self.assertEqual({p: got[p] for p in run}, dict.fromkeys(run, 2))

    def test_the_sentence_says_how_many_of_the_rest_run_a_deploying_command(self):
        from freshstart import signkinds

        files = {'src/a%d.sh' % i: 'gcloud run deploy x\n' for i in range(4)}
        files.update({'.env.example': 'DEPLOY=1\n', 'tests/t.py': 'deploy\n'})
        found = self.strengths(files)[1]
        self.assertRegex(signkinds.said(found), r'and 3 more, of which 1 run a deploying command')
        weak = self.strengths({'.env.example': 'DEPLOY=1\n', 'tests/t.py': 'deploy\n', 'notes/a.log': 'deploy\n'})[1]
        self.assertTrue(signkinds.said(weak, 1).endswith('and 2 more that only mention one'))

    def test_only_a_path_filter_names_a_folder_that_goes_live_and_a_cache_path_never_does(self):
        spec = (
            'steps:\n  - name: gcloud\n    args: [run, deploy, api]\ncache:\n  paths:\n    - /root/.cache/x/**/*\n'
            'artifacts:\n  paths:\n    - dist/**\n'
        )
        ship = 'on:\n  push:\n    paths:\n      - "api/**"\n      - "/abs/never"\n      - "../out/never"\n'
        ship += 'jobs:\n  go:\n    steps:\n      - run: gcloud run deploy a\n'
        text = asked(self.repo({'cloudbuild.yaml': spec, WORKFLOW + 'ship.yml': ship}), WIRED)
        self.assertIn('go live on a merge: api.', text)
        for never in ('/root', 'dist', '/abs', 'never'):
            self.assertNotIn(never, text.split('go live on a merge')[1].split('\n')[0])
        only = asked(self.repo({'cloudbuild.yaml': spec}), WIRED)
        self.assertIn('Which folders go live on a merge could not be told', only)
        self.assertNotIn('/root/.cache', only)

    def test_the_folders_that_go_live_are_capped_at_six(self):

        filters = ''.join('      - "f%d/**"\n' % i for i in range(8))
        ship = 'on:\n  push:\n    paths:\n%sjobs:\n  go:\n    steps:\n      - run: gcloud run deploy a\n' % filters
        root = self.repo({WORKFLOW + 'ship.yml': ship, 'cloudbuild.yaml': BUILD})
        text = asked(root, {'new_repo': 'no', 'outside_wiring': 'yes'})
        self.assertIn('f0, f1, f2, f3, f4, f5 and more', text)
        # the list stops at six. Only the list is read: a bare 'f6' may stand in a temp folder's name or a digest
        self.assertNotIn('f5, f6', text)
        self.assertNotRegex(text, r'f[67] and more')

    def test_a_file_named_like_a_marker_is_a_file_and_a_newline_in_a_path_is_not_printed_raw(self):
        name = 'not read: the origin could not be asked.sh'
        root = self.repo({name: 'gcloud run deploy x\n', 'a\nb/deploy.sh': 'gcloud run deploy y\n'})
        found = deploysigns.signs(root)
        self.assertIn('./' + name, found)
        d1 = deploysigns.digest(root)
        commit(root, {name: 'gcloud run deploy z\n'})
        self.assertNotEqual(deploysigns.digest(root), d1)  # the file is hashed: a change of it is a new version
        self.assertNotIn('a\nb', asked(root, ASK))
        from freshstart import signkinds

        self.assertNotIn('\n', signkinds.said(found))


class SetUpNamesTheStrongestFirst(Case):
    def test_a_readme_a_test_workflow_and_a_test_file_are_not_named_before_a_script_that_deploys(self):
        from chatstart import setupsays

        files = {
            'deploy/README.md': 'Run kubectl apply -f k.yaml to deploy.\n',
            WORKFLOW + 'test.yml': 'on: push\njobs:\n  t:\n    steps:\n      - run: echo deploy\n',
            'tests/x_test.sh': 'echo deploy\n',
            'scripts/ship.sh': 'kubectl apply -f k.yaml\n',
        }
        found = deploysigns.signs(self.repo(files))
        said = setupsays.hazard('unsure', found)
        self.assertTrue(said.split('(')[1].startswith('scripts/ship.sh'), said)
        from freshstart import signkinds

        self.assertEqual([signkinds.strength(p) for p in found[:1]], [2])
        self.assertEqual(signkinds.strength('deploy/README.md'), 1)  # a document describes: never a command that runs
        self.assertEqual(signkinds.strength(WORKFLOW + 'test.yml'), 0)  # a test workflow that only names the word


class TheNameOfAWorkflowDoesNotHideItsEnvironment(Case):
    def test_a_test_named_workflow_that_targets_an_environment_or_an_identity_token_is_strong(self):
        from freshstart import signkinds

        env = 'on: push\njobs:\n  t:\n    environment: production\n    steps:\n      - run: pytest\n'
        oidc = 'on: push\npermissions:\n  id-token: write\njobs:\n  t:\n    steps:\n      - run: pytest\n'
        plain = 'on: push\njobs:\n  t:\n    steps:\n      - run: echo deploy\n'
        root = self.repo(
            {WORKFLOW + 'unit-tests.yml': env, WORKFLOW + 'test-oidc.yml': oidc, WORKFLOW + 'test.yml': plain}
        )
        found = deploysigns.signs(root)
        got = {p: signkinds.strength(p) for p in found if p.startswith(WORKFLOW)}
        self.assertEqual(got, {WORKFLOW + 'unit-tests.yml': 2, WORKFLOW + 'test-oidc.yml': 2, WORKFLOW + 'test.yml': 0})

    def test_a_comment_after_a_path_in_a_filter_list_is_not_part_of_the_folder(self):
        ship = 'on:\n  push:\n    paths:\n      - src/api # the app\n      - "web"  # the site\n'
        ship += 'jobs:\n  go:\n    steps:\n      - run: gcloud run deploy a\n'
        text = asked(self.repo({'cloudbuild.yaml': BUILD, WORKFLOW + 'ship.yml': ship}), WIRED)
        self.assertIn('go live on a merge: src/api, web.', text)

    def test_when_the_strongest_finds_are_only_documents_the_sentence_says_so(self):
        from chatstart import setupsays
        from freshstart import signkinds

        found = deploysigns.signs(self.repo({'deploy/README.md': 'Run kubectl apply -f k.yaml.\n'}))
        self.assertTrue(signkinds.said(found).startswith('a document here describes a deploy done by hand: '))
        self.assertIn('a document here describes a deploy done by hand', setupsays.hazard('unsure', found))
        self.assertNotIn(
            'a document here', signkinds.said(deploysigns.signs(self.repo({'scripts/s.sh': 'kubectl apply -f k\n'})))
        )


class WhatTheBudgetLeavesUnread(Case):
    def files(self):
        files = {'src/c%02d.sh' % i: 'echo\n' + 'gcloud run deploy x\n' + '# ' + 'x' * 200 for i in range(20)}
        return {**files, WORKFLOW + 'go.yml': SHIP, 'cloudbuild.yaml': BUILD}

    def test_workflows_and_build_files_are_read_whatever_the_budget(self):
        with mock.patch.object(deploysigns, 'BYTES', 1):
            found = deploysigns.signs(self.repo(self.files()))
        self.assertIn(WORKFLOW + 'go.yml', found)  # named by nothing but its text
        self.assertIn('cloudbuild.yaml', found)
        self.assertTrue(any('more files were left' in x for x in found))

    def test_a_no_does_not_stand_over_code_the_budget_left_unread(self):
        with mock.patch.object(deploysigns, 'BYTES', 1000):
            found = deploysigns.signs(self.repo(self.files()))
        self.assertTrue(deploysigns.read_failed(found))


class TheScriptHopReadsOnlyItsBound(Case):
    def test_a_script_named_after_the_bound_of_a_caller_is_not_followed(self):
        from freshstart import scripthop

        reads = '#!/bin/sh\ngrep CLAUDE.md AGENTS.md\n'
        near = json.dumps({'scripts': {'a': 'sh tools/a.sh'}})
        far = '{"x": "%s", "scripts": {"a": "sh tools/a.sh"}}' % ('y' * 500)
        with mock.patch.object(scripthop, 'BYTES', 100):
            self.assertIn(
                'checks that read the old instruction files: yes',
                asked(self.repo({'package.json': near, 'tools/a.sh': reads}), ASK),
            )
        with mock.patch.object(scripthop, 'BYTES', 100):
            self.assertIn(
                'checks that read the old instruction files: no',
                asked(self.repo({'package.json': far, 'tools/a.sh': reads}), ASK),
            )


class OutsideWiring(Case):
    def test_files_that_describe_a_build_on_a_push_are_named_and_the_folders_that_go_live_said(self):
        tf = 'resource "google_cloudbuild_trigger" "t" {\n  included_files = ["api/**", "web/**"]\n}\n'
        root = self.repo({'cloudbuild.yaml': BUILD, 'infra/trigger.tf': tf})
        text = asked(root, {'new_repo': 'no', 'outside_wiring': 'yes'})
        self.assertIn('These files describe a build that starts on a push: ', text)
        self.assertIn('cloudbuild.yaml', text)
        self.assertIn('api, web', text)
        self.assertNotIn('where no file here shows it', text)

    def test_when_the_files_cannot_say_which_folders_go_live_it_says_so(self):
        text = asked(self.repo({'cloudbuild.yaml': BUILD}), {'new_repo': 'no', 'outside_wiring': 'yes'})
        self.assertIn('Which folders go live on a merge could not be told', text)

    def test_a_no_that_the_files_contradict_is_said_and_not_refused(self):
        text = asked(self.repo({'cloudbuild.yaml': BUILD}), {'new_repo': 'no', 'outside_wiring': 'no'})
        self.assertIn('You said no deploy is wired outside the repository. I take your word', text)
        self.assertIn('cloudbuild.yaml', text)

    def test_with_no_build_file_the_old_sentence_stands(self):
        text = asked(self.repo({WORKFLOW + 'ship.yml': SHIP}), {'new_repo': 'no', 'outside_wiring': 'yes'})
        self.assertIn('where no file here shows it', text)
        self.assertNotIn('I take your word', text)


class TheKitsOwnFiles(Case):
    def test_after_this_versions_set_up_there_is_no_older_install_and_its_servers_are_no_deploy_sign(self):
        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        trusted(root, {'repo': 'o/r'})  # as set-up writes it: the stamp covers the file, not the file with defaults
        commit(root, {'.factory/packs/own/servers/tests.json': json.dumps({'start': 'docker compose up -d db'})})
        text = asked(root, ASK)
        self.assertIn('an older install of this kit: no', text)
        self.assertNotIn('servers/tests.json', text)
        self.assertIn('a sign that something deploys: no', text)


class ChecksThatReadThroughAScript(Case):
    READS = '#!/bin/sh\ngrep -q "." CLAUDE.md AGENTS.md\n'

    def test_a_workflow_step_that_runs_a_script_under_tools_is_followed(self):
        ci = 'on: push\njobs:\n  t:\n    steps:\n      - run: ./tools/check-docs.sh\n'
        text = asked(self.repo({WORKFLOW + 'ci.yml': ci, 'tools/check-docs.sh': self.READS}), ASK)
        self.assertIn('checks that read the old instruction files: yes', text)

    def test_a_package_script_that_runs_a_script_wherever_it_sits_is_followed(self):
        pkg = json.dumps({'scripts': {'lint:docs': 'node tools/lint/docs.mjs'}})
        root = self.repo({'package.json': pkg, 'tools/lint/docs.mjs': "fs.readFileSync('AGENTS.md')\n"})
        self.assertIn('checks that read the old instruction files: yes', asked(root, ASK))

    def test_a_script_that_nothing_runs_is_not_a_check(self):
        text = asked(self.repo({'tools/old.sh': self.READS, 'package.json': '{}'}), ASK)
        self.assertIn('checks that read the old instruction files: no', text)


class OneListOfTheOldWay(Case):
    def test_every_name_of_the_one_list_is_counted_hidden_and_found_by_doctor_at_any_depth(self):
        from freshstart import surfacenames

        made = {}
        for n in surfacenames.NAMES:
            top = ('/' + n.rstrip('/')).lower() in surfacenames.TOP  # a name common to other tools: from the top only
            file = n.rstrip('*') + 'x.md' if n.endswith('/') else n.replace('aider*', 'aider.conf.yml')
            made[('' if top else 'pkg/tool/') + file] = 'x'
        root = self.repo(made)
        files, other = surfaces.find(root)
        found = files + other
        self.assertEqual(sorted(found), sorted(made))
        self.assertTrue(all(surfacerules.holds(x, {}) for x in found))
        self.assertIn('files of the old way of working: %d' % len(made), asked(root, ASK))

    def test_ordinary_files_that_share_a_name_with_another_tool_are_not_the_old_way(self):
        ordinary = {
            'src/.rules/lint.json': '{}',
            'packages/app/.vscode/settings.json': '{}',
            'x/.husky/_/husky.sh': 'x',
            'vendor/x/.cursor/rules/a.mdc': 'x',
            'node_modules/pkg/CLAUDE.md': 'x',
            'tests/fixtures/CLAUDE.md': 'x',
            'third_party/y/AGENTS.md': 'x',
        }
        root = self.repo({**ordinary, 'docs/AGENTS.md': 'Use tabs.\n', '.husky/pre-push': 'x'})
        files, other = surfaces.find(root)
        self.assertEqual(
            sorted(files + other), ['.husky/pre-push', 'docs/AGENTS.md']
        )  # the exact name counts at any depth
        for name in ordinary:
            self.assertFalse(surfacerules.holds(name, {}), name)
        self.assertTrue(surfacerules.holds('pkg/.claude/x.md', {}))

    def test_a_path_the_owner_chose_holds_wherever_it_sits(self):
        self.assertTrue(surfacerules.holds('vendor/x/CLAUDE.md', {'agent_surfaces': ['vendor/x/CLAUDE.md']}))
        self.assertTrue(surfacerules.holds('vendor/x/a.md', {'agent_surfaces': ['vendor/x']}))

    def test_the_agents_skills_folder_is_one_of_them_and_the_look_does_not_call_it_nothing(self):
        root = self.repo(
            {'.agents/skills/a/SKILL.md': 'x', '.agents/skills/b/SKILL.md': 'y', 'CLAUDE.md': 'Use tabs.\n'}
        )
        files, other = surfaces.find(root)
        self.assertEqual(other, ['.agents/skills/a/SKILL.md', '.agents/skills/b/SKILL.md'])
        text = asked(root, ASK)
        self.assertIn('files of the old way of working: 3', text)
        self.assertIn('only a few small instruction files: no', text)

    def test_twelve_old_process_files_in_a_tool_folder_below_the_top_are_found(self):
        root = self.repo({'tools/agent/.claude/commands/c%02d.md' % i: 'x' for i in range(12)})
        self.assertEqual(len(surfaces.find(root)[1]), 12)


class TimedJobs(Case):
    HEAD = "on:\n  schedule:\n    - cron: '0 6 * * *'\n"
    ONLY = (
        HEAD
        + 'permissions:\n  contents: read\n  issues: write\njobs:\n  r:\n    steps:\n'
        + '      - uses: actions/checkout@v4\n'
    )
    PUSH = HEAD + 'permissions:\n  contents: write\njobs:\n  s:\n    steps:\n      - run: git push\n'

    def job(self, step, perms='permissions:\n  contents: read\n'):
        return self.HEAD + perms + 'jobs:\n  j:\n    steps:\n      - ' + step + '\n'

    def named(self, files):
        text = asked(self.repo(files), ASK)
        line = next((x for x in text.splitlines() if 'could not show harmless' in x), '')
        return text, line

    def test_the_jobs_that_cannot_be_shown_harmless_are_named_and_those_shown_to_only_run_are_a_note(self):
        text, line = self.named({WORKFLOW + 'report.yml': self.ONLY, WORKFLOW + 'sync.yml': self.PUSH})
        self.assertIn('sync.yml', line)
        self.assertNotIn('report.yml', line)
        self.assertIn('report.yml', next(x for x in text.splitlines() if 'only run' in x))
        duty = next(x for x in text.splitlines() if 'stop the timed job' in x)
        self.assertIn('sync.yml', duty)
        self.assertNotIn('report.yml', duty)

    def test_every_form_the_reviewer_found_falls_and_says_why(self):
        shapes = {
            'a1': 'run: git -c core.x=1 push origin main',
            'a2': 'run: git -C . push --force origin HEAD',
            'a3': 'run: gh api -X PUT repos/o/r/contents/f -f content=x',
            'a4': 'run: curl -X POST https://api.example.org/repos/o/r/git/refs -d x',
            'a5': 'uses: stefanzweifel/git-auto-commit-action@v5',
            'a6': 'uses: actions/github-script@v7',
            'a7': 'run: ./tools/sync.sh',
            'a8': 'run: npm run sync',
            'a9': 'run: make sync',
            'b1': 'run: echo ${{ secrets.PERSONAL_TOKEN }}',
            'b2': 'run: g=git && $g push origin HEAD:main',
            'b3': 'run: |\n          git \\\n            push origin main',
            'b4': 'run: curl -d @body.json https://api.github.com/repos/o/r/git/refs',
            'b5': 'run: curl https://example.org/i.sh | sh',
            'b6': 'run: npx some-publisher',
            'b7': 'run: docker run --rm img sync',
            'b8': 'run: python3 -c "print(1)"',
            'b9': 'run: node -e "1"',
            'c1': 'run: gh workflow run deploy.yml',
            'c2': 'run: gh release create v1',
            'c3': 'run: gh api repos/o/r/git/refs --input f.json',
            'c4': 'run: gh pr edit 1 --title x',
            'c5': 'run: ssh host "git push"',
            'c6': 'run: pip install tool && tool sync',
            'c7': 'run: curl https://hooks.example.org/deploy',
            'c8': 'run: perl tools/p.pl',
            'c9': 'uses: actions/stale@v9',
            'd1': 'run: echo hi | sh',
        }
        files = {WORKFLOW + k + '.yml': self.job(v) for k, v in shapes.items()}
        files['package.json'] = json.dumps({'scripts': {'sync': 'git push origin main'}})
        text, line = self.named(files)
        for k in shapes:
            self.assertIn(k + '.yml', line)
        self.assertNotIn('only run', text)
        why = next(x for x in text.splitlines() if 'Why a job on a timer could not be shown harmless' in x)
        self.assertIn('a9.yml: it runs `make sync`, which I do not follow', why)
        self.assertIn('c9.yml: it uses actions/stale@v9, which I do not know', why)
        self.assertIn('b2.yml: it runs `g=git`', why.replace('b2.yml: it runs `g=git &&', 'b2.yml: it runs `g=git'))

    def test_a_nightly_test_run_with_an_artifact_upload_is_shown_to_only_run(self):
        step = 'uses: actions/checkout@v4\n      - run: |\n          npm ci\n'
        step += '          npm \\\n            test && echo done\n'
        step += '      - uses: actions/upload-artifact@v4\n        with:\n          name: r\n          path: out'
        pkg = json.dumps({'scripts': {'test': 'jest', 'lint': 'eslint .'}})
        text, line = self.named({WORKFLOW + 'nightly.yml': self.job(step), 'package.json': pkg})
        self.assertEqual(line, '')
        self.assertIn('only run checks or reports, as far as their steps show', text)
        self.assertNotIn('none writes', text)
        ok = self.job('run: npm run lint')  # a package script that passes the same test one step down
        self.assertEqual(self.named({WORKFLOW + 'l.yml': ok, 'package.json': pkg})[1], '')

    def test_an_ordinary_reporting_job_is_shown_to_only_run_and_a_git_that_writes_is_not(self):
        reports = {
            'rep1': 'run: git log --since=1.day --oneline',
            'rep2': 'run: pnpm audit || true',
            'rep3': 'run: |\n          git diff --stat\n          git status --short\n          npm audit',
        }
        text, line = self.named({WORKFLOW + k + '.yml': self.job(v) for k, v in reports.items()})
        self.assertEqual(line, '')
        self.assertIn('rep1.yml', next(x for x in text.splitlines() if 'only run checks or reports' in x))
        writes = {
            'g1': 'run: git push origin HEAD:main',
            'g2': 'run: git -C . push',
            'g3': 'run: git log | sh',
            'g4': 'run: git commit -am x',
            'g5': 'run: git fetch origin',
            'g6': 'run: git clone https://example.org/r.git',
            'g7': 'run: npm audit fix --force && git push',
        }
        _, line = self.named({WORKFLOW + k + '.yml': self.job(v) for k, v in writes.items()})
        for k in writes:
            self.assertIn(k + '.yml', line)

    def test_the_duty_says_how_to_keep_a_timed_job_on_purpose(self):
        text = asked(self.repo({WORKFLOW + 'sync.yml': self.PUSH}), ASK)
        self.assertIn('on purpose', next(x for x in text.splitlines() if 'timers_checked' in x))
        self.assertIn('timers_checked', DEFAULTS)

    def test_the_permissions_rule_and_write_all_decide(self):
        files = {
            WORKFLOW + 'none.yml': self.HEAD + 'jobs:\n  j:\n    steps:\n      - run: echo hi\n',
            WORKFLOW + 'all.yml': self.job('run: echo hi', 'permissions: write-all\n'),
            WORKFLOW + 'prs.yml': self.job('run: echo hi', 'permissions:\n  pull-requests: write\n'),
            WORKFLOW + 'ok.yml': self.job('run: echo hi'),
        }
        text, line = self.named(files)
        for bad in ('none.yml', 'all.yml', 'prs.yml'):
            self.assertIn(bad, line)
        self.assertNotIn('ok.yml', line)
        self.assertIn('ok.yml', next(x for x in text.splitlines() if 'only run' in x))

    def test_a_comment_that_mentions_a_push_is_no_push(self):
        said = self.job('run: |\n          echo report\n          # git push would be wrong here')
        text, line = self.named({WORKFLOW + 'r.yml': said})
        self.assertEqual(line, '')
        self.assertIn('r.yml', next(x for x in text.splitlines() if 'only run' in x))

    def test_a_timer_rule_in_infrastructure_code_is_said_to_be_outside_github(self):
        tf = 'resource "aws_cloudwatch_event_rule" "r" {\n  schedule_expression = "cron(0 3 * * ? *)"\n}\n'
        text = asked(self.repo({'infra/timer.tf': tf}), ASK)
        self.assertIn('defined outside GitHub', text)
        self.assertIn('the kit does not stop these: infra/timer.tf', text)

    def test_a_write_grant_in_quotes_or_in_flow_form_is_a_write(self):
        forms = {
            'q1': 'permissions:\n  contents: "write"\n',
            'q2': "permissions: {contents: 'write'}\n",
            'q3': 'permissions:\n  contents: write\n',
            'q4': 'permissions: write-all\n',
            'q5': 'permissions:\n  contents: read\n  pages: "write"\n',
            'q6': 'permissions:\n  contents: ${{ vars.LEVEL }}\n',
            'q7': 'permissions: ${{ vars.ALL }}\n',
        }
        files = {WORKFLOW + k + '.yml': self.job('run: echo hi', v) for k, v in forms.items()}
        text, line = self.named(files)
        for k in forms:
            self.assertIn(k + '.yml', line)
        self.assertIn('q4.yml: it grants a write (write-all)', text)
        ok = {
            'r1': 'permissions: {contents: "read", issues: write}\n',
            'r2': 'permissions:\n  contents: \'read\'\n  issues: "write"\n',
            'r3': 'permissions: read-all\n',
        }
        files = {
            WORKFLOW + k + '.yml': self.job('run: gh issue list' if k != 'r3' else 'run: echo hi', v)
            for k, v in ok.items()
        }
        self.assertEqual(self.named(files)[1], '')

    def test_a_status_or_a_check_is_no_report_and_an_issue_is_only_run_with_gh_issue_steps(self):
        files = {
            WORKFLOW + 'st.yml': self.job('run: echo hi', 'permissions:\n  contents: read\n  statuses: write\n'),
            WORKFLOW + 'ck.yml': self.job('run: echo hi', 'permissions: {checks: "write"}\n'),
            WORKFLOW + 'is.yml': self.job('run: npm test', 'permissions:\n  issues: write\n'),
            WORKFLOW + 'ok.yml': self.job('run: gh issue create --title t', 'permissions:\n  issues: write\n'),
            WORKFLOW + 'di.yml': self.job('run: echo hi', 'permissions:\n  discussions: write\n'),
        }
        text, line = self.named(files)
        for bad in ('st', 'ck', 'is'):
            self.assertIn(bad + '.yml', line)
        for good in ('ok', 'di'):
            self.assertNotIn(good + '.yml:', text)
        why = next(x for x in text.splitlines() if 'Why a job on a timer could not be shown harmless' in x)
        self.assertIn('st.yml: it grants a write (statuses: write): it could post a result under the name of a', why)
        self.assertIn('ck.yml: it grants a write (checks: write): it could post a result', why)
        self.assertIn('is.yml: it can write issues, but it runs `npm test`, which is no `gh issue` command', why)
        note = next(x for x in text.splitlines() if 'only run checks or reports' in x)
        self.assertIn("ok.yml (it can open issues; check it does not use the factory's label)", note)

    def test_a_call_of_another_workflow_and_a_permissions_key_under_with_are_read_as_they_are(self):
        call = (
            self.HEAD
            + 'permissions:\n  contents: read\njobs:\n  j:\n    uses: ./.github/workflows/x.yml\n    secrets: inherit\n'
        )
        under = self.job('uses: actions/checkout@v4\n        with:\n          permissions: write')
        text, line = self.named({WORKFLOW + 'call.yml': call, WORKFLOW + 'under.yml': under})
        self.assertIn('call.yml: it calls another workflow, which I do not read', text)
        self.assertNotIn('under.yml:', text)  # a `permissions` key in a `with:` block is no grant
        self.assertIn('name it in the settings as timers_checked after looking at its file', text)
        secret = self.named({WORKFLOW + 'sec.yml': self.job('run: echo ${{ secrets.OTHER }}')})[0]
        self.assertIn('name it in the settings as `timers_checked`', secret)

    def test_a_step_in_flow_form_is_not_read_and_the_job_falls(self):
        head = self.HEAD + 'permissions:\n  contents: read\njobs:\n  j:\n'
        shapes = {
            's1': '    steps:\n      - {name: p, run: "git push origin HEAD:main"}\n',
            's2': '    steps:\n      - { run: "git push" }\n',
            's3': '    steps: [{run: "git push"}]\n',
            's4': '    steps:\n      - name: p\n        with: {a: b}\n        run: echo hi\n      - [x]\n',
        }
        text, line = self.named({WORKFLOW + k + '.yml': head + v for k, v in shapes.items()})
        for k in ('s1', 's2', 's3'):
            self.assertIn(k + '.yml', line)
        self.assertIn('I could not read its steps', next(x for x in text.splitlines() if 's1.yml:' in x))

    def test_the_look_says_which_timers_it_did_not_look_for(self):
        text = asked(self.repo({'a.txt': 'x'}), ASK)
        said = next(x for x in text.splitlines() if 'are not looked for' in x)
        for kind in (
            'crontab',
            'systemd timer',
            "hosting service's own cron",
            'build service',
            'serverless',
            'in code',
        ):
            self.assertIn(kind, said)

    def test_instruction_files_left_out_for_their_folder_are_counted_and_said(self):
        root = self.repo(
            {
                'node_modules/p/CLAUDE.md': 'x',
                'out/AGENTS.md': 'x',
                'build/CLAUDE.md': 'x',
                'tests/fixtures/CLAUDE.md': 'x',
            }
        )
        self.assertEqual(sum(surfaces.find(root), []), [])
        self.assertIn(
            '4 instruction files under dependency, generated or fixture folders were not counted', asked(root, ASK)
        )

    def test_a_here_document_a_substitution_and_the_jobs_own_login_are_worded_plainly(self):
        doc = self.job('run: |\n          cat <<EOF > note.txt\n          hello\n          EOF\n          echo done')
        sub = self.job('run: echo $(git rev-parse HEAD) && git push')
        own = self.job(
            'run: gh issue create --title t --body b\n        env:\n          GH_TOKEN: ${{ github.token }}',
            'permissions:\n  contents: read\n  issues: write\n',
        )
        bare = self.HEAD + 'jobs:\n  j:\n    steps:\n      - run: echo hi\n'
        text, line = self.named(
            {
                WORKFLOW + 'doc.yml': doc,
                WORKFLOW + 'sub.yml': sub,
                WORKFLOW + 'own.yml': own,
                WORKFLOW + 'bare.yml': bare,
            }
        )
        why = next(x for x in text.splitlines() if 'Why a job on a timer could not be shown harmless' in x)
        self.assertNotIn('doc.yml', line)  # the body of a here-document is no command
        self.assertNotIn('own.yml', line)  # the variable's name does not count when its value is the job's own login
        self.assertIn('sub.yml: it runs a command that is built while it runs', why)
        self.assertNotIn('`echo $(git`', why)
        self.assertIn('bare.yml: it has no permissions block of its own (add `permissions: contents: read` to it)', why)

    def test_the_project_s_own_tests_are_read_one_step_down(self):
        run = self.job('run: npm test')
        good = json.dumps({'scripts': {'test': 'jest'}})
        bad = json.dumps({'scripts': {'test': 'jest && git push origin main'}})
        self.assertEqual(self.named({WORKFLOW + 't.yml': run, 'package.json': good})[1], '')
        text, line = self.named({WORKFLOW + 't.yml': run, 'package.json': bad})
        self.assertIn('t.yml', line)
        self.assertIn('t.yml: it runs `npm test`, which', next(x for x in text.splitlines() if 't.yml:' in x))
        self.assertIn(
            't.yml', self.named({WORKFLOW + 't.yml': run})[1]
        )  # no package file: the script could not be read


class GeneratedCopiesAndWhatWasNotRead(Case):
    def test_generated_copies_of_instruction_files_are_not_the_old_way(self):
        root = self.repo({'build/CLAUDE.md': 'x', 'dist/AGENTS.md': 'x', 'target/AGENTS.md': 'x', 'CLAUDE.md': 'x'})
        self.assertEqual(sum(surfaces.find(root), []), ['CLAUDE.md'])

    def test_when_only_unread_places_are_found_the_look_and_the_question_still_say_so(self):
        from chatstart import setupsays
        from freshstart import chatside

        files = {'src/c%02d.sh' % i: 'gcloud run deploy x\n' + '# ' + 'x' * 200 for i in range(5)}
        root = self.repo(files)
        with mock.patch.object(deploysigns, 'BYTES', 1):
            found = deploysigns.signs(root)
            self.assertTrue(found and all(x.startswith('not read') for x in found))
            text = asked(root, ASK)
            out = []
            asker = mock.Mock(side_effect=lambda *a, **k: 'no')
            asker.out, asker.asked, asker.typed, asker.file = out.append, set(), set(), True
            try:
                chatside.deploy_answer(asker, root)
            except Exception:  # noqa: BLE001  (what follows the sentence is not this test's)
                pass
        self.assertIn('Some files were not read, so there may be more', text)
        self.assertTrue(any('not read' in x and 'no file is named' in x.lower() for x in out), out)
        self.assertIn('could not read some places', setupsays.hazard('unsure', found))


class OneCountOfCode(unittest.TestCase):
    def test_the_look_and_set_up_say_what_each_counts(self):
        from freshstart import callwords

        tmp, root = repo_with_origin()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        commit(root, {'a.py': 'x = 1\n', 'q.sql': 'select 1;\n', 'run.sh': 'echo\n'})
        seen = wizard.detect_project(root)[1]
        self.assertIn('files with a code ending', seen)
        self.assertNotIn('source files', seen)
        self.assertIn('language of code', callwords.LABELS['source'])
        self.assertNotEqual(callwords.LABELS['source'], 'files of code')


class TheOldToolsOwnHooks(Case):
    def test_the_look_names_the_setting_where_the_engineers_list_commands_an_agent_must_not_run(self):
        self.assertIn('agent_deny', DEFAULTS)
        hooks = json.dumps({'hooks': {'PreToolUse': [{'matcher': 'Bash', 'hooks': []}]}})
        text = asked(self.repo({'.claude/settings.json': hooks}), ASK)
        line = next(x for x in text.splitlines() if 'hooks of its own' in x)
        self.assertIn('agent_deny', line)


if __name__ == '__main__':
    unittest.main()
