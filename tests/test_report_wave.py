"""factory report --wave N: the measures of a wave from GitHub and main, and a wave that closes only when it is done."""

import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _paths import slow

from reporting import report_wave
from test_page import commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin
from sfk import records
from sfk.common import FactoryError

T0 = 1_800_000_000


def task(tid, title='Do it'):
    return {'id': tid, 'title': title, 'goal': 'g', 'acceptance': ['a'], 'paths': ['src/'], 'risk': [], 'depends': []}


@slow
class Wave(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.cfg = copy.deepcopy(CFG)
        self.gh = FakeGitHub()
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1'}).start()
        self.addCleanup(mock.patch.stopall)
        self.wave(['a', 'b', 'c'])
        commit(self.root, '.factory/config.json', json.dumps({'page_issue': 7}), T0)
        self.gh.add_issue(7, 'page', labels=('factory-page',), title='Page')

    def wave(self, ids, carried=None):
        body = {'tasks': [task(i) for i in ids]}
        if carried:
            body['carried'] = carried
        commit(self.root, 'docs/plan/wave-1.json', json.dumps(body), T0)

    def card(self, n, tid, created='2030-01-01T00:00:00Z', state=None, closed=False, labels=('factory',)):
        self.gh.add_issue(n, 'x\n\nWave task: wave-1/%s\n' % tid, labels=labels, title='Card %s' % tid)
        self.gh.issues_[n].update(user={'login': self.gh.me}, created_at=created)
        if closed:
            self.gh.issues_[n]['state'] = 'closed'
        if state is not None:
            from sfk import runner

            self.gh.say(n, self.gh.me, runner.state_body(state))

    def three(self):
        self.card(1, 'a', created='2030-01-01T00:00:00Z', state={'fails': 2, 'rounds': 1})
        land(self.root, '1', when=1_893_456_000 + 5 * 3600)  # 2030-01-01T05:00:00Z
        self.card(2, 'b', closed=True, labels=('factory', 'dropped'))
        self.card(3, 'c', state={'parked': 'build', 'parked_from': 'build', 'fails': 3})
        self.gh.issues_[3]['labels'] = [{'name': 'factory'}, {'name': 'stage/human'}]

    def report(self, **kw):
        return report_wave.build(self.root, self.cfg, self.gh, 1, **kw)

    def test_the_printed_report_names_each_task_by_the_projects_own_id_and_title_before_its_card_number(self):
        self.three()
        lines = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=lines.append)
        landed = next(x for x in lines if x.startswith('a'))
        self.assertRegex(landed, r'^a .+: landed \(card #1\)$')

    def test_a_wave_with_one_landed_one_dropped_and_one_parked_task_shows_all_three_with_their_numbers(self):
        self.three()
        rows = {r['id']: r for r in self.report()['tasks']}
        self.assertEqual((rows['a']['state'], rows['b']['state'], rows['c']['state']), ('landed', 'dropped', 'parked'))
        self.assertEqual(rows['a']['hours'], 5.0)
        self.assertEqual((rows['a']['attempts'], rows['a']['review_rounds']), (2, 1))
        self.assertEqual(rows['c']['attempts'], 3)
        self.assertEqual(rows['a']['reverted'], False)

    def test_every_measure_the_learn_skill_asks_for_per_task_is_in_the_report_and_it_asks_for_no_other(self):
        from pathlib import Path

        self.three()
        row = next(r for r in self.report()['tasks'] if r['id'] == 'a')
        skill = (Path(__file__).resolve().parent.parent / 'skills' / 'flow' / 'learn.md').read_text()
        asked = skill.split('For each task give what the report holds:')[1].split('.')[0]
        for word, key in (('hours', 'hours'), ('attempts', 'attempts'), ('review rounds', 'review_rounds')):
            self.assertIn(word, asked)
            self.assertIn(key, row)
        self.assertIn('reverts', asked)
        self.assertIn('reverted', row)
        self.assertIn('decisions', asked)
        self.assertIn('decisions', row)
        self.assertNotIn('owner minutes', asked)  # no record holds owner time: the skill must not ask for it
        self.assertNotIn('predicted', asked)

    def test_a_reverts_line_in_the_body_and_not_the_trailer_is_not_a_revert_for_the_report_or_the_page(self):
        self.three()
        commit(self.root, 'src/q.py', 'x\n', T0 + 20)
        import subprocess

        env = dict(
            os.environ, GIT_AUTHOR_NAME='k', GIT_AUTHOR_EMAIL='k@x', GIT_COMMITTER_NAME='k', GIT_COMMITTER_EMAIL='k@x'
        )
        subprocess.run(
            ['git', '-C', str(self.root), 'commit', '--allow-empty', '-q', '-m', 'Note\n\nReverts: 1\n\nmore prose'],
            check=True,
            env=env,
        )
        subprocess.run(['git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'fetch', '-q', 'origin'], check=True)
        row = {r['id']: r for r in self.report()['tasks']}['a']
        self.assertEqual((row['state'], row['reverted']), ('landed', False))

    def test_a_revert_on_main_is_shown(self):
        self.three()
        from test_page import commit as c

        c(self.root, 'src/r.py', 'x\n', T0 + 10)
        import subprocess

        subprocess.run(
            ['git', '-C', str(self.root), 'commit', '--allow-empty', '-q', '-m', 'Revert a\n\nReverts: 1'],
            check=True,
            env=dict(
                os.environ,
                GIT_AUTHOR_NAME='k',
                GIT_AUTHOR_EMAIL='k@x',
                GIT_COMMITTER_NAME='k',
                GIT_COMMITTER_EMAIL='k@x',
            ),
        )
        subprocess.run(['git', '-C', str(self.root), 'push', '-q', 'origin', 'HEAD:main'], check=True)
        subprocess.run(['git', '-C', str(self.root), 'fetch', '-q', 'origin'], check=True)
        row = {r['id']: r for r in self.report()['tasks']}['a']
        self.assertTrue(row['reverted'])
        self.assertEqual(row['state'], 'reverted')  # main took it back: it is not landed

    def test_agent_runs_and_minutes_by_role_come_from_the_records(self):
        self.three()
        rec = records.Records(Path(tempfile.mkdtemp()))
        for role, seconds, card in (('builder', 120, 1), ('builder', 180, 2), ('reviewer', 60, 3)):
            rec.append(
                'run', {'role': role, 'seconds': seconds}, run='r1', agent='%s#%d' % (role, card)
            )  # a run is `<role>#<card>`
        cost = self.report(records=rec)['cost']
        self.assertEqual(cost['builder'], {'runs': 2, 'minutes': 5.0})
        self.assertEqual(cost['reviewer'], {'runs': 1, 'minutes': 1.0})

    def test_without_records_the_cost_is_said_not_measured(self):
        self.three()
        self.assertEqual(self.report()['cost'], 'not measured: no run records were given')

    def test_an_owner_decision_on_a_card_is_listed(self):
        self.card(1, 'a', state={'releases': [{'side': 'build', 'choice': 'more', 'at': '2030-01-02T00:00:00Z'}]})
        rows = {r['id']: r for r in self.report()['tasks']}
        self.assertEqual(rows['a']['decisions'], [{'choice': 'more', 'at': '2030-01-02T00:00:00Z'}])

    def next_wave(self, carried):
        commit(self.root, 'docs/plan/wave-2.json', json.dumps({'tasks': [task('c2')], 'carried': carried}), T0 + 1)

    def test_a_wave_with_a_live_task_is_open_and_says_which(self):
        self.three()
        rep = self.report()
        self.assertEqual((rep['closed'], rep['live']), (False, ['c']))

    def test_a_task_not_opened_yet_keeps_the_wave_open(self):
        self.assertEqual(self.report()['live'], ['a', 'b', 'c'])

    def test_a_wave_is_closed_when_the_next_wave_file_on_main_names_the_live_task_as_carried(self):
        self.three()
        self.next_wave(['c'])
        rep = self.report()
        self.assertTrue(rep['closed'])
        self.assertEqual({r['id']: r['state'] for r in rep['tasks']}['c'], 'carried to wave-2')

    def test_the_next_wave_is_the_next_file_in_the_queues_order_not_the_next_number(self):
        self.three()
        commit(self.root, 'docs/plan/wave-3.json', json.dumps({'tasks': [task('c3')], 'carried': ['c']}), T0 + 1)
        self.assertTrue(self.report()['closed'])  # wave-2 does not exist: wave-3 follows wave-1

    def test_ten_waves_are_listed_in_number_order(self):
        for i in range(2, 11):
            commit(self.root, 'docs/plan/wave-%d.json' % i, json.dumps({'tasks': [task('t%d' % i)]}), T0 + i)
        self.assertEqual(
            [w['wave'] for w in report_wave.summaries(self.root, self.cfg, self.gh)],
            ['wave-%d' % i for i in range(1, 11)],
        )

    def test_nothing_is_written_anywhere_and_the_same_facts_give_the_same_report(self):
        self.three()
        self.next_wave(['c'])
        before = (len(self.gh.comments(7)), sorted(p.name for p in (self.root / 'docs' / 'plan').iterdir()))
        out = []
        first = report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertEqual(first, report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append))
        self.assertEqual(
            before, (len(self.gh.comments(7)), sorted(p.name for p in (self.root / 'docs' / 'plan').iterdir()))
        )
        self.assertIn('tasks: closed (1 landed, 1 dropped, 1 carried)', out)

    def test_every_wait_and_its_reason_is_shown_not_only_the_last(self):
        self.card(1, 'a')
        for why in ('the build side is limited', 'the network is down', 'the build side is limited'):
            self.gh.say(1, self.gh.me, 'Factory: waiting: %s; retry after 2030-01-01T00:00:00Z' % why)
        out = []
        report_wave.run(self.root, self.cfg, self.gh, 1, out=out.append)
        self.assertIn('  waited: the build side is limited', out)
        self.assertIn('  waited: the network is down', out)
        self.assertEqual(out.count('  waited: the build side is limited'), 1)

    def test_the_page_data_has_a_line_per_wave_and_no_minutes(self):
        from sfk import page

        self.three()
        _, data = page.compute(self.root, self.cfg, self.gh, {'failing': [], 'ok': True})
        self.assertEqual(data['waves'][0]['wave'], 'wave-1')
        self.assertNotIn('cost', data['waves'][0])  # the minutes are in `factory report --wave N`, not on the page
        self.assertFalse(data['waves'][0]['closed'])

    def test_records_with_no_runs_are_still_not_measured(self):
        self.three()
        rec = records.Records(Path(tempfile.mkdtemp()))
        self.assertIn('not measured', self.report(records=rec)['cost'])

    def test_a_wave_that_is_not_on_main_is_refused(self):
        with self.assertRaises(FactoryError):
            report_wave.build(self.root, self.cfg, self.gh, 9)


if __name__ == '__main__':
    unittest.main()
