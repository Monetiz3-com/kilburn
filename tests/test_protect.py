"""One `protect --apply` writes CODEOWNERS on main and sets branch protection, after which `doctor` reads
both back with no problem, in person and job mode. Against an in-memory GitHub that answers protection reads in
GitHub's own shape and refuses direct commits once main is protected."""

import copy
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

from onboarding import setup

from fake import CFG
from sfk import mergejob
from sfk.common import FactoryError


def _who(g):
    return {k: [{n: x} for x in g.get(k, [])] for k, n in (('users', 'login'), ('teams', 'slug'), ('apps', 'slug'))}


FLAGS = 'required_linear_history allow_force_pushes allow_deletions block_creations required_conversation_resolution'
FLAGS += ' lock_branch allow_fork_syncing'


def read_shape(p):
    """What GitHub answers for protection set with the PUT body `p`: nested `enabled` objects, lists of objects, and
    every field the body left out at its default (a PUT resets what it omits)."""
    if p is None:
        return None
    st, rev, res = p['required_status_checks'], p.get('required_pull_request_reviews'), p.get('restrictions')
    checks = st.get('checks') or [{'context': c, 'app_id': -1} for c in st.get('contexts') or []]
    out = {
        'required_status_checks': {
            'strict': st['strict'],
            'contexts': [c['context'] for c in checks],
            'checks': [{'context': c['context'], 'app_id': None if c['app_id'] == -1 else c['app_id']} for c in checks],
        },
        'enforce_admins': {'enabled': p['enforce_admins']},
        'restrictions': _who(res) if res else None,
    }
    if rev is not None:
        out['required_pull_request_reviews'] = dict(
            {'dismiss_stale_reviews': False, 'require_code_owner_reviews': False, 'required_approving_review_count': 1},
            require_last_push_approval=False,
        )
        out['required_pull_request_reviews'].update({k: v for k, v in rev.items() if not isinstance(v, dict)})
        for k in ('dismissal_restrictions', 'bypass_pull_request_allowances'):
            if k in rev:
                out['required_pull_request_reviews'][k] = _who(rev[k])
    for k in FLAGS.split():
        out[k] = {'enabled': p.get(k, False)}
    return out


class RepoGitHub:
    def __init__(self, login='person'):
        self.me = login
        self.files = {}
        self.prot = None
        self.commits = []
        self.branches, self.prs, self.main_writes = {}, [], []

    repo = 'acme/widgets'
    unreadable = False  # a test sets it: GitHub does not say who has write access
    writers = ('the-owner',)

    def login(self):
        return self.me

    def api(self, path, paginate=False, ok404=False):
        """What `personal.verified_logins` reads: the repository (may the signed-in account push?) and its writers."""
        if self.unreadable:
            raise FactoryError('HTTP 403: Resource not accessible')
        if path.endswith('/collaborators?per_page=100'):
            return [{'login': w, 'permissions': {'push': True}} for w in self.writers]
        return {'permissions': {'push': True}}

    def protection(self, branch):
        """GitHub's answer for the protection last set (or the real-shaped one a test puts in `raw`)."""
        raw = getattr(self, 'raw', None)
        return raw if raw is not None else read_shape(self.prot)

    def squash_allowed(self):
        return getattr(self, 'squash', True)

    def branch_rules(self, branch):
        return getattr(self, 'rules', [])

    def protect(self, branch, body):
        self.raw = None
        self.prot = copy.deepcopy(body)

    def file_on(self, branch, path, bom=False):
        text = (self.files if branch == 'main' else self.branches.get(branch, {})).get(path)
        return (text, 'sha-%d' % len(self.commits)) if text is not None else (None, None)

    def branch_sha(self, name):
        return 'a' * 40 if name == 'main' or name in self.branches else None

    def create_branch(self, name, sha):
        if name in self.branches:  # as GitHub answers: a reference of that name exists
            raise FactoryError('git/refs: HTTP 422 Reference already exists')
        self.branches[name] = {}

    def changed_files(self, base, head):
        return sorted(self.branches.get(head, {}))

    def put_file(self, branch, path, text, message, sha=None):
        if branch == 'main':
            self.main_writes.append(path)  # nothing may ever land here: the tests read this list
            if self.prot is not None:
                raise FactoryError('gh api PUT contents failed: Protected branch update failed')
            self.files[path] = text
        else:
            self.branches[branch][path] = text
        self.commits.append(message)

    def create_pr(self, head, base, title, body):
        self.prs.append({'number': len(self.prs) + 1, 'head': head, 'base': base, 'title': title})
        return {'number': len(self.prs)}

    def open_prs(self, strict=False):
        return [{'number': p['number'], 'head': {'ref': p['head']}} for p in self.prs]

    def merge_proposal(self):
        """The owner merges the pull request the command opened: what it holds is on main now."""
        for pr in self.prs:
            self.files.update(self.branches[pr['head']])
        self.prs.clear()


def cfg(**kw):
    c = copy.deepcopy(CFG)
    c.update(dict({'owners': ['the-owner'], 'kit_paths': ['tools/kit/**']}, **kw))
    return c


class OneCommand(unittest.TestCase):
    def doctor_problems(self, gh, c):
        lines = []
        with mock.patch.object(setup, 'GitHub', lambda *a, **k: gh):
            bad = setup.merge_checks(c, lines.append, gh=gh)
        return bad, lines

    def test_person_mode_doctor_clean_after_one_protect(self):
        gh, c = RepoGitHub(), cfg()
        bad, lines = self.doctor_problems(gh, c)
        self.assertIn('main is not protected (run protect --apply)', bad)  # before: one command away
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        bad, _ = self.doctor_problems(gh, c)
        self.assertTrue(any('CODEOWNERS is missing' in b for b in bad), bad)  # a pull request, not yet merged
        gh.merge_proposal()
        bad, lines = self.doctor_problems(gh, c)
        self.assertEqual(bad, [], lines)
        self.assertEqual(gh.main_writes, [])  # nothing was ever written to main by the command
        self.assertIn('/.github/ @the-owner', gh.files[setup.CODEOWNERS])
        self.assertIn('/tools/kit/** @the-owner', gh.files[setup.CODEOWNERS])
        self.assertTrue(gh.prot['required_pull_request_reviews']['require_code_owner_reviews'])

    def test_job_mode_doctor_clean_after_one_protect(self):
        gh, c = RepoGitHub(login='merge-bot'), cfg(merge_mode='job')
        c['accounts']['merger'] = 'merge-bot'
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        gh.merge_proposal()
        bad, lines = self.doctor_problems(gh, c)
        self.assertEqual(bad, [], lines)

    def test_a_second_run_changes_nothing_and_keeps_other_lines(self):
        gh, c = RepoGitHub(), cfg()
        gh.files[setup.CODEOWNERS] = '*.py @py-team\n'
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        gh.merge_proposal()
        text = gh.files[setup.CODEOWNERS]
        self.assertTrue(text.startswith('*.py @py-team\n'))
        out = []
        setup.protect(c, apply=True, out=out.append, gh=gh)  # protected now: nothing to write, nothing refused
        self.assertEqual(gh.files[setup.CODEOWNERS], text)
        self.assertEqual((len(gh.commits), gh.prs), (1, []))  # no second pull request
        self.assertTrue(any('already gives' in ln for ln in out))
        self.assertTrue(any('already protected as the factory needs it' in ln for ln in out))

    def test_doctor_names_each_codeowners_gap(self):
        gh, c = RepoGitHub(), cfg()
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        gh.merge_proposal()
        text = gh.files[setup.CODEOWNERS]
        gh.files[setup.CODEOWNERS] = text.replace('/.factory/ @the-owner', '/.factory/ @someone-else')
        self.assertNotEqual(gh.files[setup.CODEOWNERS], text)
        gh.prot['required_pull_request_reviews']['require_code_owner_reviews'] = False
        bad, lines = self.doctor_problems(gh, c)
        self.assertTrue(any('does not give /.factory/ to the-owner' in b for b in bad), lines)
        self.assertTrue(any('code owner reviews are not required' in b for b in bad), lines)

    def test_once_protected_a_needed_change_goes_by_a_pull_request_and_main_is_not_touched(self):
        gh, c = RepoGitHub(), cfg()
        gh.prot = mergejob.protection(c)
        out = []
        setup.protect(c, apply=True, out=out.append, gh=gh)
        self.assertEqual(gh.main_writes, [])
        self.assertEqual([p['head'] for p in gh.prs], [setup.PROPOSAL])
        self.assertIn(setup.CODEOWNERS, gh.branches[setup.PROPOSAL])
        bad, _ = self.doctor_problems(gh, c)
        self.assertTrue(any('CODEOWNERS is missing' in b for b in bad))  # until the owners merge it

    def test_a_failed_proposal_leaves_protection_off_so_a_retry_can_go_on(self):
        gh, c = RepoGitHub(), cfg()
        real = gh.create_pr
        gh.create_pr = mock.Mock(side_effect=FactoryError('422 invalid'))
        out = []
        with self.assertRaisesRegex(FactoryError, 'not proposed'):
            setup.protect(c, apply=True, out=out.append, gh=gh)
        self.assertIsNone(gh.prot)
        self.assertTrue(any('could not be proposed' in ln for ln in out), out)
        gh.create_pr = real
        gh.branches.clear()  # the owner deleted the half-made branch
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        gh.merge_proposal()
        bad, lines = self.doctor_problems(gh, c)
        self.assertEqual(bad, [], lines)

    def test_a_wildcard_after_the_block_is_named_and_protect_moves_the_block_last(self):
        gh, c = RepoGitHub(), cfg()
        gh.files[setup.CODEOWNERS] = setup.codeowners(c) + '* @someone-else\n'
        bad, lines = self.doctor_problems(gh, c)
        self.assertTrue(any('does not end with the kit block' in b and 'rules after it: *' in b for b in bad), lines)
        setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        gh.merge_proposal()
        text = gh.files[setup.CODEOWNERS]
        self.assertTrue(text.rstrip('\n').endswith(setup.END))
        self.assertIn('* @someone-else', text)  # kept, now before the block
        bad, lines = self.doctor_problems(gh, c)
        self.assertEqual(bad, [], lines)

    def test_a_wildcard_inside_the_block_or_a_lost_end_marker_is_named(self):
        c = cfg()
        text = setup.codeowners(c)
        for bad_text in (
            text.replace(setup.END, '* @someone-else\n' + setup.END),
            text.replace(setup.END, '* @someone-else'),
        ):
            bad = setup.codeowners_problems(bad_text, c)
            self.assertTrue(any('does not end with the kit block' in b for b in bad), bad)
        self.assertEqual(setup.codeowners_problems(text, c), [])

    def test_a_block_written_with_the_old_marker_is_replaced_by_one_with_the_new_marker(self):
        c = cfg()
        old = setup.codeowners(c).replace(setup.BEGIN, setup.BEGIN + ' (FK-403)')  # as an earlier set-up wrote it
        text = setup.codeowners(c, '*.md @docs\n\n' + old)
        self.assertEqual(text.count(setup.BEGIN), 1, text)  # one block, not the old one and a new one
        self.assertNotIn('FK-403', text)
        self.assertIn('*.md @docs', text)  # what the project wrote stays
        self.assertEqual(setup.codeowners_problems(text, c), [])

    def test_no_owners_is_refused_by_apply_before_anything_is_written_and_only_a_warning_to_a_look(self):
        gh, c = RepoGitHub(), cfg(owners=[])
        with self.assertRaises(FactoryError) as caught:
            setup.protect(c, apply=True, out=lambda *_: None, gh=gh)
        self.assertIn('owners is empty', str(caught.exception))
        self.assertEqual((gh.files, gh.prot, gh.branches, gh.prs, gh.main_writes), ({}, None, {}, [], []))
        lines = []
        setup.protect(c, apply=False, out=lines.append, gh=gh)
        self.assertTrue(any(ln.startswith('warn    owners is empty') for ln in lines))

    def test_dry_run_writes_nothing(self):
        gh, c = RepoGitHub(), cfg()
        setup.protect(c, apply=False, out=lambda *_: None, gh=gh)
        self.assertEqual((gh.files, gh.prot, gh.branches, gh.prs, gh.main_writes), ({}, None, {}, [], []))


if __name__ == '__main__':
    unittest.main()
