"""The in-memory GitHub answers in the shapes GitHub documents, so a test cannot pass on an answer GitHub would not
give. What the kit then does with such an answer is held by the tests of each rule (the page, the merge job,
adoption)."""

import copy
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import READS, FakeGitHub
from sfk.github import refused


class ThePullRequestsAnswerAsGitHubDocumentsThem(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()
        self.pr = self.gh.open_pr(1, body='')
        self.gh.merge(self.pr, 'a-person')

    def test_the_list_of_pull_requests_does_not_say_who_merged_or_whether_it_conflicts(self):
        for row in (self.gh.merged_prs()[0], self.gh.prs_for_branch('task/1')[0]):
            for absent in ('merged_by', 'mergeable', 'mergeable_state', 'additions', 'deletions', 'changed_files'):
                self.assertNotIn(absent, row)
            self.assertEqual(row['merged_at'] is not None, True)

    def test_one_pull_request_read_by_number_says_who_merged_and_is_null_where_github_has_not_worked_it_out(self):
        got = self.gh.pr(self.pr['number'])
        self.assertEqual(got['merged_by']['login'], 'a-person')
        self.assertIsNone(self.gh.pr(self.gh.open_pr(2)['number'])['mergeable'])  # null for a while after a push
        self.assertEqual(self.gh.pr(self.gh.open_pr(3)['number'])['mergeable_state'], 'unknown')

    def test_an_empty_body_is_null_and_a_run_that_has_not_finished_has_no_conclusion(self):
        self.assertIsNone(self.gh.pr(self.pr['number'])['body'])
        self.gh.runs['f' * 40] = [{'name': 'ci', 'status': 'in_progress'}]
        run = self.gh.check_runs('f' * 40)[0]
        self.assertIsNone(run['conclusion'])
        self.assertIsNone(run['completed_at'])

    def test_a_status_without_a_description_has_a_null_one_and_a_comment_names_the_kind_of_author(self):
        self.gh.statuses_['a' * 40] = [{'context': 'x', 'state': 'success', 'creator': {'login': 'bot'}}]
        self.assertIsNone(self.gh.statuses('a' * 40)[0]['description'])
        self.gh.add_issue(9, 'card')
        self.gh.say(9, 'someone', 'hi')
        self.assertEqual(self.gh.comments(9)[0]['user']['type'], 'User')

    def test_a_change_to_what_the_fake_answers_does_not_change_what_it_holds(self):
        row = self.gh.prs_for_branch('task/1')[0]
        with self.assertRaises(TypeError):  # a read is a copy, as GitHub's answer is: it refuses to be changed
            row['state'] = 'something else'
        self.assertEqual(self.gh.stored(self.pr['number'])['state'], 'closed')
        self.assertEqual(dict(row)['head'], row['head'])  # and a plain copy of it can be changed
        copy.deepcopy(row)['state'] = 'something else'


class WhatTheFakeAnswersRefusesToBeChanged(unittest.TestCase):
    """A test that changes what a read returned changes a copy, so it tests nothing: it fails at that line instead."""

    def setUp(self):
        self.gh = FakeGitHub()
        pr = self.gh.open_pr(1, body='')
        self.n = pr['number']
        self.gh.add_issue(1, 'card')
        self.gh.say(1, 'someone', 'hi')
        self.gh.review(pr, 'bot-review', 'APPROVED')
        self.gh.post_status(pr['head']['sha'], 'factory/test', 'success', 'passed')
        self.gh.set_checks(pr['head']['sha'])
        self.sha = pr['head']['sha']

    def test_every_read_refuses_a_change_to_the_answer_or_to_anything_in_it(self):
        reads = {
            'a pull request': lambda: self.gh.pr(self.n),
            'the open pull requests': lambda: self.gh.open_prs()[0],
            'a pull request found by its branch': lambda: self.gh.prs_for_branch('task/1')[0],
            'an issue': lambda: self.gh.issue(1),
            'a comment': lambda: self.gh.comments(1)[0],
            'a review': lambda: self.gh.reviews(self.n)[0],
            'a status': lambda: self.gh.statuses(self.sha)[0],
            'a check run': lambda: self.gh.check_runs(self.sha)[0],
        }
        for what, read in reads.items():
            with self.subTest(what), self.assertRaises(TypeError):
                read()['x'] = 1
            with self.subTest(what + ', inside it'), self.assertRaises(TypeError):
                inner = next(v for v in read().values() if isinstance(v, dict))
                inner['x'] = 1
        with self.assertRaises(TypeError):
            self.gh.statuses(self.sha).append({})  # nor the list

    def test_the_helpers_that_take_a_read_change_what_the_fake_holds_not_the_copy(self):
        pr = self.gh.open_prs()[0]
        self.gh.merge(pr, 'a-person')
        self.assertEqual(self.gh.stored(self.n)['state'], 'closed')
        self.gh.push(self.gh.pr(self.n), 'f' * 40)
        self.assertEqual(self.gh.stored(self.n)['head']['sha'], 'f' * 40)


class EveryReadOfEveryKindOfFakeAnswersSomethingFrozen(unittest.TestCase):
    """Found by walking the classes, not from a list: a new read, or a kind of fake whose read answers a plain list or
    mapping, fails here, so the next test that changes a copy cannot pass in silence."""

    OTHER = {  # answers a number, a name, a flag or nothing, or writes: the ones that are none of the reads
        'delete_branch', 'delete_comment', 'with_powers', 'label_event',
        'add_issue', 'add_labels', 'approve_pr', 'branch_rules', 'branch_sha', 'close_issue', 'comment',
        'count_calls', 'squash_allowed', 'create_private_repo', 'repo_empty', 'repo_named',
        'create_branch', 'create_issue', 'create_label', 'create_pr', 'dismiss_reviews', 'edit_comment', 'edit_issue',
        'fail', 'file_on', 'job_log_tail', 'lag', 'land_spec', 'login', 'merge', 'next_number', 'open_pr', 'permission',
        'pin_issue',
        'post_status', 'pr_heads', 'push', 'put_file', 'remove_label', 'reopen_issue', 'review', 'say',
        'set_checks', 'set_issue_body', 'stage', 'stored', 'tick', 'api', 'r',
    }  # fmt: skip

    def kinds(self):
        """The two kinds the suite builds on, named: not whatever subclass a test file defined and happens to have been
        imported first. Those are read from the files (the second test), the same whatever was loaded before."""
        import repo_helpers

        return [FakeGitHub, repo_helpers.RepoGitHub]

    def test_every_public_method_is_a_frozen_read_or_says_it_is_not_one(self):
        import inspect

        for c in self.kinds():
            for name, f in inspect.getmembers(c, inspect.isfunction):
                if name.startswith('_') or c is not FakeGitHub and name not in vars(c):
                    continue  # only what the class itself defines
                with self.subTest('%s.%s' % (c.__name__, name)):
                    if name in READS or name in ('status_of', 'protection'):
                        self.assertTrue(getattr(f, 'is_read', False), 'a read of the fake that answers a copy')
                    elif c is FakeGitHub:
                        self.assertIn(name, self.OTHER, 'a new method of the fake: a read or one of OTHER?')

    def test_the_kinds_of_fake_in_the_tests_do_not_override_a_read_with_a_plain_answer(self):
        import ast
        from pathlib import Path

        trees = {p: ast.parse(p.read_text()) for p in sorted(Path(__file__).parent.glob('*.py'))}

        def kinds_in(tree, known):
            """The classes of one file that are kinds of fake: a class whose base is a known kind or one of them."""
            found = set()
            while True:
                more = {
                    c.name
                    for c in ast.walk(tree)
                    if isinstance(c, ast.ClassDef) and any(getattr(b, 'id', '') in known | found for b in c.bases)
                } - found
                if not more:
                    return found
                found |= more

        base = {'FakeGitHub', 'RepoGitHub'}
        own = {p: kinds_in(t, base) for p, t in trees.items()}  # a name means a class of its own file, or an import
        elsewhere = {name for p, t in trees.items() for name in own[p]}
        kinds = {}
        for p, t in trees.items():
            imported = {a.asname or a.name for n in ast.walk(t) if isinstance(n, ast.ImportFrom) for a in n.names}
            kinds[p] = kinds_in(t, base | (imported & elsewhere))
        for path, tree in trees.items():
            for c in (c for c in ast.walk(tree) if isinstance(c, ast.ClassDef) and c.name in kinds[path]):
                for f in c.body:
                    if isinstance(f, ast.FunctionDef) and f.name in READS:
                        marked = any(getattr(d, 'attr', getattr(d, 'id', '')) == 'read' for d in f.decorator_list)
                        delegates = any(
                            isinstance(n, ast.Call) and getattr(n.func, 'id', '') == 'super' for n in ast.walk(f)
                        )
                        with self.subTest('%s %s.%s' % (path.name, c.name, f.name)):
                            self.assertTrue(marked or delegates, 'answers a plain copy: use @gh_shapes.read')


class AMergeThatGitHubRefusesIsToldInPlainWords(unittest.TestCase):
    def test_the_rule_that_refuses_it_and_a_push_in_between_are_said_not_called_unusable(self):
        for raw, words in (
            ('gh: Required status check "factory/test" is expected. (HTTP 405)', 'its own rules do not let the change'),
            ('gh: Pull Request is not mergeable (HTTP 405)', 'its own rules do not let the change'),
            ('gh: Head branch was modified. Review and try the merge again. (HTTP 409)', 'pushed to while the merge'),
        ):
            text = str(refused(raw))
            self.assertIn(words, text)
            self.assertNotIn('could not be used', text)
            self.assertNotIn('factory/test', text)  # the raw text is kept for a person who looks, never shown

    def test_each_says_what_to_do_next_and_not_to_check_the_sign_in(self):
        for raw, step in (
            ('gh: Pull Request is not mergeable (HTTP 405)', 'Wait for the checks and the approval'),
            ('gh: Head branch was modified. Review and try the merge again. (HTTP 409)', 'Nothing is needed'),
            ('gh: Bad credentials (HTTP 401)', 'Check the sign-in'),
        ):
            text = str(refused(raw))
            self.assertIn(step, text)
        self.assertNotIn('sign-in', str(refused('gh: Pull Request is not mergeable (HTTP 405)')))


if __name__ == '__main__':
    unittest.main()
