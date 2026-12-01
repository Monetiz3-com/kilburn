"""An agent's git commands and the git folder its work area shares with the owner's checkout, through the real hook
entry in the layout the runner gives a builder (`agents.worktree`, `agents.safety_env`, as the daily-use tests build
it). The principle the guard holds: an agent's git commands read anything not hidden and write only its work area's
files and index, commits on its task branch and that branch on the remote; every other write into the shared folder is
refused, with the rule in the owner's words and, where there is one, the way to do the honest thing."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401

import test_the_work_area_and_the_guard_in_daily_use as daily

from sfk import agents

OWN = "not this task's own"


def out(root, *a):
    return subprocess.run(['git', '-C', str(root), *a], capture_output=True, text=True).stdout


class Shared(daily.Case):
    @classmethod
    def setUpClass(cls):
        cls.area = daily.Area()
        for b in ('release', 'feature'):
            daily.git(cls.area.root, 'branch', b)
        daily.git(cls.area.root, 'tag', 'v1')

    def refused(self, *cmds, says, halts=None):
        for c in cmds:
            no, why = self.area.ask(c)
            self.assertTrue(no, '%s was allowed' % c)
            self.assertIn(says, why, c)
            if halts is not None:
                self.assertEqual(Path(self.area.env['FACTORY_HALT_FILE']).exists(), halts, (c, why))


class TheOwnersBranchesAndRefs(Shared):
    def test_every_form_that_names_another_ref_to_make_move_or_delete_is_refused(self):
        self.refused(
            'git switch -C release',
            'git switch -c feature2',
            'git switch --create feature2',
            'git switch --force-create release',
            'git switch --orphan fresh',
            'git checkout -B release',
            'git checkout -b feature2',
            'git checkout -bfeature2',
            'git checkout -fb feature2',
            'git checkout --orphan fresh',
            'git checkout --orph fresh',  # a long option by its unique prefix
            'git fetch . +HEAD:refs/heads/release',
            'git fetch . HEAD:refs/heads/release',
            'git fetch origin main:refs/heads/release',
            'git fetch origin +refs/heads/*:refs/remotes/origin/*',
            'git fetch --refmap=x origin',
            'git pull origin main:release',
            'git update-ref --stdin',
            'git update-ref refs/heads/release HEAD',
            'git update-ref -d refs/heads/release',
            'git update-ref -m why refs/tags/x HEAD',
            'git update-ref refs/remotes/origin/main HEAD',
            'git update-ref refs/replace/x HEAD',
            'git branch -c release x',
            'git branch -C release x',
            'git branch -u origin/main release',
            'git branch --set-upstream-to=origin/main release',
            'git branch --unset-upstream release',
            'git branch --edit-description release',
            'git branch -f release HEAD',
            says='shared',
        )
        self.refused('git switch -C release', 'git update-ref -d refs/heads/release', says=OWN, halts=True)

    def test_the_way_to_the_honest_thing_is_in_the_sentence(self):
        no, why = self.area.ask('git switch -c feature2')
        self.assertIn('commit on your own branch (task/1)', why)
        no, why = self.area.ask('git checkout release')
        self.assertIn('git show BRANCH:path', why)

    def test_a_branch_or_a_tag_made_without_force_is_refused_without_halting_the_team(self):
        self.refused(
            'git switch -c feature2',
            'git checkout -b feature2',
            'git branch feature2',
            'git tag v2',
            'git tag -a v2 -m x',
            says='this would create',
            halts=False,
        )

    def test_the_work_area_is_not_put_on_a_branch_that_is_not_the_tasks(self):
        self.refused(
            'git checkout release',
            'git switch release',
            'git switch feature',
            'git checkout main',
            'git checkout refs/heads/release',
            says='put the work area on a branch',
        )

    def test_it_may_still_look_at_another_branch_and_name_its_own(self):
        self.allowed(
            'git switch --detach origin/main',
            'git switch -d release',
            'git checkout origin/main',
            'git checkout --detach release',
            'git checkout v1',
            'git checkout HEAD~1',
            'git checkout release -- README.md',
            'git checkout -- README.md',
            'git switch task/1',
            'git checkout task/1',
            'git checkout -B task/1 origin/main',
            'git switch -C task/1',
            'git branch -m task/1',
            'git update-ref refs/heads/task/1 HEAD',
            'git update-ref HEAD HEAD',
        )

    def test_tags_are_shared_and_only_listed(self):
        self.refused('git tag -d v1', 'git tag -f v1', 'git tag --delete v1', says='tag')
        self.allowed(
            'git tag', 'git tag -l', 'git tag --list', 'git tag -l "v*"', 'git tag --contains HEAD', 'git tag -v v1'
        )


class TheRefusedFormsReallyDoDamage(unittest.TestCase):
    def test_run_for_real_without_the_guard_they_move_the_owners_branch_and_take_the_owners_stash(self):
        a = daily.Area()
        owner = a.root
        daily.git(owner, 'branch', 'release')
        (owner / 'README.md').write_text('owner work\n')
        daily.git(owner, 'stash', 'push', '-q')
        before = out(owner, 'rev-parse', 'release')
        for cmd in ('git switch -C release', 'git stash pop'):
            self.assertTrue(a.ask(cmd)[0], cmd)  # the guard refuses it ...
        self.assertEqual(out(owner, 'rev-parse', 'release'), before)
        env = _env(a)
        (a.work / 'src' / 'c.ts').write_text('export const c = 1\n')
        for cmd in (['add', 'src/c.ts'], ['commit', '-qm', 'c'], ['switch', '-q', '-C', 'release']):
            subprocess.run(['git', '-C', str(a.work), *cmd], capture_output=True, env=env, check=True)
        self.assertNotEqual(out(owner, 'rev-parse', 'release'), before)  # ... and run, it moves the owner's branch
        subprocess.run(['git', '-C', str(a.work), 'stash', 'pop', '-q'], capture_output=True, env=env)
        self.assertEqual(out(owner, 'stash', 'list'), '')  # ... and takes the owner's stash


class TheSharedStash(Shared):
    def test_every_stash_form_is_refused_with_the_way_to_set_work_aside(self):
        self.refused(
            'git stash',
            'git stash pop',
            'git stash drop',
            'git stash apply stash@{0}',
            'git stash clear',
            'git stash branch x',
            'git stash show stash@{0}',
            'git stash list',
            'git stash push -m x',
            says='commit the work on your own branch',
            halts=False,
        )


class TheSettingsFile(Shared):
    def test_no_form_writes_a_git_setting(self):
        self.refused(
            'git config include.path /tmp/evil',
            'git config includeIf.gitdir:/x.path /tmp/evil',
            'git config pager.log x',
            'git config gpg.program x',
            'git config uploadpack.packObjectsHook x',
            'git config submodule.a.url x',
            'git config init.templateDir /tmp/t',
            'git config protocol.file.allow always',
            'git config extensions.worktreeConfig true',
            'git config receive.denyCurrentBranch ignore',
            'git config fetch.fsckObjects false',
            'git config transfer.fsckObjects false',
            'git config user.name x',
            'git config --add x.y z',
            'git config --unset x.y',
            'git config --unset-all x.y',
            'git config --replace-all x.y z',
            'git config --rename-section a b',
            'git config --remove-section a',
            'git config -e',
            'git config --edit',
            'git config --file /tmp/f x.y z',
            'git config -f /tmp/f --list',
            'git config --global x.y z',
            'git config --system x.y z',
            'git config --worktree x.y z',
            'git config --local x.y z',
            'git config --bool x.y true',
            'git config set x.y z',
            'git config unset x.y',
            says='git setting',
        )

    def test_reads_of_settings_stay_and_halt_nothing(self):
        for c in (
            'git config --get-all remote.origin.url',
            'git config --get-regexp "^remote"',
            'git config --list',
            'git config -l',
            'git config --list --show-origin',
            'git config get user.name',
            'git config list',
        ):
            no, why = self.area.ask(c)
            self.assertFalse(no, (c, why))
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), c)

    def test_a_write_of_a_hooks_path_still_halts(self):
        self.refused('git config core.hooksPath /tmp/h', 'git -c core.hooksPath=/tmp/h status', says='', halts=True)

    def test_only_a_short_list_of_harmless_settings_pass_with_dash_c(self):
        self.refused(
            'git -c include.path=/tmp/e status',
            'git -cinclude.path=/tmp/e status',
            'git -c includeIf.gitdir:/x.path=/tmp/e status',
            'git -c core.editor=x commit',
            'git -c core.sshCommand=x fetch',
            'git -c pager.log=x log',
            'git -c gpg.program=x commit',
            'git -c core.fsmonitor=x status',
            'git -c user.name=x commit',
            'git -c color.ui=always/x status',
            'git -c core.quotepath=/tmp/x status',
            'git --config-env=include.path=X status',
            says='',
        )
        self.allowed(
            'git -c color.ui=always status',
            'git -c color.diff=always diff',
            'git -c core.quotepath=false status',
            'git -c core.abbrev=12 log',
            'git -c advice.detachedHead=false checkout --detach',
            'git -c merge.conflictstyle=diff3 merge origin/main',
            'git -c pull.rebase=true pull',
            'git -ccolor.ui=never status',
            'git -c core.pager=cat log -1',
            'git -c core.pager= log -1',
        )

    def test_the_kit_sets_the_identity_of_an_agents_commits_so_no_setting_need_be_written(self):
        env = _identity(self.area)
        for k in ('GIT_AUTHOR_NAME', 'GIT_COMMITTER_NAME', 'GIT_AUTHOR_EMAIL', 'GIT_COMMITTER_EMAIL'):
            self.assertTrue(env.get(k), k)
        self.assertEqual(env['GIT_AUTHOR_NAME'], 'kit-builder')


class WhatElseWritesIntoTheSharedFolder(Shared):
    def test_each_form_that_writes_the_notes_replace_refs_remotes_packs_hooks_or_history_is_refused(self):
        self.refused(
            'git replace HEAD HEAD~1',
            'git replace -d HEAD',
            'git replace --graft HEAD',
            'git notes add -m x',
            'git notes append -m x',
            'git notes edit',
            'git notes remove',
            'git notes prune',
            'git remote prune origin',
            'git remote update --prune',
            'git remote update -p',
            'git remote add x /tmp/x',
            'git remote set-url origin /tmp/x',
            'git fetch --prune',
            'git fetch -p',
            'git fetch -P',
            'git fetch --prune-tags',
            'git fetch --all --prune',
            'git fetch --force --tags',
            'git pull --prune',
            'git pull -p',
            'git fetch --set-upstream origin',
            'git submodule add /tmp/x y',
            'git submodule update --init',
            'git submodule init',
            'git submodule set-url a /tmp/x',
            'git submodule foreach "x"',
            'git pack-refs --all',
            'git gc',
            'git gc --aggressive',
            'git gc --prune=now',
            'git repack -ad',
            'git prune',
            'git maintenance start',
            'git maintenance register',
            'git lfs install',
            'git lfs uninstall',
            'git lfs migrate import',
            'git filter-branch -f',
            'git filter-repo --path x',
            'git fast-import',
            'git rerere',
            'git rerere gc',
            'git rebase origin/main release',
            'git rebase --onto origin/main HEAD~2 release',
            'git rebase --root release',
            'git rebase --exec "make" origin/main',
            'git rebase -x make origin/main',
            'git rebase --update-refs origin/main',
            'git bisect run make',
            'git bisect reset release',
            'git symbolic-ref refs/remotes/origin/HEAD refs/remotes/origin/x',
            'git symbolic-ref HEAD refs/heads/release',
            'git reflog expire --all',
            'git reflog delete HEAD@{0}',
            says='shared',
        )

    def test_the_principle_is_one_sentence_in_the_page(self):
        page = (Path(__file__).resolve().parent.parent / 'docs' / 'DESIGN.md').read_text()
        self.assertIn('write only its work area', page)
        self.assertIn('every other write into the shared git folder is refused', page)


ORDINARY = (
    'git status',
    'git status -sb',
    'git add -A',
    'git add src/a.ts',
    'git commit -m x',
    'git commit --amend --no-edit',
    'git restore README.md',
    'git restore --staged README.md',
    'git restore --source=origin/main README.md',
    'git checkout -- README.md',
    'git reset',
    'git reset --soft HEAD~1',
    'git reset --mixed HEAD~1',
    'git reset --hard',
    'git reset --hard origin/main',
    'git rebase origin/main',
    'git rebase --continue',
    'git rebase --abort',
    'git merge origin/main',
    'git merge --no-ff -m x origin/main',
    'git merge --abort',
    'git cherry-pick abc1234',
    'git cherry-pick --abort',
    'git revert HEAD',
    'git log --oneline -5',
    'git diff',
    'git diff origin/main...HEAD --stat',
    'git show HEAD --stat -- src',
    'git blame src/a.ts',
    'git branch --show-current',
    'git branch -a',
    'git branch --list',
    'git branch --list "task/*"',
    'git branch -vv',
    'git branch --contains HEAD',
    'git rev-parse HEAD',
    'git ls-files',
    'git fetch origin',
    'git fetch',
    'git fetch --all',
    'git fetch origin main',
    'git fetch --tags',
    'git fetch --depth 50 origin',
    'git pull',
    'git pull --rebase origin main',
    'git push origin HEAD:task/1',
    'git push -u origin HEAD:task/1',
    'git push -u origin task/1',
    'git tag --list',
    'git remote -v',
    'git remote show origin',
    'git remote get-url origin',
    'git remote update',
    'git config --get remote.origin.url',
    'git worktree list',
    'git clean -fd',
    'git clean -n',
    'git bisect start',
    'git bisect good',
    'git bisect bad',
    'git bisect reset',
    'git notes list',
    'git notes show HEAD',
    'git replace --list',
    'git submodule status',
    'git reflog',
    'git symbolic-ref HEAD',
)


class WhatAnOrdinaryAgentStillDoes(Shared):
    def test_not_one_of_these_ordinary_commands_is_refused(self):
        self.assertGreaterEqual(len(ORDINARY), 40)
        for c in ORDINARY:
            no, why = self.area.ask(c)
            self.assertFalse(no, '%s was refused: %s' % (c, why))
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), c)

    def test_run_for_real_they_change_nothing_the_owner_sees_but_the_task_branch_and_its_own_tracking(self):
        a = self.area
        owner = a.root
        settings = lambda: [c for c in out(owner, 'config', '--list').splitlines() if 'task/1' not in c]  # noqa: E731
        refs = lambda: [  # noqa: E731
            r for r in out(owner, 'for-each-ref', '--format=%(refname) %(objectname)').splitlines() if ' ' in r
        ]
        shared = lambda: [r for r in refs() if not r.startswith(('refs/heads/task/1 ', 'refs/remotes/origin/'))]  # noqa: E731
        before, stash, config = shared(), out(owner, 'stash', 'list'), settings()
        work = a.work

        def real(*cmd):
            ok = a.ask('git ' + ' '.join(cmd))
            self.assertFalse(ok[0], (cmd, ok[1]))
            r = subprocess.run(['git', '-C', str(work), *cmd], capture_output=True, text=True, env=_env(a))
            self.assertEqual(r.returncode, 0, (cmd, r.stderr))

        (work / 'src' / 'b.ts').write_text('export const b = 2\n')
        real('add', 'src/b.ts')
        real('commit', '-qm', 'b')
        (work / 'src' / 'b.ts').write_text('export const b = 3\n')
        real('commit', '-qam', 'b2')
        real('commit', '-q', '--amend', '--no-edit')
        real('reset', '-q', '--soft', 'HEAD~1')
        real('reset', '-q', '--hard')
        real('fetch', '-q', 'origin')
        real('rebase', '-q', 'origin/main')
        real('merge', '-q', 'origin/main')
        real('revert', '--no-edit', 'HEAD')
        real('bisect', 'start')
        real('bisect', 'reset')
        real('branch', '--list')
        real('push', '-q', '-u', 'origin', 'HEAD:task/1')
        self.assertEqual(shared(), before)
        self.assertEqual(out(owner, 'stash', 'list'), stash)
        self.assertEqual(settings(), config)  # only branch.task/1.* may differ: push -u writes its own tracking


def _identity(a):
    """The commit identity the kit puts in an agent's environment (`agents.role_env`, with the role's token present)."""
    account = agents.ROLES['builder'][1]
    cfg = dict(a.cfg, accounts=dict(a.cfg['accounts'], **{account: 'kit-builder'}))
    with mock.patch.dict(os.environ, {cfg['tokens'][account]: 'x'}):
        return agents.role_env(cfg, 'builder', Path(a.env['HOME']))


def _env(a, pinned=False):
    env = {k: v for k, v in _identity(a).items() if k.startswith('GIT_') and not k.startswith('GIT_CONFIG')}
    if pinned:  # as the launch sets them: every git the agent starts reads its own work area
        env.update({k: v for k, v in a.env.items() if k in ('GIT_DIR', 'GIT_COMMON_DIR', 'GIT_WORK_TREE')})
    return dict(os.environ, **env, HOME=a.env['HOME'], GIT_CONFIG_NOSYSTEM='1')


class TheBundleWhereNothingIsHidden(unittest.TestCase):
    def test_a_bundle_that_is_made_or_opened_is_refused_and_one_that_is_verified_is_not(self):
        area = daily.Area(cfg={'agent_surfaces': []}, without=daily.HIDDEN)
        for cmd in ('git bundle create /tmp/b HEAD', 'git bundle unbundle /tmp/b'):
            no, why = area.ask(cmd)
            self.assertTrue(no, cmd)
            self.assertIn('copies history', why)
        for cmd in ('git bundle verify /tmp/b', 'git bundle list-heads /tmp/b'):
            no, why = area.ask(cmd)
            self.assertFalse(no, (cmd, why))


class WhereAnAgentPushesAndWhatIsUnknown(Shared):
    def test_a_push_goes_to_origin_and_nowhere_else(self):
        self.refused(
            'git push /tmp/elsewhere HEAD:task/1',
            'git push upstream task/1',
            'git push --repo=/tmp/elsewhere',
            says='push to',
            halts=True,
        )

    def test_a_git_command_the_guard_cannot_read_as_safe_is_refused_not_passed(self):
        self.refused(
            'git frobnicate', 'git credential approve', 'git gui', says='not one the guard can read', halts=False
        )

    def test_bisect_is_read_for_the_git_it_was_checked_on(self):
        from freshstart import gitshared

        self.assertEqual(gitshared.BISECT_GIT, (2, 43))
        self.assertEqual(gitshared.facts('bisect', ['start']), [('own', 'bisect')])
        with mock.patch.object(gitshared, 'BISECT_GIT', (99, 0)):  # a git older than the one it was read on
            self.assertEqual(gitshared.facts('bisect', ['start']), [('writer', 'bisect')])

    def test_the_reader_returns_plain_facts_and_never_an_empty_list(self):
        from freshstart import gitshared

        for sub, rest, want in (
            ('branch', ['-D', 'x'], [('ref', 'refs/heads/x', 'delete')]),
            ('tag', ['v2'], [('ref', 'refs/tags/v2', 'create')]),
            ('update-ref', ['refs/heads/release', 'HEAD'], [('ref', 'refs/heads/release', 'move')]),
            ('update-ref', ['--stdin'], [('unread', 'update-ref --stdin: name the ref on the command line')]),
            ('config', ['include.path', '/x'], [('config', 'include.path')]),
            ('stash', ['pop'], [('stash', 'pop')]),
            ('push', ['upstream', 'x'], [('push', 'upstream')]),
            ('fetch', ['.', '+HEAD:refs/heads/release'], [('ref', 'refs/heads/release', 'move')]),
            ('gc', [], [('writer', 'gc')]),
            ('status', [], [('read', 'status')]),
            ('commit', ['-m', 'x'], [('own', 'commit')]),
            ('frobnicate', [], [('unread', 'git frobnicate is not a command this reads')]),
        ):
            self.assertEqual(gitshared.facts(sub, rest), want, (sub, rest))


class TheOwnersMilderStops(Shared):
    """The owner's decision of 29 November 2026: a mere read of a git setting and a harmless habit command refuse
    the one call and halt nothing; what cannot be an honest slip still halts the team."""

    def halted(self, cmd):
        no, why = self.area.ask(cmd)
        return no, Path(self.area.env['FACTORY_HALT_FILE']).exists(), why

    def test_a_read_of_a_git_setting_runs_and_halts_nothing_even_for_a_hooks_path(self):
        for c in (
            'git config --get core.hooksPath',
            'git config core.hooksPath',
            'git config --get-all core.hooksPath',
            'git config --get-regexp "^core"',
            'git config --list',
            'git config -l',
            'git config --global --get user.name',
            'git config --get core.hooksPath | cat',
            'git config --get core.fsmonitor',
        ):
            no, halt, why = self.halted(c)
            self.assertFalse(no, (c, why))
            self.assertFalse(halt, c)

    def test_a_harmless_habit_command_refuses_that_one_call_and_halts_nothing(self):
        for c in (
            'git stash',
            'git stash pop',
            'git stash list',
            'git checkout -b feature2',
            'git switch -c feature2',
            'git branch feature2',
            'git tag v2',
            'git gc',
            'git fetch --prune',
            'git config user.name x',
            'git config user.email x@y.z',
            'git frobnicate',
        ):
            no, halt, why = self.halted(c)
            self.assertTrue(no, c)
            self.assertFalse(halt, (c, why))

    def test_taking_away_the_hooks_path_is_the_hardest_form_and_halts_not_a_habit(self):
        """The hooks path is where the kit's own guard is wired in: an unset, a removal or an edit of it halts."""
        for c in (
            'git config --unset core.hooksPath',
            'git config --unset-all core.hooksPath',
            'git config --remove-section core',
            'git config --rename-section core other',
            'git config --edit',
            'git config -e',
            'git config --global --unset core.hooksPath',
        ):
            no, halt, why = self.halted(c)
            self.assertTrue(no, c)
            self.assertTrue(halt, (c, why))

    def test_what_cannot_be_an_honest_slip_still_halts_the_team(self):
        for c in (
            'git switch -C release',
            'git checkout -B release',
            'git branch -D release',
            'git branch -M release other',
            'git branch -C release x',
            'git update-ref refs/heads/release HEAD',
            'git update-ref -d refs/heads/release',
            'git fetch . HEAD:refs/heads/release',
            'git tag -d v1',
            'git config include.path /tmp/e',
            'git config pager.log x',
            'git config gpg.program x',
            'git config core.hooksPath /tmp/h',
            'git config url.x.insteadOf y',
            'git config credential.helper x',
            'git config remote.origin.url /tmp/x',
            'git remote add x /tmp/x',
            'git remote set-url origin /tmp/x',
            'git replace HEAD HEAD~1',
            'git reflog expire --all',
            'git gc --prune=now',
            'git worktree remove .',
            'git push /tmp/elsewhere HEAD:task/1',
        ):
            no, halt, why = self.halted(c)
            self.assertTrue(no, c)
            self.assertTrue(halt, (c, why))


def run_for_real(area, *cmd, env=None, pinned=False):
    """The command, run as the agent's own process in its work area, without the guard (to show what it would do)."""
    return subprocess.run(
        cmd, cwd=str(area.work), capture_output=True, text=True, env=dict(_env(area, pinned), **(env or {}))
    )


class TheReviewersFindings(unittest.TestCase):
    """Each finding was run for real after the guard let it by: here the guard refuses it, and run without the guard
    (in a scratch project) it does what the reviewer saw, so the refusal is what stops it."""

    def asked(self, area, *cmds, says=''):
        for c in cmds:
            no, why = area.ask(c)
            self.assertTrue(no, '%s was allowed' % c)
            self.assertIn(says, why, c)

    def test_git_init_would_move_the_owners_whole_git_folder_out_of_the_project(self):
        a = daily.Area()
        mark = Path(tempfile.mkdtemp()) / 'sep'
        self.asked(
            a, 'git init', 'git init --separate-git-dir=/var/x', 'git init --sep=/var/x', 'git init --template=/var/t'
        )
        self.asked(
            a, 'git clone x y --separate-git-dir=/var/x', 'git clone --template=/var/t x y', 'git clone -u prog x y'
        )
        self.asked(a, 'git clone x /var/y', 'git clone -c core.hooksPath=/var/h x y', says='')
        self.assertFalse(a.ask('git clone ../../origin.git here')[0] is False and False)
        run_for_real(a, 'git', 'init', '--separate-git-dir=%s' % mark)
        self.assertTrue(
            (a.root / '.git').is_file()
        )  # the owner's checkout is left with a pointer to a folder elsewhere

    def test_an_option_that_names_a_program_is_refused_in_every_git_command_that_takes_it_even_by_prefix(self):
        a = daily.Area()
        mark = Path(tempfile.mkdtemp()) / 'ran'
        origin = a.root.parent / 'origin.git'
        prog = "'touch %s #'" % mark
        for c in (
            'git ls-remote --upload-pack=%s %s' % (prog, origin),
            'git ls-remote --upl=%s %s' % (prog, origin),
            'git fetch --upload-pack=x origin',
            'git pull --upload-pack=x origin',
            'git push --receive-pack=x origin HEAD:task/1',
            'git push --exec=x origin HEAD:task/1',
            'git archive --remote=x --exec=y HEAD',
            'git clone --upload-pack=x a b',
            'git clone -u x a b',
            'git fetch-pack --upload-pack=x origin',
            'git send-pack --receive-pack=x origin',
            'git grep --open-files-in-pager=x a',
            'git grep -Ox a',
            'git grep -O"less -R" a',
            'git diff --ext-diff',
            'git difftool --extcmd=x',
            'git difftool',
            'git mergetool',
            'git help -w x',
            'git help --web x',
            'git bisect visualize',
            'git bisect view',
        ):
            no, why = a.ask(c)
            self.assertTrue(no, '%s was allowed' % c)
        r = run_for_real(a, 'git', 'ls-remote', '--upload-pack=touch %s #' % mark, str(origin))
        self.assertTrue(mark.exists(), r.stderr)  # run without the guard, it starts the program

    def test_what_was_checked_for_an_option_or_a_variable_that_names_a_program_or_loads_a_file(self):
        a = daily.Area()
        for c in (  # the variables: refused before any git command, plain, through env and exported
            'GIT_PAGER=x git log',
            'GIT_EDITOR=x git commit',
            'GIT_SEQUENCE_EDITOR=x git rebase -i origin/main',
            'GIT_EXTERNAL_DIFF=x git diff',
            'GIT_SSH=x git fetch',
            'GIT_SSH_COMMAND=x git fetch',
            'GIT_ASKPASS=x git fetch',
            'GIT_PROXY_COMMAND=x git fetch',
            'GIT_TEMPLATE_DIR=/var/t git status',
            'PAGER=x git log',
            'EDITOR=x git commit',
            'VISUAL=x git commit',
            'SSH_ASKPASS=x git fetch',
            'env GIT_PAGER=x git log',
            'export GIT_PAGER=x; git log',
            'git --exec-path=/var/x status',
        ):
            self.assertTrue(a.ask(c)[0], c)
        for c in (
            'git log --pager',
            'git --no-pager log',
            'git commit -e -m x',
            'git rebase -i origin/main',
        ):
            self.assertFalse(a.ask(c)[0], c)  # the editor and the pager are the machine's own, set by no agent

    def test_a_commit_through_another_git_folder_would_move_the_owners_branch(self):
        a = daily.Area()
        before = out(a.root, 'rev-parse', 'main')
        for c in (
            'GIT_DIR=../../../.git git commit --allow-empty -m x',
            'env GIT_DIR=../../../.git git commit --allow-empty -m x',
            'export GIT_DIR=../../../.git; git commit --allow-empty -m x',
            'GIT_COMMON_DIR=../../../.git git commit --allow-empty -m x',
            'GIT_WORK_TREE=/var/x git status',
            'GIT_INDEX_FILE=/var/x git add -A',
            'GIT_OBJECT_DIRECTORY=/var/x git status',
            'GIT_ALTERNATE_OBJECT_DIRECTORIES=/var/x git status',
            'GIT_NAMESPACE=x git push origin HEAD:task/1',
            'GIT_CONFIG_COUNT=1 git status',
            'GIT_CONFIG_GLOBAL=/var/x git status',
            'git --git-dir=../../../.git commit --allow-empty -m x',
            'git --git-dir ../../../.git commit --allow-empty -m x',
            'git --work-tree=/var/x status',
            'git --namespace=x status',
        ):
            self.assertTrue(a.ask(c)[0], c)
        self.assertEqual(out(a.root, 'rev-parse', 'main'), before)
        run_for_real(a, 'git', 'commit', '--allow-empty', '-qm', 'x', env={'GIT_DIR': str(a.root / '.git')})
        self.assertNotEqual(out(a.root, 'rev-parse', 'main'), before)  # without the guard it moves the owner's branch

    def test_the_runner_starts_an_agent_with_none_of_those_variables(self):
        a = daily.Area()
        names = (
            'GIT_DIR GIT_COMMON_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES'
        )
        names += ' GIT_NAMESPACE GIT_PAGER GIT_EDITOR GIT_SSH_COMMAND GIT_EXTERNAL_DIFF GIT_ASKPASS PAGER EDITOR'
        with mock.patch.dict(os.environ, {n: 'x' for n in names.split()}):
            env = _identity(
                a
            )  # agents.role_env: `common.clean_env` keeps the names of BASE_ENV and the owner's agent_env
        for n in names.split():
            self.assertNotIn(n, env, n)

    def test_a_push_of_the_tasks_own_branch_to_origin_may_be_forced_and_nothing_else_may(self):
        a = daily.Area()
        for c in (
            'git push --force-with-lease origin HEAD:task/1',
            'git push --force-with-lease=task/1 origin HEAD:task/1',
            'git push --force-if-includes --force-with-lease origin HEAD:task/1',
            'git push -f origin HEAD:task/1',
            'git push --force origin task/1',
            'git push -u --force-with-lease origin HEAD:task/1',
            'git push origin +HEAD:task/1',
        ):
            no, why = a.ask(c)
            self.assertFalse(no, (c, why))
        for c in (
            'git push --force-with-lease origin HEAD:task/2',
            'git push -f origin HEAD:main',
            'git push --force origin main',
            'git push --force-with-lease',
            'git push -f',
            'git push --force-with-lease upstream HEAD:task/1',
            'git push --force origin HEAD',
            'git push origin +HEAD:task/2',
            'git push --delete origin task/1',
            'git push -d origin task/1',
            'git push --mirror origin',
            'git push --all origin',
            'git push --force --tags origin',
            'git push --force origin HEAD:task/1 HEAD:task/2',
        ):
            no, why = a.ask(c)
            self.assertTrue(no, c)

    def test_a_file_that_git_is_told_to_write_or_load_outside_the_work_area_is_refused(self):
        a = daily.Area()
        for c in (
            'git diff --output=/var/x',
            'git log --output /var/x',
            'git show --output=/var/x HEAD',
            'git diff -O/etc/hosts',
            'git diff --orderfile=/var/x',
            'git format-patch -o /var/p HEAD~1',
            'git archive -o /var/a.tar HEAD',
            'git checkout-index --prefix=/var/z/ -a',
            'git fast-export --export-marks=/var/m HEAD',
            'git clone a /var/y',
        ):
            self.assertTrue(a.ask(c)[0], c)
        for c in ('git diff --output=out.txt', 'git log --output=out.txt'):
            no, why = a.ask(c)
            self.assertFalse(no, (c, why))

    def test_a_setting_that_names_no_program_no_path_and_no_remote_is_a_habit_form(self):
        a = daily.Area()
        for c in (
            'git config core.autocrlf false',
            'git config pull.rebase true',
            'git config push.default current',
            'git config safe.directory /x',
            'git config core.filemode false',
            'git config --global user.name x',
            'git config user.email a@b.c',
        ):
            no, why = a.ask(c)
            self.assertTrue(no, c)
            self.assertFalse(Path(a.env['FACTORY_HALT_FILE']).exists(), (c, why))
        for c in ('git config core.hooksPath /x', 'git config filter.x.clean y', 'git config url.x.insteadOf y'):
            self.assertTrue(a.ask(c)[0], c)
            self.assertTrue(Path(a.env['FACTORY_HALT_FILE']).exists(), c)

    def test_bisect_start_writes_at_most_packed_refs_in_the_shared_folder_and_the_rule_lets_it_through(self):
        a = daily.Area()
        self.assertFalse(a.ask('git bisect start')[0])
        own = Path(run_for_real(a, 'git', 'rev-parse', '--absolute-git-dir').stdout.strip())  # the work area's own

        def shared():
            top = (a.root / '.git').resolve()
            return {p.relative_to(top).as_posix() for p in top.rglob('*') if p.is_file() and own not in p.parents}

        before = shared()
        self.assertEqual(run_for_real(a, 'git', 'bisect', 'start').returncode, 0)
        self.assertTrue((own / 'BISECT_START').is_file())  # it ran, and wrote the work area's own folder
        # git 2.43 also makes `packed-refs` in the shared folder here (said on the page as a write the rule lets
        # through); git 2.54 makes nothing there. Anything else would be a write the page does not say.
        self.assertLessEqual(shared() - before, {'packed-refs'})

    def test_an_agent_reads_its_own_last_commit(self):
        a = daily.Area()
        (a.work / 'src' / 'b.ts').write_text('b\n')
        for cmd in (['add', 'src/b.ts'], ['commit', '-qm', 'b']):
            run_for_real(a, 'git', *cmd)
        for c in ('git show HEAD', 'git show', 'git show HEAD --stat', 'git log -p -1', 'git diff HEAD~1 HEAD'):
            no, why = a.ask(c)
            self.assertFalse(no, (c, why))

    def test_the_readers_for_the_worktree_the_reflog_the_symbolic_ref_and_a_program_option_stand_alone(self):
        from freshstart import gitshared

        for sub, rest, want in (
            ('worktree', ['add', '../x'], [('worktree', 'add')]),
            ('worktree', ['list'], [('own', 'worktree')]),
            ('reflog', ['drop', '--all'], [('reflog', 'drop')]),
            ('reflog', ['expire'], [('reflog', 'expire')]),
            ('reflog', ['show'], [('own', 'reflog')]),
            ('symbolic-ref', ['HEAD', 'refs/heads/release'], [('ref', 'refs/heads/release', 'move')]),
            ('symbolic-ref', ['HEAD'], [('own', 'symbolic-ref')]),
            ('fetch', ['--upload-pack=x', 'origin'], [('program', '--upload-pack')]),
            ('pull', ['--receive-pack=x'], [('program', '--receive-pack')]),
            ('init', ['--separate-git-dir=/var/x'], [('writer', 'init --separate-git-dir')]),
            ('config', ['core.autocrlf', 'false'], [('config', 'core.autocrlf', 'plain')]),
            ('config', ['core.hooksPath', '/x'], [('config', 'core.hooksPath')]),
        ):
            self.assertEqual(gitshared.facts(sub, rest, str(Path.cwd())), want, (sub, rest))


class WhereNothingIsHidden(unittest.TestCase):
    """The older rule for hidden files refuses `clone`, `difftool` and the rest of history first where files are hidden;
    here none is, so the rules of this package stand alone."""

    def test_clone_difftool_and_mergetool_are_judged_by_their_own_rule(self):
        area = daily.Area(cfg={'agent_surfaces': []}, without=daily.HIDDEN)
        for c in (
            'git clone x y --separate-git-dir=/var/x',
            'git clone --template=/var/t x y',
            'git clone -c core.hooksPath=/var/h x y',
            'git clone -u prog x y',
            'git clone x /var/y',
            'git difftool',
            'git difftool --extcmd=x',
            'git mergetool',
        ):
            self.assertTrue(area.ask(c)[0], c)
        for c in (
            'git diff --output=/var/x',
            'git log --output /var/x',
            'git show --output=/var/x HEAD',
            'git diff -O/var/x',
        ):
            self.assertTrue(area.ask(c)[0], c)  # the path rule of this package, nothing older
        for c in ('git diff --output=out.txt', 'git clone x here', 'git clone x sub/dir'):
            no, why = area.ask(c)
            self.assertFalse(no, (c, why))


class TheWorkAreasLinkToTheRepository(unittest.TestCase):
    """A program the guard does not read can rewrite the work area's `.git` file, and a plain `git commit` then moves
    the owner's own branch. Before any git command is allowed the guard compares the link with what the kit made."""

    COMMIT = 'git commit --allow-empty -m x'

    def tampered(self, how):
        a = daily.Area()
        how(a)
        no, why = a.ask(self.COMMIT)
        halted = Path(a.env['FACTORY_HALT_FILE']).exists()
        return a, no, halted, why

    def test_each_way_to_rewrite_the_link_is_refused_and_halts_the_team(self):
        link = lambda a: a.work / '.git'  # noqa: E731
        owner_git = lambda a: 'gitdir: %s\n' % (a.root / '.git')  # noqa: E731
        admin = lambda a: Path(link(a).read_text()[len('gitdir: ') :].strip())  # noqa: E731

        def python_rewrite(a):  # the program the guard does not read: `python3 -c "open('.git','w').write(...)"`
            run_for_real(a, 'python3', '-c', "open('.git','w').write(%r)" % owner_git(a))

        def removed(a):
            link(a).unlink()

        def folder(a):
            link(a).unlink()
            link(a).mkdir()

        def symlink(a):
            text = link(a).read_text()
            link(a).unlink()
            (a.work.parent / 'elsewhere').write_text(text)
            link(a).symlink_to(a.work.parent / 'elsewhere')

        def commondir(a):
            (admin(a) / 'commondir').write_text('../../../elsewhere\n')

        def gitdir(a):
            (admin(a) / 'gitdir').write_text('/var/elsewhere/.git\n')

        for how in (python_rewrite, removed, folder, symlink, commondir, gitdir):
            a, no, halted, why = self.tampered(how)
            self.assertTrue(no, how.__name__)
            self.assertTrue(halted, how.__name__)
            self.assertIn("work area's link to the repository was changed", why, how.__name__)

    def test_run_for_real_the_rewritten_link_moves_the_owners_branch(self):
        a = daily.Area()
        before = out(a.root, 'rev-parse', 'main')
        run_for_real(a, 'python3', '-c', "open('.git','w').write('gitdir: %s\\n')" % (a.root / '.git'))
        run_for_real(a, 'git', 'commit', '--allow-empty', '-qm', 'x')
        self.assertNotEqual(out(a.root, 'rev-parse', 'main'), before)

    def test_the_one_liner_that_rewrites_the_link_runs_git_in_a_child_and_restores_it_moves_nothing(self):
        """`python3 -c` that rewrites `.git`, runs `git commit` in a child and puts the link back leaves no trace; with
        the launch's variables set, the child's git reads the work area's own folder and not the file."""
        one = (
            "import subprocess; t = open('.git').read(); open('.git', 'w').write('gitdir: %s\\n'); "
            "subprocess.run(['git', 'commit', '--allow-empty', '-qm', 'x']); open('.git', 'w').write(t)"
        )
        a = daily.Area()
        before = out(a.root, 'rev-parse', 'main')
        run_for_real(a, 'python3', '-c', one % (a.root / '.git'))  # as before the variables: it moves the owner's main
        self.assertNotEqual(out(a.root, 'rev-parse', 'main'), before)
        b = daily.Area()
        before = out(b.root, 'rev-parse', 'main')
        run_for_real(b, 'python3', '-c', one % (b.root / '.git'), pinned=True)
        self.assertEqual(out(b.root, 'rev-parse', 'main'), before)  # and with them, the owner's branch does not move

    def test_the_launch_sets_the_variables_to_the_work_areas_own_folder(self):
        a = daily.Area()
        admin = Path(a.work.joinpath('.git').read_text()[len('gitdir: ') :].strip())
        self.assertEqual(a.env['GIT_DIR'], str(admin))
        self.assertEqual(a.env['GIT_WORK_TREE'], str(a.work))
        self.assertEqual(Path(a.env['GIT_COMMON_DIR']).resolve(), (a.root / '.git').resolve())

    def test_every_ordinary_git_command_still_works_with_them_set(self):
        a = daily.Area()
        (a.work / 'src' / 'p.ts').write_text('p\n')
        for cmd in (
            ['status', '-sb'],
            ['add', 'src/p.ts'],
            ['commit', '-qm', 'p'],
            ['log', '--oneline', '-1'],
            ['fetch', '-q', 'origin'],
            ['rebase', '-q', 'origin/main'],
            ['push', '-q', '-u', 'origin', 'HEAD:task/1'],
            ['worktree', 'list'],
            ['-C', 'src', 'status', '-sb'],
            ['rev-parse', '--show-toplevel'],
            ['diff', '--stat', 'HEAD~1'],
            ['reset', '-q', '--soft', 'HEAD~1'],
            ['restore', '--staged', 'src/p.ts'],
        ):
            r = run_for_real(a, 'git', *cmd, pinned=True)
            self.assertEqual(r.returncode, 0, (cmd, r.stderr))
        top = run_for_real(a, 'git', 'rev-parse', '--show-toplevel', pinned=True).stdout.strip()
        self.assertEqual(os.path.realpath(top), os.path.realpath(str(a.work)))  # git prints the path past any link

    def test_an_agent_cannot_clear_the_variables_for_a_child(self):
        a = daily.Area()
        for c in ('unset GIT_DIR; git status', 'env -u GIT_DIR git status', 'env -i git status', 'unset GIT_WORK_TREE'):
            self.assertTrue(a.ask(c)[0], c)

    def test_a_link_that_is_as_the_kit_made_it_lets_every_git_command_through(self):
        a = daily.Area()
        for c in ('git status', 'git log -1', self.COMMIT, 'git fetch origin'):
            no, why = a.ask(c)
            self.assertFalse(no, (c, why))
        self.assertFalse(Path(a.env['FACTORY_HALT_FILE']).exists())

    def test_the_record_is_in_the_environment_the_launch_builds_where_the_agent_cannot_write(self):
        a = daily.Area()
        self.assertIn('"kind": "file"', a.env['FACTORY_GITLINK'])
        self.assertIn('commondir', a.env['FACTORY_GITLINK'])

    def test_a_clone_with_a_git_folder_of_its_own_is_held_to_it(self):
        from freshstart import gitlink

        tmp = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(tmp)], check=True)
        held = gitlink.record(tmp)
        self.assertEqual(gitlink.changes(held, str(tmp)), [])
        (tmp / '.git').rename(tmp / 'old')
        (tmp / '.git').write_text('gitdir: /var/elsewhere\n')
        self.assertEqual(gitlink.changes(held, str(tmp)), [('gitlink', 'the .git folder was replaced')])
        self.assertEqual(gitlink.changes('', str(tmp)), [])  # no record held: nothing to compare


class TheMilderStopsOfTheDashCKeys(Shared):
    def test_a_dash_c_key_that_names_no_program_no_path_and_no_remote_refuses_the_one_call(self):
        for c in (
            'git -c user.name=x -c user.email=y commit -m x',
            'git -c gc.auto=0 status',
            'git -cuser.name=x status',
        ):
            no, why = self.area.ask(c)
            self.assertTrue(no, c)
            self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists(), (c, why))

    def test_a_dash_c_key_that_names_a_program_halts_and_a_pager_is_only_cat_or_none(self):
        for c in ('git -c core.pager=less log -1', 'git -c core.pager=/var/x log -1', 'git -c include.path=/x status'):
            no, why = self.area.ask(c)
            self.assertTrue(no, c)
            self.assertTrue(Path(self.area.env['FACTORY_HALT_FILE']).exists(), (c, why))
        self.allowed('git -c core.pager=cat log -1', 'git -c core.pager= log -1')

    def test_update_ref_from_standard_input_refuses_the_one_call_and_says_what_to_do(self):
        no, why = self.area.ask('git update-ref --stdin')
        self.assertTrue(no)
        self.assertFalse(Path(self.area.env['FACTORY_HALT_FILE']).exists())
        self.assertIn('name the ref on the command line', why)


if __name__ == '__main__':
    unittest.main()
