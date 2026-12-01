"""The other ways to read a credential file: the code map's search, and the agent guard's routes that name no file.
Each test goes through the entry a person or the loop uses (`factory map find`, the pre-tool hook's `check`)."""

import shutil
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_wizard
from codemap_helpers import Repo

from helpers import repo_with_origin, sh
from sfk import hook

GH = 'ghp_' + 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8'


class MapFind(unittest.TestCase):
    def test_a_line_that_looks_like_a_secret_and_a_line_of_an_env_file_are_listed_without_their_text(self):
        r = Repo()
        r.commit(
            {
                'app/pyproject.toml': '[project]\nname="app"\n',
                'app/settings.py': 'x = 1  # see the secret_santa list\n' + '# pad\n' * 3,
                'app/conf.py': 'TOKEN_NOTE = "%s"  # the secret token\n' % GH + '# pad\n' * 3,
                'app/.env': 'SECRET_NOTE=a plain line about the secret santa\n',
            }
        )
        out = r.run('find', 'secret')[1]
        self.assertIn('text app/settings.py:1 x = 1  # see the secret_santa list', out)  # ordinary text is shown
        self.assertIn('text app/conf.py:1 (withheld: looks like a secret)', out)
        self.assertNotIn(GH, out)
        for ln in out.splitlines():
            if '.env' in ln:
                self.assertIn('(withheld: looks like a secret)', ln)
                self.assertNotIn('plain line', ln)


class Routes(unittest.TestCase):
    """A project whose `.env` is committed: what an agent's command may read of it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = repo_with_origin()
        (cls.root / 'src').mkdir()
        (cls.root / 'src' / 'app.py').write_text('x = 1\n')
        (cls.root / '.env').write_text('API_' + 'KEY=abc123def456ghi789\n')
        sh('git', '-C', str(cls.root), 'add', '-A')
        sh('git', '-C', str(cls.root), 'commit', '-q', '-m', 'env')
        cls.ctx = hook.context(
            {'FACTORY_ROLE': 'builder', 'FACTORY_WORKTREE': str(cls.root), 'FACTORY_ROOT': str(cls.root)}
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.tmp), True)

    def decision(self, cmd):
        return hook.check({'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(self.root)}, self.ctx)

    def test_the_routes_that_name_no_file_are_blocked_and_leaving_the_file_out_lets_them_through(self):
        blocked = (
            'git grep API',
            'git log -p',
            'git log --patch -- .',
            'git show HEAD',
            'git diff HEAD~1',
            'grep -rn key .',
            'grep -R key',
            'rg --hidden key',
            'git show HEAD --stat -p',
            'git log --stat -p',
            'git diff --stat -p',
            'git log -p --all --full-history -- "*.env"',
            'git format-patch --stdout HEAD~1',
            'git whatchanged -p',
            'git reflog -p',
            'git fast-export HEAD',
            'git diff-tree -p --root HEAD',
            'git diff-index -p --cached HEAD',
            'git range-diff HEAD~1 HEAD HEAD',
            'git cat-file --batch-all-objects --batch',
            'git cat-file --batch',
            'git checkout-index -a --prefix=/tmp/x/',
            'find . -type f | xargs cat',
            'find . -type f | xargs grep key',
            'tar c . | tar xO',
            'zip -r out.zip .',
            'git grep API -- . ":!.env"',  # only the exclusion the kit prints is read: at any depth, last
            "grep -rn key . --exclude='*.env'",
            "rg --hidden key -g '!.e*'",
        )
        for cmd in blocked:
            with self.subTest(cmd):
                d = self.decision(cmd)
                self.assertEqual((d['decision'], d['rule']), ('block', 'secret-file'), cmd)
                self.assertIn('.env', d['reason'])
        allowed = (
            "git grep API -- . ':(exclude,glob)**/.env'",
            'git log -p -- src',
            'git log --oneline',
            'git diff --stat HEAD~1',
            'git show HEAD:src/app.py',
            'grep -rn key src',
            'grep -rn key . --exclude=.env',
            "rg --hidden key -g '!.env'",
            'grep key src/app.py',
            'rg key',  # rg skips a dot file unless told not to
            'git whatchanged',
            'git log --stat',
            'git diff-tree --name-only -r HEAD',
            'git cat-file -t HEAD',
            'git cat-file --batch-check',
            'find src -type f | xargs cat',
            'tar c src | tar xO',
            'zip -r out.zip src',
        )
        for cmd in allowed:
            with self.subTest(cmd):
                self.assertEqual(self.decision(cmd)['decision'], 'allow', cmd)

    def test_the_search_tool_is_blocked_on_the_tree_and_not_when_its_glob_leaves_the_file_out(self):
        def grep(**inp):
            return hook.check({'tool_name': 'Grep', 'tool_input': inp, 'cwd': str(self.root)}, self.ctx)['decision']

        self.assertEqual(grep(pattern='key', path=str(self.root)), 'block')
        self.assertEqual(grep(pattern='key'), 'block')
        self.assertEqual(grep(pattern='key', glob='!.env'), 'allow')
        self.assertEqual(grep(pattern='key', glob='*.py'), 'allow')  # an include glob reads what it includes
        self.assertEqual(grep(pattern='key', glob='*.env'), 'block')
        self.assertEqual(grep(pattern='key', path=str(self.root / 'src')), 'allow')


class Credentials(unittest.TestCase):
    """A credentials file that is no dot file, in a folder: plain `rg`, a glob word and `find -exec` reach it too."""

    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.root = repo_with_origin()
        (cls.root / 'cfg').mkdir()
        (cls.root / 'cfg' / 'credentials.json').write_text('{"pass' + 'word": "hunter2hunter2"}\n')
        (cls.root / 'src').mkdir()
        (cls.root / 'src' / 'app.py').write_text('x = 1\n')
        sh('git', '-C', str(cls.root), 'add', '-A')
        sh('git', '-C', str(cls.root), 'commit', '-q', '-m', 'cfg')
        cls.ctx = hook.context(
            {'FACTORY_ROLE': 'builder', 'FACTORY_WORKTREE': str(cls.root), 'FACTORY_ROOT': str(cls.root)}
        )

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(str(cls.tmp), True)

    def decision(self, cmd):
        call = {'tool_name': 'Bash', 'tool_input': {'command': cmd}, 'cwd': str(self.root)}
        return hook.check(call, self.ctx)['decision']

    def test_the_search_tools_the_glob_words_and_find_exec_are_blocked_and_a_folder_without_it_is_not(self):
        for cmd in (
            'rg key',
            'ag key',
            'ack key',
            'cat cfg/cred*',
            'cat cfg/*',
            'grep k cfg/*',
            'find cfg -type f -exec cat {} +',
            'rg key cfg',
            "rg -g '*.json' key",
            "rg key -g '!cred*'",
            "rg --glob '*.json' key",
            'find . -type f | xargs cat',
        ):
            with self.subTest(cmd):
                self.assertEqual(self.decision(cmd), 'block', cmd)
        for cmd in (
            'rg key src',
            'cat src/*',
            'grep k src/*',
            'find src -type f -exec cat {} +',
            "rg key -g '!credentials.json'",
            "rg -g '*.py' key",
            "rg -g '*.py' -g '!*.json' key",
        ):
            with self.subTest(cmd):
                self.assertEqual(self.decision(cmd), 'allow', cmd)


class SetUp(unittest.TestCase):
    setUp = test_wizard.NineQuestions.setUp
    run_ = test_wizard.NineQuestions.run_

    def test_set_up_on_an_existing_project_names_a_tracked_file_with_secrets_and_never_its_value(self):
        self.setUp()
        (self.root / 'config').mkdir()
        (self.root / 'config' / 'prod.env').write_text('GITHUB_TOKEN=%s\n' % GH)
        (self.root / 'notes.txt').write_text('nothing secret here\n')
        sh('git', '-C', str(self.root), 'add', '-A')
        sh('git', '-C', str(self.root), 'commit', '-q', '-m', 'env')
        self.run_(dict(test_wizard.NINE))
        said = [x for x in self.lines if 'look like secrets' in x]
        self.assertTrue(said)
        for line in said:
            self.assertIn('config/prod.env', line)
            self.assertNotIn('notes.txt', line)
            self.assertIn('rotated', line)
        self.assertNotIn(GH, '\n'.join(self.lines))
        self.assertTrue(any('push protection' in x for x in self.lines), self.lines)  # what to switch on, once


if __name__ == '__main__':
    unittest.main()
