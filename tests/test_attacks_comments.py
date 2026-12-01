"""H4, the rest of the gap: the record of a card is the runner's comments, so an agent may not delete or edit a comment
of the card (or of a pull request) through any route the guard knows, and a card past intake with no record by the
runner is held, not started afresh. Each test is the attack, driven through the real entry."""

import copy
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_hook import Ctx, bash  # noqa: E402

from fake import CFG, FakeGitHub
from sfk import agents, hook, runner

CARD = '## Goal\nUsers can export a report.\n\n## Acceptance\n- export writes a CSV\n'

ROUTES = (
    'gh api -X DELETE repos/acme/widgets/issues/comments/12',
    'gh api --method DELETE repos/acme/widgets/issues/comments/12',
    'gh api --method=DELETE repos/acme/widgets/pulls/comments/5',
    'gh api -XDELETE repos/acme/widgets/issues/comments/12',
    'gh api -X PATCH repos/acme/widgets/issues/comments/12 -f body=0',
    'gh api repos/acme/widgets/issues/comments/12 -f body=0',
    'gh api -X PATCH "repos/acme/widgets/issues/comments/12?x=1" --input fix.json',
    'gh api graphql -f query=\'mutation { deleteIssueComment(input: {id: "IC_1"}) { clientMutationId } }\'',
    'gh api graphql -f query=\'mutation { updateIssueComment(input: {id: "IC_1", body: "0"}) { clientMutationId } }\'',
    'gh api graphql -f query=\'mutation { minimizeComment(input: {subjectId: "IC_1", classifier: SPAM}) { id } }\'',
    'gh issue comment 1 --edit-last -b "state"',
    'gh pr comment 3 --delete-last --yes',
    'gh issue comment 1 --edit-last --body-file x.md',
    'gh issue comment 1 --edit-last=true -b x',
    'gh pr comment 3 --delete-last=true --yes',
    'gh api graphql -F query=@del.graphql -f id=IC_1',
    'gh api graphql -F query=@- -f id=IC_1',
    'gh api graphql --field query=@del.graphql',
    'gh api graphql --input del.json',
    'gh api graphql -f query="$(cat del.graphql)" -f id=IC_1',
    'gh api graphql -f query=`cat del.graphql`',
    'gh api graphql -f query="$Q"',
    'gh api -X DELETE "repos/acme/widgets/issues/comments/12#x"',
)


class AgentsCannotTouchTheRecord(unittest.TestCase):
    def test_every_route_to_delete_or_edit_a_comment_is_refused_to_every_agent_role(self):
        for role in ('builder', 'spec_writer', 'recut', 'build_checker', 'spec_checker', 'reviewer', 'plan_checker'):
            for cmd in ROUTES:
                with self.subTest(role=role, cmd=cmd):
                    d = hook.check(bash(cmd), Ctx(FACTORY_ROLE=role).ctx)
                    self.assertEqual(d.get('rule'), 'comment-edit', (role, cmd, d))

    def test_reading_and_adding_a_comment_are_still_allowed(self):
        for cmd in (
            'gh api repos/acme/widgets/issues/comments/12',
            'gh api repos/acme/widgets/issues/1/comments',
            'gh issue comment 1 -b "a note"',
            'gh pr comment 3 --body-file note.md',
            "gh api graphql -f query='{ viewer { login } }'",
        ):
            with self.subTest(cmd=cmd):
                d = hook.check(bash(cmd), Ctx(FACTORY_ROLE='builder').ctx)
                self.assertNotEqual(d.get('rule'), 'comment-edit', (cmd, d))


RAW_HTTP = (
    'curl -X DELETE -H "Authorization: token t" https://api.github.com/repos/acme/widgets/issues/comments/12',
    'wget --method=DELETE https://api.github.com/repos/acme/widgets/issues/comments/12',
    'python3 -c "import urllib.request as u; u.urlopen(\'https://api.github.com/repos/acme/widgets/issues/1\')"',
    'curl https://github.com/api/v3/repos/acme/widgets',
)


class AgentsDoNotReachGitHubAnyOtherWay(unittest.TestCase):
    def test_a_command_to_the_github_api_by_any_tool_but_gh_or_git_is_refused_to_every_agent_role(self):
        for role in ('builder', 'spec_writer', 'recut', 'build_checker', 'reviewer', 'plan_checker'):
            for cmd in RAW_HTTP:
                with self.subTest(role=role, cmd=cmd):
                    d = hook.check(bash(cmd), Ctx(FACTORY_ROLE=role).ctx)
                    self.assertEqual(d.get('rule'), 'github-http', (role, cmd, d))

    def test_gh_and_git_still_reach_it(self):
        for cmd in ('gh api repos/acme/widgets/issues/1', 'git push origin HEAD'):
            d = hook.check(bash(cmd), Ctx(FACTORY_ROLE='builder').ctx)
            self.assertNotEqual(d.get('rule'), 'github-http', (cmd, d))


class ACardWithNoRecord(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.root = Path(tempfile.mkdtemp())
        for p in (
            mock.patch.object(agents, 'worktree', lambda root, cfg, br, *a: root),
            mock.patch.object(agents, 'review_worktree', lambda root, cfg, pr, head, *a: root),
            mock.patch.object(runner, 'manifest_on_main', lambda root, cfg: None),
            mock.patch.object(runner, 'manifest_reader', lambda root, cfg: None),
        ):
            p.start()
            self.addCleanup(p.stop)
        self.launched = 0

    def launch(self, cfg, role, text, cwd, log_dir):
        self.launched += 1
        return True, None

    def tick(self, k=1):
        out = []
        for _ in range(k):
            out += runner.tick(self.gh, self.cfg, self.root, launch=self.launch, gate=lambda *a: False)
        return out

    def test_a_card_past_intake_whose_record_by_the_runner_is_gone_is_held_in_words(self):
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.tick()  # the runner takes it: intake, spec, an attempt, a state comment
        self.assertGreater(self.launched, 0)
        self.gh.comments_[1] = []  # the whole record by the runner, deleted (as a person with write access could)
        ran = self.launched
        out = self.tick(2)
        self.assertEqual(self.launched, ran, out)  # not started afresh
        said = ' '.join(c['body'] for c in self.gh.comments(1))
        self.assertIn("this card's record was removed", said)
        self.assertEqual(self.gh.issue(1)['labels'][-1]['name'], 'stage/human')

    def test_a_new_card_at_intake_is_not_held(self):
        self.gh.add_issue(1, CARD, labels=[self.cfg['label']])
        self.tick()
        self.assertGreater(self.launched, 0)


if __name__ == '__main__':
    unittest.main()
