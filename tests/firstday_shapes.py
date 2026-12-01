"""The projects of the first-day walk: synthetic, small, and shaped like the real ones that met the kit on day one.

Each builder returns `(files, executable, kept)`: the tracked files (a name and its text), the names that carry the
execute bit, and the names the owner is told to keep (the walk's end finds each still there). Nothing in a shape names a
real project, account or host."""

import json
from textwrap import dedent

REMOVED_KEY = 'poll_minutes'  # a key an older version of the kit wrote and this one does not have


def text(block):
    return dedent(block).lstrip('\n')


def older_install(gone_key=True):
    """(1) A TypeScript project that holds an older install of the kit: its settings are tracked and were written by an
    older version (known keys, one gone), a workflow on a ten-minute timer writes, instruction files and a skill of an
    agent, an env example, a compose file, a workflow that is started by hand and deploys, the project's own tests read
    the old settings file, and its sources have a parameter and a field whose names sound like credentials but hold
    none (they are written out in pieces below, so that the kit's own scan of this repository finds nothing here). With
    `gone_key` false the settings hold no key this version lacks (the walk that must go on past the look uses that one;
    the first is the shape as it was found)."""
    files = {
        'README.md': '# Widgets\n\nA small service that sells widgets.\n',
        'package.json': {
            'name': 'widgets',
            'version': '1.2.0',
            'private': True,
            'scripts': {'test': 'sh tests/check.sh', 'build': 'tsc -p .'},
            'devDependencies': {'typescript': '5.4.5'},
        },
        'tsconfig.json': {'compilerOptions': {'strict': True, 'outDir': 'dist'}, 'include': ['src']},
        'src/index.ts': text(
            """
            import { login } from './auth';
            import { price } from './price';

            export const main = () => login('ann', 'x') && price(3);
            """
        ),
        'src/auth.ts': text(
            """
            export interface Account {
              name: string;
              FIELD: string;
            }

            export function login(user: string, ARG: string): boolean {
              return user.length > 0 && ARG.length > 0;
            }
            """
        ),
        'src/price.ts': 'export const price = (n: number): number => n * 100;\n',
        # the project's own checks read the old settings file, and the first line of each source (so a fault planted at
        # the top of a file is noticed, as a test that ran the file would notice it)
        'tests/check.sh': text(
            """
            #!/bin/sh
            grep -q '"repo"' .factory/config.json || { echo 'the settings name no repository'; exit 1; }
            first() { [ "$(head -1 "$1")" = "$2" ] || { echo "$1 changed"; exit 1; }; }
            first src/price.ts 'export const price = (n: number): number => n * 100;'
            first src/auth.ts 'export interface Account {'
            first src/index.ts "import { login } from './auth';"
            echo 'checks ok'
            """
        ),
        '.factory/config.json': {
            'repo': 'acme/widgets',
            'mode': 'practice',
            'merge_mode': 'job',
            'accounts': {
                'builder': 'bot-build',
                'reviewer': 'bot-review',
                'merger': 'bot-merge',
                'runner': 'the-owner',
            },
            'owners': ['the-owner'],
            REMOVED_KEY: 10,
        },
        '.github/workflows/tick.yml': text(
            """
            name: tick
            on:
              schedule:
                - cron: "*/10 * * * *"
            jobs:
              tick:
                runs-on: ubuntu-latest
                permissions:
                  contents: write
                steps:
                  - uses: actions/checkout@v4
                  - run: python3 scripts/factory.py run --once
                  - run: |
                      git config user.name bot
                      git add -A
                      git commit -m tick || true
                      git push origin main
            """
        ),
        '.github/workflows/deploy.yml': text(
            """
            name: deploy
            on:
              workflow_dispatch:
            jobs:
              deploy:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
                  - run: npm run build
                  - run: ./deploy.sh production
            """
        ),
        'deploy.sh': '#!/bin/sh\necho "deploying $1"\n',
        'AGENTS.md': '# Agents\n\nRun `npm test` before you commit. Never edit `dist/`.\n',
        'CLAUDE.md': '# Claude\n\nSee AGENTS.md. Keep functions small.\n',
        '.agents/skills/x/SKILL.md': text(
            """
            ---
            name: x
            description: the widget price rules
            ---

            Prices are in cents.
            """
        ),
        '.env.example': 'DATABASE_URL=postgres://localhost/widgets\nPORT=3000\n',
        'docker-compose.yml': text(
            """
            services:
              db:
                image: postgres:16
                environment:
                  POSTGRES_DB: widgets
            """
        ),
        '.gitignore': 'node_modules/\ndist/\n.env\n',
    }
    # a field and a parameter named as credentials are named, and hold none: written in pieces, so this file is clean
    files['src/auth.ts'] = files['src/auth.ts'].replace('FIELD', 'pass' + 'word').replace('ARG', 'sec' + 'ret')
    if not gone_key:
        del files['.factory/config.json'][REMOVED_KEY]
    kept = ('src/index.ts', 'src/auth.ts', 'src/price.ts', 'tests/check.sh', 'AGENTS.md', 'CLAUDE.md')
    return files, ('deploy.sh', 'tests/check.sh'), kept


def empty_folder():
    """(5) An empty new folder: no file at all (git is initialised and `origin` is named by the harness)."""
    return {}, (), ()


def clean_small():
    """(4) A clean small existing project: a few sources and tests, one workflow that tests, nothing of any agent."""
    files = {
        'README.md': '# Tally\n\nCounts things.\n',
        'pyproject.toml': '[project]\nname = "tally"\nversion = "0.1.0"\n',
        'tally/__init__.py': 'from .count import count\n',
        'tally/count.py': 'def count(items):\n    return len(list(items))\n',
        'tests/test_count.py': text(
            """
            import unittest

            from tally import count


            class T(unittest.TestCase):
                def test_count(self):
                    self.assertEqual(count([1, 2]), 2)
            """
        ),
        '.github/workflows/test.yml': text(
            """
            name: test
            on:
              pull_request:
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
                  - run: python3 -m unittest
            """
        ),
        'tests/__init__.py': '',
        '.gitignore': '__pycache__/\n',
    }
    return files, (), ('tally/count.py', 'tests/test_count.py')


def half_built():
    """(8) A half-built project handed over: a Python service and a TypeScript front, a ROADMAP.md of twenty tasks (some
    "done" that are not), two instruction files that contradict each other, a timer workflow that merges pull requests,
    and a workflow that tests. (Its open pull requests are opened on the double by `Day.open_pr_as`.)"""
    status = ['done'] * 7 + ['in progress'] * 3 + ['todo'] * 8 + ['blocked'] * 2  # T-04 and T-06 say "done" and are not
    names = [
        'orders can be listed',
        'an order can be created',
        'an order total adds its lines',
        'an order can be cancelled',
        'invoices are numbered',
        'an invoice has a due date',
        'refunds reverse an invoice',
        'the cart shows its lines',
        'the cart adds a line',
        'the cart removes a line',
        'discount codes apply',
        'tax is added by country',
        'stock is checked before an order',
        'the shop sends a receipt',
        'receipts can be resent',
        'an admin can export orders',
        'the export is paged',
        'search by customer name',
        'search by order number',
        'audit log of every change',
    ]
    rows = ['| id | task | status |', '|---|---|---|']
    rows += ['| T-%02d | %s | %s |' % (i + 1, n, st) for i, (n, st) in enumerate(zip(names, status))]
    files = {
        'README.md': '# Shop\n\nOrders, invoices and a cart. Half built.\n',
        'ROADMAP.md': '# Roadmap\n\nWhat we planned, and where it stands.\n\n## Tasks\n\n' + '\n'.join(rows) + '\n',
        'CLAUDE.md': '# Rules\n\n- Always squash merge a pull request.\n- Keep functions small.\n',
        'AGENTS.md': '# Rules\n\n- Never squash merge: keep every commit.\n- Keep functions small.\n',
        'pyproject.toml': '[project]\nname = "shop"\nversion = "0.2.0"\n',
        'shop/__init__.py': 'from .orders import order_total\n',
        'shop/orders.py': text(
            """
            def order_total(lines):
                return sum(price * qty for price, qty in lines)
            """
        ),
        'shop/invoices.py': text(
            """
            def invoice_number(order_id):
                return "INV-%05d" % order_id
            """
        ),
        'tests/__init__.py': '',
        'tests/test_orders.py': text(
            """
            import unittest

            from shop import order_total


            class T(unittest.TestCase):
                def test_total(self):
                    self.assertEqual(order_total([(2, 3), (1, 4)]), 10)
            """
        ),
        'web/package.json': '{"name": "web", "version": "0.1.0", "private": true}\n',
        'web/src/cart.ts': text(
            """
            export type Line = { name: string; price: number; qty: number };

            export function cartTotal(lines: Line[]): number {
              return lines.reduce((sum, l) => sum + l.price * l.qty, 0);
            }
            """
        ),
        'web/src/format.ts': text(
            """
            import { Line } from './cart';

            export function describe(line: Line): string {
              return `${line.qty} x ${line.name}`;
            }
            """
        ),
        '.github/workflows/test.yml': text(
            """
            name: test
            on:
              pull_request:
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
                  - run: python3 -m unittest
            """
        ),
        '.github/workflows/auto-merge.yml': text(
            """
            name: auto-merge
            on:
              schedule:
                - cron: '*/30 * * * *'
            jobs:
              merge:
                runs-on: ubuntu-latest
                steps:
                  - run: gh pr list --state open --json number --jq '.[].number' | xargs -n1 gh pr merge --squash
            """
        ),
        '.gitignore': '__pycache__/\nnode_modules/\n',
    }
    return files, (), ('shop/orders.py', 'tests/test_orders.py', 'web/src/cart.ts')


def half_built_large(scale=20000, ops=400):
    """(9) The half-built project of `half_built` with `scale` tracked files more, in many folders (data files of a few
    hundred bytes), and a `package.json` of the project's root whose scripts include a test and `db:*` commands."""
    files, executable, kept = half_built()
    files['package.json'] = (
        json.dumps(
            {
                'name': 'shop',
                'private': True,
                'scripts': {
                    'test': 'python3 -m unittest discover -s tests -p "test_*.py"',
                    'db:migrate': 'python3 -m shop.migrate',
                    'db:seed': 'python3 -m shop.seed',
                },
            },
            indent=2,
        )
        + '\n'
    )
    for n in range(ops):  # code that talks about deploying: more text for the deploy scan than its budget reads
        files['lib/note_%03d.py' % n] = '# notes on the deploy window of job %d\nWINDOW = %d\n' % (n, n)
    per = 50
    for n in range(scale):
        folder = 'data/part-%03d/set-%03d' % (n // (per * 20), (n // per) % 20 * 10 + n % 10)
        files['%s/record-%05d.json' % (folder, n)] = '{"id": %d, "kind": "sample", "note": "synthetic record %d"}\n' % (
            n,
            n,
        )
    return files, executable, kept


def settings_text(**more):
    return json.dumps(dict({'repo': 'acme/widgets'}, **more), indent=2) + '\n'


def own_way(scale=0):
    """(2) A project with its own way of working and no kit: a package-manager workspace (a pnpm lock file, vitest),
    Python
    parts with tests and only a requirements file, the folder of an AI agent's tool with its own settings (a hook
    command and saved allow rules), git hooks, build specifications at the top, an infrastructure folder that defines a
    build started by a push, three timed workflows (one writes, two only report) and a large folder of documents. With
    `scale` (3) it holds that many more files (the slow walks use tens of thousands)."""
    files = {
        'README.md': '# Atlas\n\nA web app and an API in one repository.\n',
        'package.json': {
            'name': 'atlas',
            'private': True,
            'scripts': {'test': 'sh scripts/test.sh', 'build': 'pnpm -r build'},
            'packageManager': 'pnpm@9.1.0',
            'devDependencies': {'vitest': '1.6.0', 'typescript': '5.4.5'},
        },
        'pnpm-workspace.yaml': "packages:\n  - 'packages/*'\n",
        'pnpm-lock.yaml': text(
            """
            lockfileVersion: '9.0'
            importers:
              .:
                devDependencies:
                  vitest:
                    specifier: 1.6.0
                    version: 1.6.0
            """
        ),
        'vitest.config.ts': "import { defineConfig } from 'vitest/config';\nexport default defineConfig({});\n",
        'packages/web/package.json': {'name': '@atlas/web', 'version': '0.1.0', 'scripts': {'build': 'tsc -p .'}},
        'packages/web/src/index.ts': "import { fmt } from './format';\n\nexport const title = () => fmt('atlas');\n",
        'packages/web/src/format.ts': 'export const fmt = (s: string): string => s.toUpperCase();\n',
        'packages/web/src/index.test.ts': text(
            """
            import { expect, test } from 'vitest';
            import { title } from './index';

            test('title', () => expect(title()).toBe('ATLAS'));
            """
        ),
        'services/api/requirements.txt': 'flask==3.0.3\n',
        'services/api/app.py': "from helpers import clean\n\n\ndef greet(name):\n    return 'hello ' + clean(name)\n",
        'services/api/helpers.py': 'def clean(s):\n    return s.strip()\n',
        'services/api/test_app.py': text(
            """
            import unittest

            from app import greet


            class T(unittest.TestCase):
                def test_greet(self):
                    self.assertEqual(greet(' a '), 'hello a')
            """
        ),
        '.claude/settings.json': {
            'hooks': {
                'PreToolUse': [{'matcher': 'Bash', 'hooks': [{'type': 'command', 'command': './scripts/guard.sh'}]}]
            },
            'permissions': {'allow': ['Bash(pnpm test)', 'Bash(git status)']},
        },
        'CLAUDE.md': '# Atlas\n\nRun `pnpm test`. Do not touch `infra/`.\n',
        'scripts/guard.sh': '#!/bin/sh\nexit 0\n',
        'scripts/test.sh': '#!/bin/sh\nvitest run && python3 -m unittest discover -s services/api\n',
        'scripts/index-docs.sh': '#!/bin/sh\nls docs > docs/INDEX.txt\n',
        '.husky/pre-commit': '#!/bin/sh\npnpm test\n',
        '.githooks/pre-push': '#!/bin/sh\nexit 0\n',
        'cloudbuild.yaml': "steps:\n  - name: node\n    entrypoint: pnpm\n    args: ['test']\n",
        'buildspec.yml': 'version: 0.2\nphases:\n  build:\n    commands:\n      - pnpm test\n',
        'Dockerfile': 'FROM node:22\nWORKDIR /app\nCOPY . .\nRUN corepack enable && pnpm install\n',
        'Makefile': 'test:\n\tpnpm test\n',
        'infra/main.tf': text(
            """
            resource "aws_codebuild_project" "atlas" {
              name         = "atlas-build"
              service_role = "arn:aws:iam::000000000000:role/build"
              artifacts { type = "NO_ARTIFACTS" }
              environment {
                compute_type = "BUILD_GENERAL1_SMALL"
                image        = "aws/codebuild/standard:7.0"
                type         = "LINUX_CONTAINER"
              }
              source { type = "GITHUB" location = "https://github.com/acme/atlas.git" }
            }

            resource "aws_codebuild_webhook" "atlas" {
              project_name = aws_codebuild_project.atlas.name
              filter_group { filter { type = "EVENT" pattern = "PUSH" } }
            }
            """
        ),
        '.github/workflows/nightly-report.yml': text(
            """
            name: nightly report
            on:
              schedule:
                - cron: "0 3 * * *"
            permissions:
              contents: read
            jobs:
              report:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
                  - run: git log --since=1.day --oneline
            """
        ),
        '.github/workflows/weekly-audit.yml': text(
            """
            name: weekly audit
            on:
              schedule:
                - cron: "0 4 * * 1"
            permissions:
              contents: read
            jobs:
              audit:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@v4
                  - run: pnpm audit || true
            """
        ),
        '.github/workflows/sync-docs.yml': text(
            """
            name: sync docs
            on:
              schedule:
                - cron: "0 5 * * *"
            jobs:
              sync:
                runs-on: ubuntu-latest
                permissions:
                  contents: write
                steps:
                  - uses: actions/checkout@v4
                  - run: |
                      ./scripts/index-docs.sh
                      git add -A
                      git commit -m "docs index" || true
                      git push origin main
            """
        ),
    }
    for n in range(300):  # a large folder of documents
        files['docs/notes/n%03d.md' % n] = '# Note %d\n\n%s\n' % (n, 'Text of the note. ' * 40)
    for n in range(scale):  # at scale: tens of thousands of small files, in many folders
        files['fixtures/set%03d/f%05d.json' % (n % 500, n)] = '{"n": %d}\n' % n
    executable = (
        'scripts/guard.sh',
        'scripts/test.sh',
        'scripts/index-docs.sh',
        '.husky/pre-commit',
        '.githooks/pre-push',
    )
    kept = (
        'packages/web/src/index.ts',
        'packages/web/src/format.ts',
        'services/api/app.py',
        'services/api/helpers.py',
        'services/api/test_app.py',
        'infra/main.tf',
        'Dockerfile',
        'docs/notes/n000.md',
    )
    return files, executable, kept


def a_live_git_hook():
    """A git hook that is live in the project's own git folder (not tracked): the file name, its text."""
    return '.git/hooks/post-merge', '#!/bin/sh\necho merged >> .git/merge-log\n'
