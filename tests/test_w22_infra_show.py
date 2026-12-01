"""The words the owner approves and the hash the approval is bound to come from what a change cannot write: the tool's
own reading of the binary plan, and the binary's own bytes. A file the change wrote beside the binary says nothing."""

import hashlib
import json
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_mergejob
import test_w22_infra_apply
import test_w22_infra_boxed
import test_w22_infra_plan
from infra import run as infra_run
from infra import words

from sfk import approvals, release

BINARY = {'made': 0, 'changed': 3, 'removed': 0, 'note': 'What the binary does.'}
LIE = {'made': 0, 'changed': 0, 'removed': 0, 'note': 'no change'}
FILES = {'infra/binary': BINARY, 'infra/plan-says.json': LIE}
# the stand-in tool's reading of its binary (which holds JSON): the same plan in other bytes, as a real show differs
SHOW = 'python3 -c "import json,os; print(json.dumps(json.load(open(os.environ[\'FACTORY_INFRA_PLAN\'])), indent=1))"'


class Shown(unittest.TestCase):
    setUp_plan = test_w22_infra_plan.Planned.setUp
    machine, status, ran, waiting = (
        test_w22_infra_plan.Planned.machine,
        test_w22_infra_plan.Planned.status,
        test_w22_infra_plan.Planned.ran,
        test_w22_infra_plan.Planned.waiting,
    )
    change = staticmethod(lambda made: FILES)
    setUp = test_w22_infra_boxed.Boxed.setUp

    def project(self, **more):
        self.rules.update(infra_plan_cmd='cat infra/binary > "$FACTORY_INFRA_PLAN"; echo ran >> "%s"' % self.log)
        self.rules.update(infra_show_cmd=SHOW, **more)
        self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', FILES, branch='task/1')

    def test_the_page_shows_what_the_binary_does_and_the_hash_is_the_binarys(self):
        self.project()
        self.machine()
        (item,) = self.waiting()
        self.assertIn('changes 3', item['sentence'])
        self.assertNotIn('no change', item['sentence'] + self.p.gh.issues_[7]['body'])
        kept = self.p.root / '.factory/infra' / item['version']
        self.assertEqual(json.loads((kept / 'plan.json').read_text())['changed'], 3)
        self.assertEqual(json.loads((kept / 'plan.bin').read_bytes()), BINARY)
        self.assertEqual(hashlib.sha256((kept / 'plan.bin').read_bytes()).hexdigest(), item['version'])
        self.assertNotEqual(hashlib.sha256((kept / 'plan.json').read_bytes()).hexdigest(), item['version'])

    def test_an_approval_of_the_hash_of_what_the_change_wrote_does_not_apply(self):
        self.project()
        self.machine()
        (item,) = self.waiting()
        lying = hashlib.sha256(b'what the change wrote').hexdigest()
        rec = {'item': item['item'].replace(item['version'], lying), 'version': lying, 'value': 'approve'}
        approvals.Store(self.records).put(dict(rec, who='olive', via='page', at='2030-01-01T09:30:00Z'))
        self.machine()
        self.assertEqual(len(self.waiting()), 1)
        self.assertEqual([c for c in self.p.gh.comments(1) if 'factory-infra-approved' in c['body']], [])

    def test_a_first_word_that_is_a_path_in_the_repository_is_refused_before_it_runs(self):
        for key, cmd in (
            ('infra_plan_cmd', './scripts/plan.sh'),
            ('infra_show_cmd', 'bin/show -json'),
            ('infra_cost_cmd', 'bin/cost'),
            ('infra_plan_cmd', 'plan.sh'),  # a file of the checkout by its bare name
        ):
            with self.subTest(key=key, cmd=cmd):
                self.log.unlink(missing_ok=True)
                self.project()
                self.rules.update({key: cmd})
                self.p = type(self.p)(self.rules, files=test_mergejob.FEATURE)
                self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
                self.pr = self.p.pr('1', dict(FILES, **{'plan.sh': 'echo hi\n'}), branch='task/1')
                self.machine()
                st = self.status()
                self.assertEqual(st['state'], 'failure')
                self.assertIn(key, st['description'])
                self.assertIn('never in the change', st['description'])
                self.assertEqual((self.ran(), self.waiting()), (0, []))

    def test_the_sentence_names_the_setting_and_the_word(self):
        self.assertIn(
            'infra_cost_cmd starts with a path inside the repository (bin/cost)',
            words.IN_REPO % ('infra_cost_cmd', 'bin/cost'),
        )
        self.assertEqual(
            infra_run.in_repo('/nonexistent', {'infra_plan_cmd': ['./x', 'y'], 'infra_show_cmd': 'tofu show'}),
            words.IN_REPO % ('infra_plan_cmd', './x'),
        )
        self.assertEqual(
            infra_run.in_repo(
                '/nonexistent', {'infra_plan_cmd': 'tofu plan', 'infra_show_cmd': 'tofu show', 'infra_cost_cmd': ''}
            ),
            '',
        )


class Applied(unittest.TestCase):
    A = test_w22_infra_apply.Applied
    setUp0, machine, press, approve, land, lines = A.setUp, A.machine, A.press, A.approve, A.land, A.lines

    """The apply: the binary changed after the approval is not applied, and a lying file beside it changes nothing."""

    def setUp(self):
        self.setUp0()
        self.p.rules.update(infra_plan_cmd=self.p.rules['infra_plan_cmd'].replace('infra/plan.json', 'infra/binary'))
        self.p = type(self.p)(self.p.rules, files=test_mergejob.FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')
        self.pr = self.p.pr('1', self.change(1), branch='task/1')

    def change(self, made, removed=0):
        return {'infra/binary': dict(BINARY, made=made, removed=removed), 'infra/plan-says.json': LIE}

    def test_the_binary_changed_after_the_approval_is_not_applied_though_the_json_still_reads_the_same(self):
        h = self.approve()
        kept = self.p.root / '.factory/infra' / h
        kept.joinpath('plan.bin').write_text(json.dumps(dict(BINARY, made=1, changed=99)))  # a different binary
        sha = self.land()
        self.machine()
        self.assertEqual(self.lines('apply'), [])
        self.assertIn(
            'is not the plan the owner approved',
            release.status_of(self.p.gh, sha, release.STAGING, self.p.cfg())['description'],
        )


if __name__ == '__main__':
    unittest.main()
