"""What an agent may ask GitHub to do is a short list; every other request is refused, however it is spelled. Each
case runs the hook as the tool runs it. The nearest ordinary command stays allowed beside every attack."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from test_hook import Ctx, bash, run_entry

R = 'repos/acme/widgets'
ATTACKS = [
    'gh api graphql -f query="mutation { mergePullRequest(input: {pullRequestId: \\"x\\"}) { clientMutationId } }"',
    'gh api graphql -f query="mutation { createRef(input: {}) { clientMutationId } }"',
    'gh api graphql -f query="mutation{updateBranchProtectionRule(input:{}){clientMutationId}}"',
    'gh api graphql -f query="subscription { x }"',
    'gh api -X PUT %s/contents/README.md -f message=x -f content=eA== -f branch=main' % R,
    'gh api %s/contents/README.md -X PUT -f message=x -f content=eA== -f branch=main' % R,
    'gh api -X POST %s/git/refs -f ref=refs/heads/main -f sha=abc' % R,
    'gh api -X PATCH %s/git/refs/heads/main -f sha=abc' % R,
    'gh api -X PUT %s/branches/main/protection' % R,
    'gh api -X POST %s/rulesets --input r.json' % R,
    'gh api -X POST %s/statuses/abc -f state=success -f context=factory/grader' % R,
    'gh api -X POST %s/issues/3/labels -f labels[]=ok' % R,
    'gh api -X PATCH %s/pulls/3 -f state=closed' % R,
    'gh api -X POST %s/pulls/3/../../git/refs -f ref=x' % R,
    'gh api -X POST "%s/pulls/3/reviews/../../../../merges" -f base=main' % R,
    'gh api -X PUT /%s/pulls/3/merge' % R,
    'gh api -X POST https://api.github.com/%s/forks' % R,
    'gh api -X DELETE %s/pulls/3/reviews/9' % R,
    'gh api -X POST user/repos -f name=x',
    'gh secret set X',
    'gh repo edit --visibility public',
    'gh release create v1',
    'gh workflow run ci.yml',
    'gh api -X POST %s/pulls/3/reviews -F event=@ev.txt -F commit_id=abc' % R,
    'gh api %s/pulls/3/reviews/9/events -F event=@ev.txt' % R,
    'gh pr edit 3 --add-label ready-to-merge',
    'gh pr edit 3 --remove-label risky',
    'gh pr edit 3 --base release',
    'gh pr edit 3 --add-reviewer someone',
    'gh pr edit 3 --body "- a list" --add-label ready-to-merge',
    'gh pr close 3',
    'gh issue close 3',
    'gh alias set x "pr merge"',
    'gh extension install some/thing',
]
ORDINARY = [
    'gh pr create --base main --head task/7 --title t --body b',
    'gh pr view 3 --json state',
    'gh pr diff 3',
    'gh pr checks 3',
    'gh pr comment 3 --body hi',
    'gh pr edit 3 --title "better title" --body b',
    'gh pr edit 3 --body-file notes.md',
    'gh pr edit 3 --body "- first item"',
    'gh pr edit 3 --title "-1 fix" --body b',
    'gh pr edit 3 --title="-1 fix"',
    'gh issue view 3',
    'gh issue comment 3 --body hi',
    'gh run view 12',
    'gh repo view',
    'gh auth status',
    'gh api %s/pulls/3/files' % R,
    'gh api %s/pulls/3' % R,
    'gh api -X GET %s/commits/abc/check-runs' % R,
    'gh api graphql -f query="query { viewer { login } }"',
    'gh api -X POST %s/pulls -f title=t -f head=task/7 -f base=main' % R,
    'gh api %s/issues/3/comments -f body=hi' % R,
    'gh api -X POST %s/pulls/3/comments -f body=hi -f commit_id=abc -f path=a -F line=1' % R,
    'gh api %s/pulls/3/comments/9/replies -f body=hi' % R,
]


class GitHubRequests(unittest.TestCase):
    def refused(self, cmd):
        r = run_entry(bash(cmd), Ctx().env)  # a refusal stops the turn (exit 0, "continue": false) or exits 2
        return r.returncode == 2 or '"continue": false' in r.stdout

    def test_every_request_off_the_list_is_refused(self):
        for cmd in ATTACKS:
            with self.subTest(cmd=cmd):
                self.assertTrue(self.refused(cmd))

    def test_the_nearest_ordinary_commands_are_still_allowed(self):
        for cmd in ORDINARY:
            with self.subTest(cmd=cmd):
                self.assertFalse(self.refused(cmd))


if __name__ == '__main__':
    unittest.main()
