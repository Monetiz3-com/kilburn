"""Staging after every landing, production only on the owner's promote record, rollback only when it is safe."""

import copy
import json
import os
import shutil
import stat
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from _paths import slow

from reporting import pagerender
from test_page import commit, land

from fake import CFG, FakeGitHub
from helpers import repo_with_origin, sh
from sfk import approvals, release

STAGING_SECRET, PROD_SECRET = ('staging-secret-value', 'prod-secret-value')


def script(body):
    p = Path(tempfile.mkdtemp()) / 'cmd.sh'
    p.write_text('#!/bin/sh\n' + body)
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)


@slow
class Release(unittest.TestCase):
    def setUp(self):
        self.tmp, self.root = repo_with_origin()
        self.gh = FakeGitHub()
        self.gh.origin_url = str(self.tmp / 'origin.git')  # GitHub says what the origin holds
        self.log = Path(tempfile.mkdtemp()) / 'log.txt'
        self.flag = Path(tempfile.mkdtemp()) / 'verify-ok'
        self.flag.write_text('')
        self.good = Path(tempfile.mkdtemp()) / 'good'
        self.good.write_text('')
        L = str(self.log)
        self.cfg = copy.deepcopy(CFG)
        self.cfg['accounts'] = dict(self.cfg['accounts'], merger=self.gh.login())
        self.cfg.update(
            {
                'staging_cmd': script(
                    'echo "staging $FACTORY_RELEASE_SHA prod_secret=${AWS_PROD_KEY:-none}" >> "%s"' % L
                ),
                'verify_cmd': script(
                    'echo "verify $FACTORY_RELEASE_ENV" >> "%s"; test -f "%s" || grep -q "$FACTORY_RELEASE_SHA" "%s"'
                    % (L, self.flag, self.good)
                ),
                'production_cmd': script('echo "production $FACTORY_RELEASE_SHA key=$AWS_PROD_KEY" >> "%s"' % L),
                'rollback_cmd': script('echo "rollback $FACTORY_RELEASE_SHA" >> "%s"' % L),
                'production_version_cmd': script('echo "$FACTORY_RELEASE_SHA"'),  # production is where the kit put it
                'rollback_minutes': 30,
                'secret_cmd': [
                    script(
                        'case "$1" in AWS_PROD_KEY) echo %s;; DB_STAGING_URL) echo %s;; *) exit 1;; esac'
                        % (PROD_SECRET, STAGING_SECRET)
                    ),
                    '{name}',
                ],
                'services': [
                    {'name': 'aws', 'for': 'hosting', 'environment': 'production', 'secret': 'AWS_PROD_KEY'},
                    {'name': 'db', 'for': 'database', 'environment': 'staging', 'secret': 'DB_STAGING_URL'},
                ],
            }
        )
        mock.patch.dict(os.environ, {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z'}).start()
        self.addCleanup(mock.patch.stopall)
        self.out = []

    def log_lines(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def main(self):
        sh('git', '-C', str(self.root), 'fetch', '-q', 'origin')
        return sh('git', '-C', str(self.root), 'rev-parse', 'origin/main')

    def land(self, task):
        land(self.root, task)
        return self.main()

    def prod(self):
        r = sh('git', '-C', str(self.root), 'ls-remote', 'origin', 'refs/heads/prod')
        return r.split()[0] if r else ''

    def stage(self, sha=None):
        return release.staging(self.gh, self.cfg, self.root, sha or self.main(), out=self.out.append)

    def test_a_fetch_sent_elsewhere_stages_nothing_and_an_unreachable_github_is_not_guessed_at(self):
        self.land('T1')
        honest, said = self.gh.branch_sha, []
        self.gh.branch_sha = lambda name: 'e' * 40  # GitHub says main is something the fetch did not bring
        self.assertEqual(release.pass_once(self.gh, self.cfg, self.root, records=[], out=said.append), [])
        self.assertTrue(
            any('not what GitHub says main is' in s and 'a git setting may send the fetch elsewhere' in s for s in said)
        )
        self.assertEqual(self.log_lines(), [])  # staging_cmd did not run

        def down(name):
            raise release.FactoryError('GitHub did not answer')

        self.gh.branch_sha = down
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=said.append)
        self.assertEqual(self.log_lines(), [])
        self.gh.branch_sha = honest
        release.pass_once(self.gh, self.cfg, self.root, records=[], out=said.append)
        self.assertTrue(any(x.startswith('staging ') for x in self.log_lines()))  # the honest case runs

    def test_a_prod_fetched_from_elsewhere_is_not_promoted_over(self):
        first = self.verified('T1')
        self.promote(first)
        second = self.verified('T2')
        self.gh.branch_sha = lambda name: 'e' * 40 if name == 'prod' else None
        with self.assertRaises(release.Refused) as e:
            self.promote(second)
        self.assertIn('not what GitHub says prod is', str(e.exception))

    def verified(self, sha):
        sha = self.land(sha)
        self.assertEqual(self.stage(sha), 'verified')
        return sha

    def promote(self, sha, k=0, who='olive'):
        rec = {
            'item': 'release/%s/%d' % (sha[:12], k),
            'version': sha,
            'value': 'promote',
            'who': who,
            'at': '2030-01-01T09:00:00Z',
            'via': 'page',
        }
        result = release.promote(self.gh, self.cfg, self.root, rec, out=self.out.append)
        if result == 'released':  # a version that ran healthy once is healthy again after a rollback onto it
            with open(self.good, 'a') as f:
                f.write(sha + '\n')
        return result

    # --- T22

    def test_a_landing_with_a_passing_verify_is_marked_verified_on_that_version(self):
        sha = self.land('1')
        self.assertEqual(self.stage(sha), 'verified')
        st = self.gh.statuses(sha)[0]
        self.assertEqual((st['context'], st['state']), (release.STAGING, 'success'))
        self.assertEqual(self.log_lines()[-1], 'verify staging')
        self.assertIn('staging %s' % sha, self.log_lines()[0])

    def test_a_failing_verify_pauses_the_next_landing_and_a_later_version_that_verifies_clears_it(self):
        self.flag.unlink()
        sha = self.land('1')
        self.assertEqual(self.stage(sha), 'failed')
        held = release.paused(self.gh, self.cfg, self.root)
        self.assertNotIn(sha[:12], held)  # the owner reads what it holds, not a commit hash
        self.assertIn('the change for card 1', held)
        self.assertIn('paused', held)
        self.flag.write_text('')
        later = self.land('2')
        self.assertEqual(release.paused(self.gh, self.cfg, self.root), held)  # not cleared by a version nobody verified
        self.assertEqual(self.stage(later), 'verified')
        self.assertEqual(release.paused(self.gh, self.cfg, self.root), '')

    def test_the_failure_is_the_first_item_the_page_shows(self):
        self.flag.unlink()
        sha = self.land('1')
        self.stage(sha)
        self.assertIn('staging failed', release.page_notes(self.gh, self.cfg, self.root)[0])

    def test_staging_holds_no_production_secret_name_and_production_no_staging_one(self):
        sha = self.land('1')
        self.stage(sha)
        self.assertIn('prod_secret=none', self.log_lines()[0])
        self.assertNotIn(PROD_SECRET, self.log.read_text())
        env = release.step_env(self.cfg, 'staging', sha)
        self.assertNotIn('AWS_PROD_KEY', env)
        self.assertIn('DB_STAGING_URL', env)
        penv = release.step_env(self.cfg, 'production', sha)
        self.assertNotIn('DB_STAGING_URL', penv)

    def test_a_version_is_released_at_most_once(self):
        sha = self.land('1')
        self.stage(sha)
        n = len(self.log_lines())
        self.assertEqual(self.stage(sha), 'verified')
        self.assertEqual(len(self.log_lines()), n)

    def test_a_secret_that_cannot_be_read_fails_the_release_without_showing_anything(self):
        self.cfg['services'][1]['secret'] = 'NOT_STORED'
        sha = self.land('1')
        self.assertEqual(self.stage(sha), 'failed')
        self.assertIn('NOT_STORED', self.gh.statuses(sha)[0]['description'])
        self.assertEqual(self.log_lines(), [])

    def test_no_staging_command_means_nothing_is_released_and_nothing_pauses(self):
        del self.cfg['staging_cmd']
        sha = self.land('1')
        self.assertIsNone(self.stage(sha))
        self.assertEqual(release.paused(self.gh, self.cfg, self.root), '')

    # --- T23

    def test_a_promote_record_for_an_unverified_version_is_refused(self):
        sha = self.land('1')  # landed but never verified in staging
        with self.assertRaises(release.Refused) as e:
            self.promote(sha)
        self.assertIn('not verified in staging', str(e.exception))
        self.assertEqual(self.prod(), '')

    def test_a_promote_of_a_verified_version_moves_prod_forward_and_verifies(self):
        sha = self.verified('1')
        self.assertEqual(self.promote(sha), 'released')
        self.assertEqual(self.prod(), sha)
        self.assertTrue(any(x.startswith('production %s key=%s' % (sha, PROD_SECRET)) for x in self.log_lines()))
        self.assertEqual(self.gh.statuses(sha)[0]['context'], release.PRODUCTION)

    def test_a_failed_verify_with_no_data_change_rolls_back_and_says_so(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second, 0), 'rolled back')
        self.assertEqual(self.prod(), first)
        self.assertIn('rollback %s' % second, self.log_lines())
        st = self.gh.statuses(second)[0]
        self.assertEqual((st['context'], st['state']), (release.PRODUCTION, 'failure'))
        self.assertIn('rolled back', st['description'])
        self.assertIn('rolled back', release.page_notes(self.gh, self.cfg, self.root)[0])

    def test_a_failed_verify_in_a_range_with_a_data_change_does_not_roll_back_and_asks(self):
        first = self.verified('1')
        self.promote(first)
        commit(
            self.root,
            'docs/tasks/2/task.json',
            json.dumps({'id': '2', 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true', 'data_change': True}),
            1_800_000_000,
        )
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertEqual(self.prod(), second)
        self.assertNotIn('rollback %s' % second, self.log_lines())
        items = release.release_items(self.gh, self.cfg, self.root)
        choice = [i for i in items if '/choice/' in i['item']]
        self.assertEqual([(i['version'], i['values']) for i in choice], [(second, ['drop', 'hold'])])

    def test_a_release_that_is_not_recent_is_not_rolled_back(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        t0 = datetime(2030, 1, 1, 9, 0, tzinfo=timezone.utc)
        with mock.patch('sfk.release.now', side_effect=[t0, t0 + timedelta(minutes=31)]):
            self.assertEqual(self.promote(second), 'needs a choice')
        self.assertEqual(self.prod(), second)

    def stopped_release(self):
        """Production at `first`, then `second` promoted, failed its check, and could not be rolled back by itself."""
        first = self.verified('1')
        self.promote(first)
        commit(
            self.root,
            'docs/tasks/2/task.json',
            json.dumps({'id': '2', 'kind': 'behaviour', 'paths': ['src/'], 'accept': 'true', 'data_change': True}),
            1_800_000_000,
        )
        second = self.verified('2')
        self.flag.unlink()
        self.promote(second)
        return first, second

    def choice(self, sha, value):
        return {
            'item': approvals.item(
                'release',
                sha[:12],
                'choice',
                release.tries(self.gh, self.cfg, sha, release.PRODUCTION, 'needs a choice'),
            ),
            'version': sha,
            'value': value,
            'who': 'olive',
            'at': 'x',
            'via': 'page',
        }

    def test_the_owner_choice_to_hold_leaves_it_and_the_page_stops_asking(self):
        first, second = self.stopped_release()
        self.assertEqual(
            release.choose(self.gh, self.cfg, self.root, self.choice(second, 'hold'), out=self.out.append), 'kept'
        )
        self.assertEqual(self.prod(), second)
        self.assertEqual(
            [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']], []
        )
        with self.assertRaises(release.Refused):  # the choice was made: it is not asked again
            release.choose(self.gh, self.cfg, self.root, self.choice(second, 'drop'), out=self.out.append)

    def test_the_owner_choice_to_drop_rolls_back_to_the_version_the_status_remembers(self):
        first, second = self.stopped_release()
        self.assertEqual(
            release.choose(self.gh, self.cfg, self.root, self.choice(second, 'drop'), out=self.out.append),
            'rolled back',
        )
        self.assertEqual(self.prod(), first)

    def test_prod_never_moves_backwards_by_a_promote(self):
        first = self.verified('1')
        second = self.verified('2')
        self.promote(second)
        with self.assertRaises(release.Refused) as e:
            self.promote(first)
        self.assertIn('backwards', str(e.exception))
        self.assertEqual(self.prod(), second)

    def test_a_version_that_was_rolled_back_needs_a_new_record_to_be_promoted_again(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        self.promote(second, 0)
        self.flag.write_text('')
        items = [i for i in release.release_items(self.gh, self.cfg, self.root) if i['version'] == second]
        self.assertEqual(
            [i['item'] for i in items], ['release/%s/1' % second[:12]]
        )  # a new item: the old record cannot be reused
        with self.assertRaises(release.Refused):
            self.promote(second, 0)

    def test_the_rollback_count_is_read_from_github_so_a_replaced_machine_cannot_reuse_an_old_record(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        self.assertEqual(self.promote(second, 0), 'rolled back')
        self.flag.write_text('')
        shutil.rmtree(self.root / '.factory', ignore_errors=True)  # the machine's own files are gone
        with self.assertRaises(release.Refused) as e:
            self.promote(second, 0)
        self.assertIn('earlier release', str(e.exception))
        self.assertEqual(self.promote(second, 1), 'released')

    def test_with_no_verify_command_nothing_is_offered_and_prod_does_not_move(self):
        sha = self.verified('1')
        del self.cfg['verify_cmd']
        self.assertEqual(release.release_items(self.gh, self.cfg, self.root), [])
        with self.assertRaises(release.Refused):
            self.promote(sha)
        self.assertEqual(self.prod(), '')

    def test_a_rollback_whose_push_fails_still_asks_the_owner(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        sh('git', '-C', str(self.tmp / 'origin.git'), 'config', 'receive.denyNonFastForwards', 'true')
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertEqual(self.prod(), second)  # production is on the bad version, and the page says so
        st = self.gh.statuses(second)[0]
        self.assertIn('needs a choice', st['description'])
        self.assertTrue([i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']])

    def deployed_by_hand(self):
        """Production at `first`, `second` promoted and failing; the live service is one nobody released (someone
        deployed by hand), as `production_version_cmd` reads it."""
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        return first, second

    def test_a_rollback_does_not_run_the_deploy_command_when_the_live_version_is_not_the_released_one(self):
        first, second = self.deployed_by_hand()
        self.cfg['production_version_cmd'] = script('echo 1234567abcdef')  # not what the kit last released
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertNotIn('rollback ', '\n'.join(self.log_lines()))  # the deploy command for the older version never ran
        st = self.gh.statuses(second)[0]
        self.assertIn(release.MOVED, st['description'])
        self.assertIn('the live service shows 1234567abcde, not %s' % second[:12], self.out[-1])
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(item['values'], ['hold'])  # only what can work is offered

    def test_a_live_read_that_fails_or_prints_nothing_is_not_the_same_version(self):
        first, second = self.deployed_by_hand()
        self.cfg['production_version_cmd'] = script('exit 1')
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertNotIn('rollback ', '\n'.join(self.log_lines()))

    def test_with_no_way_to_read_the_live_version_the_rollback_waits_for_the_owners_yes_and_says_so_first(self):
        first, second = self.deployed_by_hand()
        self.cfg['production_version_cmd'] = ''
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertNotIn('rollback ', '\n'.join(self.log_lines()))  # not run by itself
        self.assertIn('production_version_cmd is not set', self.gh.statuses(second)[0]['description'])
        self.assertIn('the live version cannot be checked', self.out[-1])
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(item['values'], ['drop', 'hold'])  # the owner's drop is the typed yes
        self.out.clear()
        got = release.choose(
            self.gh, self.cfg, self.root, dict(item=item['item'], version=second, value='drop'), self.out.append
        )
        self.assertEqual(got, 'rolled back')
        self.assertIn('rollback %s' % second, '\n'.join(self.log_lines()))
        self.assertIn('rolling back on your yes', self.out[0])  # said before the command ran

    def test_removal_without_the_live_read_the_deploy_command_runs_over_what_someone_deployed(self):
        first, second = self.deployed_by_hand()
        self.cfg['production_version_cmd'] = script('echo 1234567abcdef')
        with mock.patch.object(release, 'live_moved', lambda *a: ''):
            self.assertEqual(self.promote(second), 'rolled back')  # what the check prevents

    def test_a_rollback_does_not_remove_a_change_someone_else_put_on_production(self):
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        self.flag.unlink()
        origin = str(self.tmp / 'origin.git')  # a third party advances production while the rollback command runs
        self.cfg['rollback_cmd'] = script(
            'g="git -C %s"; $g update-ref refs/heads/prod $($g commit-tree -p prod -m other prod^{tree})' % origin
        )
        self.assertEqual(self.promote(second), 'needs a choice')
        self.assertNotIn(self.prod(), (first, second))  # the other change is still on production
        st = self.gh.statuses(second)[0]
        self.assertIn("production moved on; rolling back would remove someone else's change", st['description'])
        self.assertIn(
            "production moved since this release; rolling back would remove someone else's change", self.out[-1]
        )
        self.assertTrue([i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']])

    def moved_before_the_rollback(self):
        """Production at `first`, `second` promoted; before the rollback is decided someone else advances production
        (the check of the release is where it happens here), and the check fails."""
        first = self.verified('1')
        self.promote(first)
        second = self.verified('2')
        origin = str(self.tmp / 'origin.git')
        self.cfg['verify_cmd'] = script(
            'g="git -C %s"; $g update-ref refs/heads/prod $($g commit-tree -p prod -m other prod^{tree}); exit 1'
            % origin
        )
        self.assertEqual(self.promote(second), 'needs a choice')
        return first, second

    def test_a_rollback_command_does_not_run_when_production_moved_before_it(self):
        first, second = self.moved_before_the_rollback()
        self.assertNotIn('rollback %s' % second, self.log_lines())  # the service was not rolled back under the change
        self.assertNotIn(self.prod(), (first, second))
        self.assertIn(release.MOVED, self.gh.statuses(second)[0]['description'])

    def test_after_production_moved_only_hold_is_offered_and_drop_is_refused_in_words(self):
        first, second = self.moved_before_the_rollback()
        (item,) = [i for i in release.release_items(self.gh, self.cfg, self.root) if '/choice/' in i['item']]
        self.assertEqual(item['values'], ['hold'])
        self.assertIn('roll the service back yourself', item['sentence'])
        with self.assertRaises(release.Refused) as c:
            release.choose(self.gh, self.cfg, self.root, self.choice(second, 'drop'), out=self.out.append)
        self.assertIn('only hold', str(c.exception))
        self.assertNotIn('rollback %s' % second, self.log_lines())
        self.assertEqual(
            release.choose(self.gh, self.cfg, self.root, self.choice(second, 'hold'), out=self.out.append), 'kept'
        )

    def test_only_an_owner_record_with_the_promote_value_is_acted_on(self):
        sha = self.verified('1')
        rec = {
            'item': 'release/%s/0' % sha[:12],
            'version': sha,
            'value': 'approve',
            'who': 'olive',
            'at': 'x',
            'via': 'page',
        }
        with self.assertRaises(release.Refused):
            release.promote(self.gh, self.cfg, self.root, rec, out=self.out.append)

    def test_with_no_production_command_promotion_is_refused_and_the_page_says_so(self):
        sha = self.verified('1')
        del self.cfg['production_cmd']
        with self.assertRaises(release.Refused) as e:
            self.promote(sha)
        self.assertIn('production is not set up yet', str(e.exception))
        self.assertEqual(self.prod(), '')
        self.assertEqual(release.release_items(self.gh, self.cfg, self.root), [])
        self.assertIn('production is not set up yet', release.page_notes(self.gh, self.cfg, self.root))

    def test_the_page_names_the_last_release(self):
        sha = self.verified('1')
        self.promote(sha)
        self.assertEqual(release.last(self.gh, self.cfg, self.root), {'main': sha, 'state': 'released'})


if __name__ == '__main__':
    unittest.main()


@slow
class MachinePass(unittest.TestCase):
    """The machine pass stages after landing, pauses landings on a failed staging, and shows it first on the page."""

    def setUp(self):
        self.flag = Path(tempfile.mkdtemp()) / 'ok'
        self.flag.write_text('')
        self.log = Path(tempfile.mkdtemp()) / 'log'
        self.prod_log = Path(tempfile.mkdtemp()) / 'prod'
        self.rules = {
            'test_cmd': 'true',
            'page_issue': 7,
            'staging_cmd': script('echo staged >> "%s"' % self.log),
            'verify_cmd': script('test -f "%s"' % self.flag),
            'production_cmd': script('echo prod >> "%s"' % self.prod_log),
        }
        mock.patch.dict(
            os.environ,
            {'FACTORY_SCAN_NO_LOCAL': '1', 'FACTORY_NOW': '2030-01-01T09:00:00Z', 'FACTORY_GRADE_WRAPPER': '["env"]'},
        ).start()
        self.addCleanup(mock.patch.stopall)
        self.start()

    def start(self):
        from test_mergejob import FEATURE, Project

        self.p = Project(self.rules, files=FEATURE)
        self.p.gh.add_issue(7, 'old', labels=('factory-page',), title='Page')

    def machine(self):
        from sfk import mergejob

        out = []
        for pr in self.p.gh.open_prs():  # the runner's tick has put its gates on each open head
            for ctx in ('factory/scan', 'factory/test'):
                if not self.p.gh.status_of(pr['head']['sha'], ctx):
                    self.p.gh.post_status(pr['head']['sha'], ctx, 'success', 'runner gate')
        lines = mergejob.machine_once(self.p.gh, self.p.cfg(), self.p.root, out=out.append)
        return lines, out

    def test_a_failed_staging_pauses_the_next_change_and_the_page_says_so_first(self):
        self.flag.unlink()
        self.machine()  # stages the newest main version: it fails
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        lines, _ = self.machine()
        self.assertEqual(len(lines), 1)
        self.assertIn('not run: staging failed', lines[0])
        self.assertNotIn('T1', self.p.landed())
        body = self.p.gh.issues_[7]['body']
        self.assertIn('staging failed', body)

    def test_a_failed_staging_is_page_data_so_the_html_page_and_the_issue_page_both_show_it_first(self):

        self.flag.unlink()
        self.machine()
        out = Path(tempfile.mkdtemp()) / 'site'
        pagerender.write_files(self.p.root, self.p.cfg(), self.p.gh, out)
        data = json.loads((out / 'page.json').read_text())
        self.assertIn('staging failed', data['notes'][0])
        html = (out / 'index.html').read_text()
        self.assertLess(html.index('staging failed'), html.index('<h2>Waiting for you</h2>'))
        self.assertIn(
            'staging failed',
            self.p.gh.issues_[7]['body'].split('## Waiting for the owner')[0] + self.p.gh.issues_[7]['body'],
        )

    def test_a_halted_merge_job_stops_staging_and_promotion_too(self):
        from sfk.common import merge_halt_file

        merge_halt_file(self.p.root).parent.mkdir(parents=True, exist_ok=True)
        merge_halt_file(self.p.root).write_text('main differs from the graded tree\n')
        self.machine()
        self.assertFalse(self.log.exists())  # no staging command ran

    def test_the_owners_promote_record_in_the_store_promotes_once_through_the_machine_pass(self):
        from sfk import approvals

        store = Path(tempfile.mkdtemp()) / 'records'
        self.rules.update(approval_store=str(store), owners=['olive'])
        self.start()
        self.machine()  # stages the newest main version
        offered = [i for i in release.release_items(self.p.gh, self.p.cfg(), self.p.root) if i['values'] == ['promote']]
        self.assertEqual(len(offered), 1)
        rec = {
            'item': offered[0]['item'],
            'version': offered[0]['version'],
            'value': 'promote',
            'who': 'olive',
            'at': '2030-01-01T09:00:00Z',
            'via': 'page',
        }
        approvals.Store(store).put(rec)
        self.machine()
        self.assertEqual(
            sh('git', '-C', str(self.p.root), 'ls-remote', 'origin', 'refs/heads/prod').split()[0],
            offered[0]['version'],
        )
        n = len(self.prod_log.read_text().split())
        self.machine()  # the record was applied: nothing is promoted twice
        self.assertEqual(len(self.prod_log.read_text().split()), n)

    def test_a_verified_main_lets_the_next_change_land_and_stages_again_after_it(self):
        self.p.pr('T1', {'src/feature.txt': 'done\n'})
        self.machine()
        self.assertIn('T1', self.p.landed())
        self.assertTrue(self.log.exists())  # and staging ran for the main version after the landing
