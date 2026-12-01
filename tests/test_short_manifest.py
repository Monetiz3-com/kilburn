"""T15, the short paths: a small or urgent card's manifest lands on its own, with no spec review and no owner's
approval, when it holds nothing but the manifest and its paths are exactly the files the card names. Through the merge
job, and through the runner's step for the card. Anything else needs its reviews as before."""

import unittest

import test_unplanned

from repo_helpers import Project, manifest
from sfk import flow, runner, selfreport
from sfk.common import DEFAULTS

CARD = '## Goal\ng\n\n## Acceptance\n- a\n\nPaths it may change: `src/export.py`\n'


class MergeJob(unittest.TestCase):
    def setUp(self):
        self.p = Project({'risk_policy': DEFAULTS['risk_policy'], 'risk_paths': {'infra/**': 'security'}})

    def card(self, kind='urgent', body=CARD, machine=None):
        self.p.gh.perms['the-owner'] = 'admin'
        if machine is None:
            machine = kind == 'urgent'
        if machine:  # only a card the machine opened takes the urgent path
            self.p.gh.add_issue(
                5, body + '\n%scard-5\n' % selfreport.MARKER, labels=('factory',), title='Card 5', author='bot-merge'
            )
            self.p.gh.say(
                5, 'bot-merge', 'Factory: opened by the machine.\n\n' + selfreport.MADE % 'card-5'
            )  # its mark
        else:
            self.p.gh.add_issue(5, body, labels=('factory',), title='Card 5', author='the-owner')
        if kind:
            self.p.gh.say(5, 'runner-person', runner.state_body({'kind': kind}))

    def spec(self, paths=('src/export.py',), extra=None, risk=()):
        files = manifest('5', list(paths), 'true', kind='fix', risk=risk)
        return self.p.pr('5.s', dict(files, **(extra or {})))

    def test_an_urgent_manifest_alone_lands_with_no_review_and_the_machine_gives_githubs_one_approval(self):
        self.card()
        pr = self.spec()
        lines, _ = self.p.run()
        self.assertIn('merged: Task: 5.s', lines[0])
        self.assertIn('5.s', self.p.landed())
        given = [r for r in self.p.gh.reviews(pr['number']) if r['user']['login'] == 'bot-merge']
        self.assertEqual([r['commit_id'] for r in given], [pr['head']['sha']])

    def test_a_small_manifest_within_the_limit_lands_the_same_way(self):
        self.card(kind='small')
        self.spec()
        self.assertIn('merged: Task: 5.s', self.p.run()[0][0])

    def test_a_manifest_that_lists_a_file_the_card_does_not_name_needs_its_reviews(self):
        self.card()
        self.spec(paths=('src/export.py', 'src/other.py'))
        self.assertNotIn('merged', self.p.run()[0][0])
        self.assertEqual(self.p.gh.merges, [])

    def test_a_pull_request_that_adds_a_file_besides_the_manifest_needs_its_reviews(self):
        self.card()
        self.spec(extra={'tests/acceptance/5/test_a.sh': 'test -f src/export.py\n'})
        self.assertNotIn('merged', self.p.run()[0][0])

    def test_a_small_change_that_names_a_risky_path_is_not_exempt(self):
        self.card(kind='small', body=CARD.replace('src/export.py', 'infra/deploy.yml'))
        self.spec(paths=('infra/deploy.yml',))
        self.assertNotIn('merged', self.p.run()[0][0])

    def test_a_card_whose_kind_the_runner_did_not_record_is_not_exempt(self):
        self.card(kind='')
        self.spec()
        self.assertNotIn('merged', self.p.run()[0][0])

    def test_a_card_whose_text_an_agent_edited_gets_the_normal_spec_review(self):
        self.card()
        self.p.gh.writers[5].append(('bot-build', self.p.gh.tick()))  # the builder agent edited the card's body
        self.spec()
        self.assertNotIn('merged', self.p.run()[0][0])
        self.assertEqual(self.p.gh.merges, [])

    def test_a_kind_written_by_anyone_but_the_runner_is_not_believed(self):
        self.card(kind='')
        self.p.gh.say(5, 'some-person', runner.state_body({'kind': 'urgent'}))
        self.spec()
        self.assertNotIn('merged', self.p.run()[0][0])

    def test_a_small_change_with_more_files_than_the_limit_is_not_exempt(self):
        names = ['src/a.py', 'src/b.py', 'src/c.py', 'src/d.py']
        self.card(kind='small', body=CARD.replace('`src/export.py`', ', '.join('`%s`' % n for n in names)))
        self.spec(paths=names)
        self.assertNotIn('merged', self.p.run()[0][0])


class Runner(unittest.TestCase):
    """The runner's side: no spec check and no spec review step for such a card."""

    _U = test_unplanned.Unplanned
    setUp, world, sorter, tick, state, manifest = _U.setUp, _U.world, _U.sorter, _U.tick, _U.state, _U.manifest
    ticks, person_merges_specs, machine_card = _U.ticks, _U.person_merges_specs, _U.machine_card

    def test_an_urgent_card_goes_manifest_then_build_then_review_with_no_spec_review_step(self):
        self.machine_card()
        self.manifest(kind='fix')
        w = self.world()
        self.tick(w, 14)
        self.assertEqual(w.ran[:2], ['spec_writer', 'builder'])  # no sorter: the machine's own card is urgent already
        self.assertNotIn('spec_checker', w.ran)
        self.assertNotIn('spec_reviewer', w.ran)
        self.assertIn('build_checker', w.ran)  # the build is checked straight after, on its one attempt

    def test_a_spec_pull_request_that_carries_an_acceptance_test_gets_the_spec_review_the_merge_job_waits_for(self):
        self.cfg['merge_mode'] = 'job'  # the merge job asks for one approval on every pull request
        self.machine_card()
        self.manifest(kind='fix')
        w = self.world()
        real = w.spec_writer

        def with_a_test(text):
            real(text)
            head = self.gh.prs_for_branch(flow.spec_branch(1))[-1]['head']['sha']
            self.gh.pushed[head]['tests/acceptance/1/test_a.sh'] = 'true\n'  # a file beside the manifest and contract
            self.gh.post_status(head, flow.GRADER, 'success', 'graded', creator='bot-merge')  # the merge job's grade
            return True

        w.behave['spec_writer'] = with_a_test
        self.tick(w, 8)
        self.assertTrue({'spec_checker', 'spec_reviewer'} & set(w.ran), w.ran)  # the review is not skipped

    def test_the_runner_does_not_skip_the_spec_review_for_a_card_an_agent_edited(self):
        self.machine_card()
        self.gh.writers[1].append(('bot-build', self.gh.tick()))
        self.manifest(kind='fix')
        w = self.world()
        self.tick(w, 6)
        self.assertNotIn('builder', w.ran)  # its named files cannot be believed: the card is not built on that

    def test_a_small_card_naming_a_risky_path_is_sorted_again_as_a_change(self):
        self.gh.add_issue(1, test_unplanned.CARD)
        self.manifest(kind='fix', risk=('risk/security',))
        w = self.world(sorter=self.sorter('small'))
        self.tick(w, 8)
        self.assertEqual(self.state()['kind'], 'change')


if __name__ == '__main__':
    unittest.main()
