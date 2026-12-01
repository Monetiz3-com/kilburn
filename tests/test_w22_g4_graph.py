"""A task runner is judged by every task a run would start (through the real hook entry, in a real git work tree, a work
area of its own for each case): the graph of turbo and nx is followed (`dependsOn`, `^task`, `package#task`), a graph
that was not read in full refuses a run when a package deploys, `lerna publish` is a release and `lerna bootstrap` an
install, `mise` and `deno` tasks are followed like make and just, the commands that run a package's lifecycle scripts
are told from the ones that do not, a flag that turns the scripts off turns the hooks off, and each rule of the reader
that the other tests did not reach has its own case."""

import json
import unittest

import _paths  # noqa: F401

import test_w22_g2_run as base
import test_w22_g4_run as lk
from freshstart import runners, runsigns


def pkg(name, uses=(), **scripts):
    return json.dumps({'name': name, 'scripts': scripts, 'dependencies': {u: 'workspace:*' for u in uses}})


def ask(files, cmd, folder='', cfg=None):
    root = lk.repo(files)
    return base.ask(cmd, root, names=runsigns.named_why(root, cfg), folder=folder)


def refused(case, files, cmds, folder=''):
    for cmd in cmds:
        r = ask(files, cmd, folder)
        case.assertEqual(r.returncode, 2, (cmd, folder, r.stdout, r.stderr))


def runs(case, files, cmds, folder=''):
    for cmd in cmds:
        r = ask(files, cmd, folder)
        case.assertEqual(r.returncode, 0, (cmd, folder, r.stdout, r.stderr))


ROOT = {'package.json': json.dumps({'name': 'root', 'private': True, 'workspaces': ['packages/*']})}
TURBO = dict(
    ROOT,
    **{
        'turbo.json': json.dumps(
            {
                'tasks': {
                    'build': {'dependsOn': ['^deploy']},
                    'lint': {'dependsOn': ['codegen']},
                    'codegen': {'dependsOn': ['dep#deploy']},
                    'loop': {'dependsOn': ['loop']},
                    'plain': {},
                }
            }
        ),
        'packages/app/package.json': pkg(
            'app', ['dep'], build='tsc', lint='eslint', codegen='true', loop='true', plain='true'
        ),
        'packages/dep/package.json': pkg('dep', deploy='wrangler deploy', build='tsc'),
        'packages/other/package.json': pkg('other', plain='true'),
    },
)


class Graph(unittest.TestCase):
    def test_what_a_task_depends_on_is_judged_with_it(self):
        refused(
            self,
            TURBO,
            (
                'turbo run build --filter app',  # the dependency's own `deploy`, through `^deploy`
                'turbo run build --filter=app',
                'turbo build --filter app',
                'npx turbo run build',
                'turbo run lint --filter app',  # `codegen` in the same package, then `dep#deploy`
            ),
        )
        runs(
            self,
            TURBO,
            ('turbo run plain --filter app', 'turbo run loop --filter app', 'turbo run plain'),
        )

    def test_a_comment_or_a_trailing_comma_does_not_hide_the_graph(self):
        text = '// the graph\n{"tasks": {"build": {"dependsOn": ["^deploy",],}} /* done */}\n'
        files = dict(TURBO, **{'turbo.json': text})
        refused(self, files, ('turbo run build --filter app',))

    def test_the_older_pipeline_key_is_read(self):
        files = dict(TURBO, **{'turbo.json': json.dumps({'pipeline': {'build': {'dependsOn': ['^deploy']}}})})
        refused(self, files, ('turbo run build --filter app',))

    def test_a_task_of_one_package_is_the_entry_of_that_package(self):
        entry = {'tasks': {'app#build': {'dependsOn': ['dep#deploy']}, 'build': {}}}
        files = dict(TURBO, **{'turbo.json': json.dumps(entry)})
        refused(self, files, ('turbo run build --filter app',))
        runs(self, files, ('turbo run build --filter dep',))

    def test_nx_targets_default_and_project_files(self):
        files = dict(
            ROOT,
            **{
                'nx.json': json.dumps({'targetDefaults': {'build': {'dependsOn': ['^ship']}}}),
                'apps/app/project.json': json.dumps(
                    {
                        'name': 'app',
                        'targets': {
                            'build': {'executor': 'nx:run-commands', 'options': {'command': 'tsc'}},
                            'serve': {
                                'dependsOn': ['ship'],
                                'executor': 'nx:run-commands',
                                'options': {'command': 'node server.js'},
                            },
                            'ship': {'executor': 'nx:run-commands', 'options': {'commands': ['aws s3 sync . s3://x']}},
                            'quiet': {'executor': 'nx:run-commands', 'options': {'command': 'true'}},
                        },
                    }
                ),
            },
        )
        refused(self, files, ('nx run app:serve', 'nx serve app', 'nx run app:build', 'nx run-many -t build'))
        runs(self, files, ('nx run app:quiet',))

    def test_a_graph_that_was_not_read_refuses_a_run_when_a_package_deploys(self):
        for text in ('{ not json', ' ' * 401000):
            files = dict(TURBO, **{'turbo.json': text})
            r = ask(files, 'turbo run plain --filter other')
            self.assertEqual(r.returncode, 2, (len(text), r.stdout, r.stderr))
            self.assertIn('not read in full', r.stderr)
            self.assertIn('Run the package script by name', r.stderr)
            self.assertEqual(ask(files, 'npm run build', 'packages/dep').returncode, 0)
        clean = {k: v for k, v in TURBO.items() if k != 'packages/dep/package.json'}
        clean['turbo.json'] = '{ not json'
        runs(self, clean, ('turbo run plain --filter other',))

    def test_a_graph_larger_than_the_bound_is_not_followed_to_its_end(self):
        tasks = {'t%d' % i: {'dependsOn': ['t%d' % (i + 1)]} for i in range(5100)}
        files = dict(TURBO, **{'turbo.json': json.dumps({'tasks': tasks})})
        r = ask(files, 'turbo run t0')
        self.assertEqual(r.returncode, 2, (r.stdout, r.stderr))
        self.assertIn('not read in full', r.stderr)


MONO = dict(
    ROOT,
    **{
        'packages/boot/package.json': json.dumps({'name': 'boot', 'scripts': {'postinstall': 'terraform apply'}}),
        'packages/web/package.json': pkg('web', build='tsc'),
    },
)


class Lerna(unittest.TestCase):
    def test_publish_is_a_release_and_bootstrap_an_install(self):
        refused(self, MONO, ('lerna publish', 'npx lerna publish from-git', 'lerna publish --yes'))
        refused(self, MONO, ('lerna bootstrap', 'npx lerna bootstrap'))
        runs(self, MONO, ('lerna bootstrap --ignore-scripts', 'lerna run build --scope web', 'lerna ls'))


MISE = dict(
    ROOT,
    **{
        'mise.toml': (
            '[tasks.ship]\nrun = "wrangler deploy"\n\n[tasks.check]\nrun = "echo ok"\n\n'
            '[tasks.all]\ndepends = ["ship"]\nrun = "echo done"\n\n[tasks."ci:go"]\nrun = "mise run ship"\n'
        ),
        'deno.json': json.dumps(
            {
                'tasks': {
                    'ship': 'wrangler deploy',
                    'check': 'deno test',
                    'all': 'deno task ship',
                    'x': {'command': 'ls'},
                }
            }
        ),
        'packages/app/package.json': pkg('app', ci='mise run check', go='deno task ship', fine='deno task check'),
    },
)


class MiseAndDeno(unittest.TestCase):
    def test_a_task_is_followed_like_a_make_target(self):
        refused(
            self,
            MISE,
            (
                'mise run ship',
                'mise ship',
                'mise r ship',
                'mise run all',
                'mise run ci:go',
                'deno task ship',
                'deno task all',
                'npm run go -w app',
            ),
        )
        runs(
            self,
            MISE,
            ('mise run check', 'mise check', 'deno task check', 'deno test', 'deno task x', 'npm run fine -w app'),
        )

    def test_a_dotted_file_and_a_commented_deno_file_are_read(self):
        files = dict(ROOT, **{'.mise.toml': '[tasks.ship]\nrun = "terraform apply"\n'})
        refused(self, files, ('mise run ship',))
        files = dict(ROOT, **{'deno.jsonc': '// tasks\n{"tasks": {"ship": "wrangler deploy",}}'})
        refused(self, files, ('deno task ship',))


FLAG = dict(
    ROOT,
    **{
        'packages/hooky/package.json': pkg(
            'hooky', test='jest', pretest='npm publish', build='tsc', prebuild='wrangler deploy', posttest='true'
        ),
    },
)


class HooksOff(unittest.TestCase):
    def test_the_flag_that_turns_the_scripts_off_turns_the_hooks_off(self):
        runs(
            self,
            FLAG,
            ('npm run build --ignore-scripts', 'npm test --ignore-scripts', 'pnpm --ignore-scripts test'),
            'packages/hooky',
        )
        refused(self, FLAG, ('npm run build', 'npm test', 'pnpm test'), 'packages/hooky')

    def test_a_flag_set_to_false_is_no_flag(self):
        refused(
            self, FLAG, ('npm run build --ignore-scripts=false', 'npm test --ignore-scripts=false'), 'packages/hooky'
        )
        refused(self, only('postinstall'), ('npm install --ignore-scripts=false',))

    def test_buns_own_runner_runs_no_package_script(self):
        files = dict(ROOT, **{'packages/t/package.json': pkg('t', test='wrangler deploy')})
        runs(self, files, ('bun test', 'bun test --coverage'), 'packages/t')
        refused(self, files, ('bun run test',), 'packages/t')


LIFE = dict(
    ROOT,
    **{
        'package.json': json.dumps(
            {'name': 'root', 'private': True, 'workspaces': ['packages/*'], 'scripts': {'test': 'jest'}}
        )
    },
)


def only(hook, name='life', **more):
    """A project whose only deploying script is one hook of one package."""
    return dict(LIFE, **{'packages/%s/package.json' % name: pkg(name, **{hook: 'wrangler deploy'}, **more)})


class WhatARunStarts(unittest.TestCase):
    def test_pack_runs_prepare(self):
        refused(self, only('prepare'), ('npm pack -w life', 'npm pack', 'npm pack --workspace life'), '')

    def test_version_runs_its_own_hook(self):
        refused(self, only('version'), ('npm version patch -w life',))

    def test_publish_runs_prepare(self):
        self.assertIn(
            'runin:packages/life:prepare',
            runners.keys('npm', ['publish', '-w', 'life'], '', '.', _names(only('prepare'))),
        )

    def test_rebuild_is_an_install_word(self):
        refused(self, only('postinstall'), ('npm rebuild', 'npm rb', 'npm rebuild -w life', 'pnpm rebuild'))

    def test_an_install_at_a_folder_that_holds_scripts_is_judged_in_every_package(self):
        refused(self, only('postinstall'), ('npm install', 'npm ci', 'yarn', 'pnpm install'))

    def test_the_short_spellings_of_test_run_the_script(self):
        files = dict(ROOT, **{'packages/t/package.json': pkg('t', test='wrangler deploy')})
        refused(self, files, ('npm t', 'npm tst', 'npm test'), 'packages/t')

    def test_a_dash_w_is_the_root_for_pnpm_and_a_workspace_for_npm_only(self):
        files = dict(
            ROOT,
            **{
                'package.json': json.dumps({'name': 'root', 'workspaces': ['packages/*'], 'scripts': {'ship': 'echo'}}),
                'packages/web/package.json': pkg('web', ship='wrangler deploy'),
            },
        )
        runs(self, files, ('pnpm -w ship', 'pnpm --workspace-root ship'), 'packages/web')
        refused(self, files, ('npm run ship -w web', 'pnpm ship'), 'packages/web')
        self.assertEqual(runners.parse('pnpm', ['ship', '-w=web']).pick, [('root', '')])
        self.assertEqual(runners.parse('npm', ['run', 'ship', '-w=web']).pick, [('name', 'web')])

    def test_the_folder_a_workspace_is_named_by_is_looked_for_in_the_project_too(self):
        files = dict(
            ROOT,
            **{
                'packages/a/package.json': pkg('a', build='tsc'),
                'packages/b/package.json': pkg('b', build='wrangler deploy'),
            },
        )
        runs(self, files, ('npm run build -w packages/a',), 'packages/b')
        refused(self, files, ('npm run build -w packages/b',), 'packages/a')

    def test_only_what_the_docs_say_runs_the_root_scripts(self):
        # npm: a bare install runs the root's install scripts; with a package named, uninstall, prune, dedupe and
        # `audit fix` run its `dependencies` scripts only, `link` runs `prepare`, `restart` runs `restart` or `stop`
        # and `start`, each with its own pre and post
        post = only('postinstall')
        runs(
            self,
            post,
            (
                'npm uninstall x',
                'npm remove x',
                'npm rm x',
                'npm prune',
                'npm dedupe',
                'npm audit fix',
                'npm install x',
            ),
        )
        refused(self, post, ('npm install', 'npm update'))
        deps = only('postdependencies')
        refused(self, deps, ('npm uninstall x', 'npm prune', 'npm dedupe', 'npm audit fix', 'npm install x'))
        refused(self, only('prepare'), ('npm link',))
        for hook in ('prestop', 'stop', 'poststop', 'prestart', 'start', 'poststart', 'restart', 'prerestart'):
            refused(self, only(hook), ('npm restart',))
        refused(self, post, ('yarn remove x', 'pnpm remove x', 'pnpm uninstall x'))


def _names(files):
    return runsigns.named_why(lk.repo(files))


if __name__ == '__main__':
    unittest.main()


def _deploy_root(**extra):
    files = dict(ROOT, **{'packages/dep/package.json': pkg('dep', deploy='wrangler deploy', build='tsc')})
    files.update(extra)
    return files


BAD_TURBO = (
    '{"tasks": 5}',
    '{"tasks": [1, 2]}',
    '{"pipeline": 5}',
    '{"tasks": {"build": {"dependsOn": 5}}}',
    '{"tasks": {"build": 5}}',
    '{"tasks": {"build": {"dependsOn": [5]}}}',
    '[' * 100000 + ']' * 100000,
    '{"tasks": ' * 100000,
    '{"tasks": ""}',
    '{"tasks": {"build": {"dependsOn": "deploy"}}}',
    '{"tasks": {"build": {"dependsOn": ["deploy"]}}, "pipeline": {}, "x": ' + '[' * 100000 + ']' * 100000 + '}',
)
BAD_NX = (
    ('nx.json', '{"targetDefaults": 5}'),
    ('nx.json', '{"targetDefaults": {"build": {"dependsOn": 5}}}'),
    ('project.json', '{"name": "p", "targets": 5}'),
    ('project.json', '{"name": "p", "targets": {"a": {"options": {"commands": 5}}}}'),
    ('project.json', '{"name": "p", "targets": {"a": {"options": {"commands": [{"command": 5}]}}}}'),
    ('project.json', '{"name": "p", "targets": {"a": {"command": 5}}}'),
    ('package.json', '{"name": "p", "nx": 5}'),
    ('package.json', '{"name": "p", "nx": {"targets": {"a": 5}}}'),
    ('nx.json', '{"targetDefaults": {"@nx/js:tsc": {"dependsOn": ["^build"]}}}'),  # by executor: matched to no task
)


class Malformed(unittest.TestCase):
    def test_a_graph_of_the_wrong_shape_is_not_read_in_full_and_stops_nothing(self):
        for text in BAD_TURBO:
            root = lk.repo(_deploy_root(**{'turbo.json': text}))
            runsigns.named_why(root)  # (what the environment of an agent is made from: it must not raise)
            r = base.ask('turbo run plain', root, names=runsigns.named_why(root))
            self.assertEqual(r.returncode, 2, (text[:40], r.stdout, r.stderr))
            self.assertIn('not read in full', r.stderr)
            self.assertEqual(
                base.ask('npm run build', root, names=runsigns.named_why(root), folder='packages/dep').returncode, 0
            )
        for name, text in BAD_NX:
            files = _deploy_root(**{'apps/p/' + name: text}) if name != 'nx.json' else _deploy_root(**{name: text})
            root = lk.repo(files)
            r = base.ask('nx run-many -t build', root, names=runsigns.named_why(root))
            self.assertEqual(r.returncode, 2, (name, text[:40], r.stdout, r.stderr))
            self.assertIn('not read in full', r.stderr)

    def test_a_bad_file_of_one_tool_does_not_refuse_another(self):
        root = lk.repo(_deploy_root(**{'turbo.json': '{"tasks": 5}', 'nx.json': '{"targetDefaults": 5}'}))
        names = runsigns.named_why(root)
        self.assertEqual(base.ask('turbo run plain', root, names=names).returncode, 2)
        self.assertEqual(base.ask('nx run-many -t plain', root, names=names).returncode, 2)
        root = lk.repo(_deploy_root(**{'turbo.json': '{"tasks": 5}'}))
        names = runsigns.named_why(root)
        for cmd in ('nx run-many -t plain', 'lerna run plain', 'nx graph', 'turbo prune web'):
            self.assertEqual(base.ask(cmd, root, names=names).returncode, 0, cmd)
        root = lk.repo(_deploy_root(**{'nx.json': '{"targetDefaults": 5}'}))
        names = runsigns.named_why(root)
        for cmd in ('turbo run plain', 'nx graph', 'nx show projects', 'nx reset'):
            self.assertEqual(base.ask(cmd, root, names=names).returncode, 0, cmd)
        self.assertEqual(base.ask('lerna run plain', root, names=names).returncode, 2)  # lerna runs by nx's graph

    def test_a_deep_package_file_stops_nothing(self):
        root = lk.repo(_deploy_root(**{'packages/deep/package.json': '{"a": ' * 20000 + '1' + '}' * 20000}))
        names = runsigns.named_why(root)
        self.assertEqual(base.ask('npm run build', root, names=names, folder='packages/dep').returncode, 0)


NX = dict(
    ROOT,
    **{
        'nx.json': json.dumps({'targetDefaults': {'build': {'dependsOn': ['^ship']}}}),
        'packages/dep/package.json': pkg('dep', ship='true'),
        'packages/app/package.json': pkg('app', ['dep'], build='tsc'),
    },
)


class Nx(unittest.TestCase):
    def test_a_target_of_a_project_file_in_the_short_form_is_read(self):
        files = dict(
            ROOT,
            **{'apps/a/project.json': json.dumps({'name': 'a', 'targets': {'ship': {'command': 'wrangler deploy'}}})},
        )
        refused(self, files, ('nx run a:ship', 'nx ship a'))

    def test_the_nx_key_of_a_package_file_is_read(self):
        text = json.dumps({'name': 'web', 'nx': {'targets': {'ship': {'command': 'terraform apply'}}}})
        files = dict(ROOT, **{'packages/web/package.json': text})
        refused(self, files, ('nx run web:ship', 'nx run-many -t ship'))
        text = json.dumps(
            {'name': 'web', 'nx': {'targets': {'go': {'dependsOn': ['ship']}, 'ship': {'command': 'aws s3 rm x'}}}}
        )
        refused(self, dict(ROOT, **{'packages/web/package.json': text}), ('nx run web:go',))

    def test_a_dependency_in_the_object_form_is_followed(self):
        for entry in (
            {'dependencies': True, 'target': 'deploy'},
            {'projects': ['dep'], 'target': 'deploy'},
            {'projects': 'dep', 'target': 'deploy'},
            {'projects': 'dependencies', 'target': 'deploy'},
        ):
            files = dict(
                _deploy_root(),
                **{
                    'nx.json': json.dumps({'targetDefaults': {'build': {'dependsOn': [entry]}}}),
                    'packages/app/package.json': pkg('app', ['dep'], build='tsc'),
                },
            )
            refused(self, files, ('nx run app:build', 'nx build app'))
        files = dict(
            _deploy_root(),
            **{
                'nx.json': json.dumps(
                    {'targetDefaults': {'build': {'dependsOn': [{'projects': 'self', 'target': 'build'}]}}}
                ),
                'packages/app/package.json': pkg('app', ['dep'], build='tsc'),
            },
        )
        runs(self, files, ('nx run app:build',))


class OnlyWhatItUses(unittest.TestCase):
    FILES = dict(
        ROOT,
        **{
            'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^build']}}}),
            'nx.json': json.dumps({'targetDefaults': {'build': {'dependsOn': ['^build']}}}),
            'packages/site/package.json': pkg('site', build='tsc'),
            'packages/shop/package.json': pkg('shop', ['mid'], build='tsc'),
            'packages/mid/package.json': pkg('mid', ['pub'], build='tsc'),
            'packages/pub/package.json': pkg('pub', build='wrangler deploy'),
            'packages/bare/package.json': json.dumps({'name': 'bare', 'dependencies': {'pub': '1'}}),
            'apps/proj/project.json': json.dumps({'name': 'proj', 'targets': {'build': {'command': 'tsc'}}}),
        },
    )

    def test_a_package_that_uses_the_deploying_one_is_refused_and_one_that_does_not_runs(self):
        runs(
            self,
            self.FILES,
            ('turbo run build --filter site', 'nx build site', 'nx run site:build', 'lerna run build --scope site'),
        )
        refused(self, self.FILES, ('turbo run build --filter mid', 'turbo run build --filter shop', 'nx build shop'))

    def test_what_a_package_uses_is_followed_through_a_package_with_no_scripts(self):
        files = dict(
            self.FILES,
            **{
                'packages/hub/package.json': json.dumps({'name': 'hub', 'dependencies': {'pub': '1'}}),
                'packages/top/package.json': pkg('top', ['hub'], build='tsc'),
            },
        )
        refused(self, files, ('turbo run build --filter top',))

    def test_the_strict_reading_stays_where_what_a_package_uses_is_not_known(self):
        refused(self, self.FILES, ('turbo run build', 'turbo run build --filter "...site"', 'nx run proj:build'))


class ThroughAPackageWithNoScripts(unittest.TestCase):
    def test_the_own_entry_of_a_package_with_no_scripts_is_followed_to(self):
        files = dict(
            ROOT,
            **{
                'turbo.json': json.dumps(
                    {'tasks': {'build': {'dependsOn': ['^build']}, 'hub#build': {'dependsOn': ['pub#ship']}}}
                ),
                'packages/top/package.json': pkg('top', ['hub'], build='tsc'),
                'packages/hub/package.json': json.dumps({'name': 'hub'}),
                'packages/pub/package.json': pkg('pub', ship='wrangler deploy'),
                'packages/solo/package.json': pkg('solo', build='tsc'),
            },
        )
        refused(self, files, ('turbo run build --filter top',))
        runs(self, files, ('turbo run build --filter solo',))


class WhatIsKept(unittest.TestCase):
    def test_a_package_keeps_only_the_names_of_workspace_packages_it_uses(self):
        files = dict(
            ROOT, **{'packages/a/package.json': pkg('a', ['b', 'lodash', 'react']), 'packages/b/package.json': pkg('b')}
        )
        lines = runsigns.named_why(lk.repo(files))
        self.assertIn('uses:a\tpackages/a\tb', lines)
        self.assertFalse([x for x in lines if 'lodash' in x])


class EachToolItsOwnFiles(unittest.TestCase):
    def test_a_turbo_file_judges_turbo_only(self):
        files = dict(
            _deploy_root(),
            **{
                'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['dep#deploy']}}}),
                'packages/app/package.json': pkg('app', build='tsc'),
            },
        )
        refused(self, files, ('turbo run build --filter app',))
        runs(self, files, ('nx run app:build', 'nx run-many -t build --projects app', 'lerna run build --scope app'))

    def test_an_nx_file_judges_nx_and_lerna(self):
        files = dict(
            _deploy_root(),
            **{
                'nx.json': json.dumps({'targetDefaults': {'build': {'dependsOn': ['dep#deploy']}}}),
                'packages/app/package.json': pkg('app', build='tsc'),
            },
        )
        refused(self, files, ('nx run app:build', 'lerna run build --scope app'))
        runs(self, files, ('turbo run build --filter app',))


class MiseAndDenoWords(unittest.TestCase):
    def test_mise_tasks_run_and_the_options_before_a_deno_task(self):
        refused(self, MISE, ('mise tasks run ship', 'mise t r ship', 'mise run -j 2 ship', 'mise run --jobs 2 all'))
        refused(
            self,
            MISE,
            ('deno task --cwd . ship', 'deno task --config deno.json ship', 'deno --config deno.json task ship'),
        )
        runs(
            self,
            MISE,
            (
                'mise tasks run check',
                'mise tasks ls',
                'deno task --cwd . check',
                'deno task -c deno.json check',
                'deno task --config deno.json',
            ),
        )


def _workspace(n, deploying, group=5, wide=False):
    """A generated workspace of n packages in groups, each package using the next one of its group (or, wide, the next
    two), `deploying` of them with a `deploy` script that `build` depends on through `^deploy`."""
    files = dict(ROOT, **{'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^build', '^deploy']}}})})
    every = n // deploying
    for i in range(n):
        uses = (
            [] if i % group == group - 1 else ['p%d' % (i + 1)] + ['p%d' % (i + 2)] * (wide and i % group < group - 2)
        )
        scripts = {'build': 'tsc'}
        scripts.update({'deploy': 'wrangler deploy'} if i % every == every - 1 else {})
        files['packages/p%d/package.json' % i] = pkg('p%d' % i, uses, **scripts)
    return files


class ALargeWorkspace(unittest.TestCase):
    def test_only_what_the_named_package_reaches_is_followed(self):
        for n, deploying in ((600, 100), (1000, 30)):
            root = lk.repo(_workspace(n, deploying))
            names = runsigns.named_why(root)
            every = n // deploying
            reaches = [i for i in range(0, 60) if any((j % every == every - 1) for j in range(i + 1, i - i % 5 + 5))]
            quiet = [i for i in range(0, 60) if i not in reaches]
            self.assertTrue(reaches and quiet)
            for i in quiet[:6]:
                r = base.ask('turbo run build --filter p%d' % i, root, names=names)
                self.assertEqual(r.returncode, 0, (n, i, r.stderr))
            for i in reaches[:2]:  # (a third block in one run parks the task)
                r = base.ask('turbo run build --filter p%d' % i, root, names=names)
                self.assertEqual(r.returncode, 2, (n, i, r.stdout))

    def test_a_run_that_reaches_more_than_the_bound_is_not_read_in_full(self):
        files = _workspace(3000, 1, group=3000)  # one long chain: a package reaches all the ones after it
        root = lk.repo(files)
        r = base.ask('turbo run build --filter p0', root, names=runsigns.named_why(root))
        self.assertEqual(r.returncode, 2)
        self.assertIn('not read in full', r.stderr)
        self.assertEqual(base.ask('turbo run build --filter p2999', root, names=runsigns.named_why(root)).returncode, 0)

    def test_the_time_the_follow_may_take_is_bounded(self):
        names = ['pkg:a\tp', 'uses:a\tp\t', 'after:turbo\t*\tbuild\tbuild'] + ['x:%d' % i for i in range(3)]
        self.assertEqual(runners.follow([('p', 'build')], names, 'turbo', seconds=-1)[1], False)
        self.assertEqual(runners.follow([('p', 'build')], names, 'turbo')[1], True)


class TwinsWithNoScripts(unittest.TestCase):
    def test_two_packages_of_one_name_are_both_followed_through(self):
        for chain in ('one', 'two'):
            other = 'two' if chain == 'one' else 'one'
            files = dict(
                ROOT,
                **{
                    'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^build']}}}),
                    'packages/%s/package.json' % chain: json.dumps({'name': 'twin', 'dependencies': {'pub': '*'}}),
                    'packages/%s/package.json' % other: json.dumps({'name': 'twin'}),
                    'packages/pub/package.json': pkg('pub', build='wrangler deploy'),
                    'packages/user/package.json': pkg('user', ['twin'], build='tsc'),
                },
            )
            refused(self, files, ('turbo run build --filter user',))


class TheBoundOfARun(unittest.TestCase):
    def test_a_run_that_reaches_hundreds_of_pairs_but_no_deploying_one_runs(self):
        files = dict(ROOT, **{'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^build']}}})})
        for i in range(1000):
            files['packages/c%d/package.json' % i] = pkg('c%d' % i, ['c%d' % (i + 1)] * (i < 999), build='tsc')
        files['packages/side/package.json'] = pkg('side', build='wrangler deploy')
        root = lk.repo(files)
        names = runsigns.named_why(root)
        self.assertEqual(base.ask('turbo run build --filter c0', root, names=names).returncode, 0)
        self.assertEqual(base.ask('turbo run build --filter side', root, names=names).returncode, 2)

    def test_the_reach_of_a_filter_with_dots_is_bounded_too(self):
        names = ['uses:a\tfa\tb', 'uses:b\tfb\tc', 'uses:c\tfc\t']
        self.assertEqual(runners.reach(['fa'], names), ['fa', 'fb', 'fc'])
        self.assertIsNone(runners.reach(['fa'], names, limit=2))
        self.assertIsNone(runners.reach(['fz'], names))  # (a package whose uses are not known)


class WhatCountsAsUsed(unittest.TestCase):
    def test_peer_and_optional_dependencies_are_uses(self):
        for key in ('peerDependencies', 'optionalDependencies', 'devDependencies'):
            files = dict(
                _deploy_root(),
                **{
                    'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^deploy']}}}),
                    'packages/app/package.json': json.dumps(
                        {'name': 'app', 'scripts': {'build': 'tsc'}, key: {'dep': '*'}}
                    ),
                },
            )
            refused(self, files, ('turbo run build --filter app',))

    def test_a_dependency_written_under_an_alias_is_read_by_its_real_name(self):
        for spec in ('workspace:dep@*', 'npm:dep@1.0.0'):
            files = dict(
                _deploy_root(),
                **{
                    'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^deploy']}}}),
                    'packages/app/package.json': json.dumps(
                        {'name': 'app', 'scripts': {'build': 'tsc'}, 'dependencies': {'friendly': spec}}
                    ),
                },
            )
            refused(self, files, ('turbo run build --filter app',))

    def test_two_packages_of_one_name_are_both_the_package(self):
        files = dict(
            ROOT,
            **{
                'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^deploy']}}}),
                'packages/one/package.json': pkg('twin', build='tsc', deploy='wrangler deploy'),
                'packages/two/package.json': pkg('twin', build='tsc'),
                'packages/user/package.json': pkg('user', ['twin'], build='tsc'),
            },
        )
        refused(self, files, ('turbo run build --filter user',))

    def test_a_package_and_what_it_uses_is_the_filter_with_dots(self):
        files = dict(
            _deploy_root(),
            **{
                'turbo.json': json.dumps({'tasks': {'build': {}}}),
                'packages/clean/package.json': pkg('clean', build='tsc'),
                'packages/shop/package.json': pkg('shop', ['dep'], build='tsc'),
            },
        )
        files['packages/dep/package.json'] = pkg('dep', build='wrangler deploy')
        runs(self, files, ('turbo run build --filter=clean...', 'turbo run build --filter "clean..."'))
        refused(self, files, ('turbo run build --filter=shop...', 'turbo run build --filter=...clean'))


class NoTask(unittest.TestCase):
    def test_nx_commands_that_start_no_task_run_with_an_unread_graph(self):
        root = lk.repo(_deploy_root(**{'nx.json': '{"targetDefaults": 5}'}))
        names = runsigns.named_why(root)
        for cmd in ('nx format:check', 'nx format:write', 'nx list', 'nx list @nx/js', 'nx show project x'):
            self.assertEqual(base.ask(cmd, root, names=names).returncode, 0, cmd)
        self.assertEqual(base.ask('nx build x', root, names=names).returncode, 2)

    def test_an_option_of_deno_that_may_take_a_value_is_read_both_ways(self):
        for cmd in ('deno task --tunnel ship', 'deno task --tunnel x ship', 'deno task --tunnel=1 ship'):
            refused(self, MISE, (cmd,))
        runs(self, MISE, ('deno task --tunnel check',))


class UsedByPath(unittest.TestCase):
    def files(self, spec, key):
        return dict(
            _deploy_root(),
            **{
                'turbo.json': json.dumps({'tasks': {'build': {'dependsOn': ['^deploy']}}}),
                'packages/pathuse/package.json': json.dumps(
                    {'name': 'pathuse', 'scripts': {'build': 'tsc'}, 'dependencies': {key: spec}}
                ),
                'packages/clean/package.json': pkg('clean', build='tsc'),
            },
        )

    def test_a_dependency_written_as_a_path_is_the_package_at_that_path_under_any_key(self):
        for spec in ('file:../dep', 'link:../dep', 'portal:../dep', 'file:../dep/', 'file:../../packages/dep'):
            for key in ('depx', 'dep'):
                refused(self, self.files(spec, key), ('turbo run build --filter pathuse',))

    def test_a_path_to_another_package_or_out_of_the_project_is_no_use_of_the_deploying_one(self):
        runs(self, self.files('file:../clean', 'depx'), ('turbo run build --filter pathuse',))
        runs(self, self.files('file:../../../elsewhere', 'depx'), ('turbo run build --filter pathuse',))

    def test_the_path_is_taken_from_the_folder_of_the_package_that_names_it(self):
        self.assertEqual(
            [
                x
                for x in __import__('freshstart.taskfiles', fromlist=['x']).deps(
                    {'dependencies': {'k': 'file:../dep'}}, 'a/b'
                )
                if x.startswith('path:')
            ],
            ['path:a/dep'],
        )
