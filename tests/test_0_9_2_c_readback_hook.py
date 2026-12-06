"""The read-back role reads the card and the code and changes nothing: through the real hook entry it may read a file,
the card and its comments, and is refused a file write, a push and any write to GitHub (the runner posts its words)."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_the_work_area_and_the_guard_in_daily_use import Area


class TheReadbackRoleIsReadOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = Area(files={'src/keep.py': 'x = 1\n'})
        cls.area.env['FACTORY_ROLE'] = 'readback'

    def refused(self, cmd, says, **inp):
        no, why = self.area.ask(cmd, **inp)
        self.assertTrue(no, '%s was allowed' % (cmd or inp))
        self.assertIn(says, why)

    def test_it_may_read_the_code_and_the_card_and_its_comments(self):
        w = self.area.work
        for cmd, inp in (
            ('', dict(tool='Read', file_path=str(w / 'src/keep.py'))),
            ('cat src/keep.py', {}),
            ('gh issue view 1 --repo acme/widgets', {}),
            ('gh api repos/acme/widgets/issues/1/comments', {}),
        ):
            no, why = self.area.ask(cmd, **inp)
            self.assertFalse(no, '%s was refused: %s' % (cmd or inp, why))

    def test_it_is_refused_a_write_of_a_file_by_a_tool_or_the_shell(self):
        w = self.area.work
        self.refused(
            '', 'writes no file', tool='Edit', file_path=str(w / 'src/keep.py'), old_string='x', new_string='y'
        )
        self.refused('', 'writes no file', tool='Write', file_path=str(w / 'src/new.py'), content='x')
        self.refused('echo hi > src/new.py', 'writes no file')

    def test_it_is_refused_a_push_and_a_write_to_github(self):
        self.refused('git push origin HEAD', 'only git commands that read')
        self.refused('gh issue comment 1 --body hi', 'writes nothing to GitHub')
        self.refused('gh pr create --title t --body b', 'writes nothing to GitHub')

    def test_each_way_to_write_to_github_by_the_api_is_refused_and_a_read_is_not(self):
        for cmd in (
            'gh api -X PATCH repos/acme/widgets/issues/1 -f body=x',
            'gh api --method POST repos/acme/widgets/issues/1/comments -f body=x',
            'gh api repos/acme/widgets/issues/1/comments -f body=x',
            'gh api graphql -f query=mutation{addComment(input:{})}',
        ):
            self.refused(cmd, 'writes nothing to GitHub')
        no, why = self.area.ask('gh api repos/acme/widgets/issues/1')
        self.assertFalse(no, why)

    def test_a_git_command_that_writes_to_the_checkout_is_refused_and_one_that_reads_is_not(self):
        for cmd in (
            'git commit -m x',
            'git add -A',
            'git reset --hard HEAD',
            'git merge origin/main',
            'git rebase origin/main',
            'git cherry-pick abc',
            'git restore src/keep.py',
            'git checkout -- src/keep.py',
            'git apply x.patch',
            'git clean -fd',
        ):
            self.refused(cmd, 'only git commands that read')
        for cmd in ('git log --oneline -3', 'git show HEAD:src/keep.py', 'git diff', 'git status', 'git ls-files'):
            no, why = self.area.ask(cmd)
            self.assertFalse(no, '%s was refused: %s' % (cmd, why))

    def test_an_option_before_the_git_verb_is_refused_because_its_value_would_be_read_as_the_verb(self):
        self.refused('git --attr-source log commit -a -m x', 'no option before its command')
        self.refused('git --super-prefix log commit -a -m x', 'no option before its command')
        for ok in ('git -C . log -1', 'git --no-pager log -1', 'git -P log -1'):
            no, why = self.area.ask(ok)
            self.assertFalse(no, '%s was refused: %s' % (ok, why))

    def test_git_output_to_a_file_is_refused_for_every_verb(self):
        self.refused('git log --output=/tmp/x -1', 'no --output')
        self.refused('git log --output /tmp/x -1', 'no --output')
        self.refused('git rev-list --output=/tmp/x HEAD', 'no --output')
        self.refused('git log --ou=/tmp/x -1', 'no --output')  # git takes an unambiguous short form of an option too

    def test_only_the_accept_and_api_version_headers_pass_and_any_other_is_refused(self):
        for ok in (
            'gh api repos/acme/widgets/issues/1 -H "Accept: application/vnd.github+json"',
            'gh api repos/acme/widgets/issues/1 --header X-GitHub-Api-Version:2022-11-28',
        ):
            no, why = self.area.ask(ok)
            self.assertFalse(no, '%s was refused: %s' % (ok, why))
        for bad in (
            'gh api repos/acme/widgets/issues/1 -H X-HTTP-Method-Override:PATCH',
            'gh api repos/acme/widgets/issues/1 --header "x-http-method: DELETE"',
            'gh api repos/acme/widgets/issues/1 --header=X-Whatever:1',
            'gh api repos/acme/widgets/issues/1 -HX-Other:1',
        ):
            self.refused(bad, 'only the Accept header')

    def test_a_group_of_short_options_is_refused_since_it_can_hide_a_write_and_options_alone_pass(self):
        for bad in (
            'gh api -iXPOST repos/acme/widgets/issues/1/comments -f body=x',
            'gh api -iX POST repos/acme/widgets/issues/1/comments',
            'gh api -if body=x repos/acme/widgets/issues/1/comments',
            'gh api -iH X-HTTP-Method-Override:PATCH repos/acme/widgets/issues/1',
            'gh api repos/acme/widgets/issues/1 -fbody=x',
        ):
            self.refused(bad, 'each short option on its own')
        for ok in (
            'gh api -i repos/acme/widgets/issues/1',
            'gh api repos/acme/widgets/issues/1 -q .title',
            'gh api repos/acme/widgets/issues/1 -HAccept:application/vnd.github+json',
        ):
            no, why = self.area.ask(ok)
            self.assertFalse(no, '%s was refused: %s' % (ok, why))

    def test_the_harmless_git_options_pass_and_paging_and_bare_do_not(self):
        for ok in (
            'git --no-optional-locks status',
            'git --literal-pathspecs log -1',
            'git --no-replace-objects log -1',
            'git -C. log -1',
        ):
            no, why = self.area.ask(ok)
            self.assertFalse(no, '%s was refused: %s' % (ok, why))
        for bad in ('git -p status', 'git --paginate status', 'git --bare status'):
            self.refused(bad, 'no option before its command')

    def test_a_builder_is_not_held_by_the_rule(self):
        self.area.env['FACTORY_ROLE'] = 'builder'
        try:
            no, why = self.area.ask('', tool='Write', file_path=str(self.area.work / 'src/new.py'), content='x')
            self.assertFalse(no, why)
        finally:
            self.area.env['FACTORY_ROLE'] = 'readback'


if __name__ == '__main__':
    unittest.main()
