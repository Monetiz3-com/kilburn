"""docs/ARCHITECTURE.md is held to the code: the files its picture names exist, the sides and accounts are `ROLES`, the
local files are the ones the kit ignores, the relay's requests are the relay's, and each arrow of a card's picture is
made by a real card."""

import inspect
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from fake import CFG, FakeGitHub
from sfk import common, flow, mergejob, plan, relay, runner, sandbox

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / 'docs' / 'ARCHITECTURE.md').read_text()
CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'


def part(title):
    m = re.search(r'^## %s.*?$' % re.escape(title), TEXT, re.M)
    body = TEXT[m.end() :]
    end = re.search(r'^## ', body, re.M)
    return body[: end.start()] if end else body


def mermaid(text):
    return re.search(r'```mermaid\n(.*?)```', text, re.S)[1]


def rows(text, after='|'):
    out = []
    for line in text.splitlines():
        cells = [c.strip().strip('`') for c in line.strip().strip('|').split('|')]
        if line.startswith('|') and not set(cells[0]) <= set('-: '):
            out.append(cells)
    return out[1:]  # without the header


class TheParts(unittest.TestCase):
    def test_every_file_the_picture_names_exists(self):
        names = re.findall(r'\b([a-z_]+)\.py\b', mermaid(part('The parts')))
        self.assertGreater(len(names), 8)
        for name in names:
            self.assertTrue((ROOT / 'scripts' / 'sfk' / (name + '.py')).is_file(), name)

    def test_the_commands_the_loops_table_names_are_commands(self):
        from test_commands_doc import commands

        for word in ('run', 'machine'):
            self.assertIn(word, commands())
        loops = part('The two loops')
        self.assertIn('`factory run`', loops)
        self.assertIn('`factory machine --once` or `--loop`', loops)
        self.assertTrue(callable(runner.loop) and callable(mergejob.machine_once))

    def test_the_contexts_each_loop_is_said_to_write_are_the_codes(self):
        loops = part('The two loops')
        for ctx in (
            flow.GRADER,
            mergejob.REVIEW,
            mergejob.MERGE,
            mergejob.MAIN,
            'factory/staging',
            'factory/production',
        ):
            self.assertIn(ctx.split('/')[1], loops)
        self.assertIn('.factory/runner.lock', loops)


class TheChecksPaths(unittest.TestCase):
    def test_the_two_values_are_the_settings_and_each_picks_the_account_the_page_says(self):
        self.assertEqual(common.ALLOWED['checks_on'], ['runner', 'machine'])
        section = part('The two paths for checks')
        for value in common.ALLOWED['checks_on']:
            self.assertIn('| `%s` |' % value, section)
        cfg = dict(CFG, accounts=dict(CFG['accounts'], merger='bot-merge'))
        self.assertEqual(flow.gate_login(dict(cfg, checks_on='runner'), 'the-runner'), 'the-runner')
        self.assertEqual(flow.gate_login(dict(cfg, checks_on='machine'), 'the-runner'), 'bot-merge')


class TheSides(unittest.TestCase):
    def test_the_table_of_roles_is_roles(self):
        got = {r[0]: (r[1], r[2]) for r in rows(part('The two model sides').split('| Role', 1)[1].join(['| Role', '']))}
        want = {role: (side, account) for role, (side, account) in common.ROLES.items()}
        self.assertEqual(got, want)


class WhereStateLives(unittest.TestCase):
    def test_the_local_files_are_the_ones_the_kit_ignores(self):
        section = part('Where state lives').split('| Path', 1)[1]
        listed = [r[0] for r in rows('| Path' + section) if r[0] and not r[0].startswith('Path')]
        self.assertEqual(sorted(listed), sorted(plan.IGNORE))

    def test_no_local_file_is_where_a_cards_state_is_read_from(self):
        # the runner reads a card's state from its comments, whatever is or is not on this computer
        gh = FakeGitHub()
        gh.add_issue(1, CARD, labels=('factory', 'stage/build'))
        gh.say(1, gh.me, 'Factory state\n<!-- factory-state {"fails": 1, "ledger": 1} -->')
        _, state = flow.read_state(gh.comments(1), gh.me)
        self.assertEqual(state['fails'], 1)


class TheGuard(unittest.TestCase):
    def test_the_severities_and_the_runtimes_are_the_codes(self):
        section = part('The guard and the container')
        for word in ('halt', 'block', 'observe'):
            self.assertIn('`%s`' % word, section)
        self.assertEqual(common.ALLOWED['hook_mode'], ['enforce', 'observe'])
        self.assertIn('real', section)
        self.assertEqual(sandbox.RUNTIMES, ('none', 'docker', 'podman'))


class TheRelay(unittest.TestCase):
    def test_the_requests_are_the_ones_the_relay_serves(self):
        listed = [r[0] for r in rows(part('The relay').split('| Request', 1)[1].join(['| Request', '']))]
        self.assertEqual(sorted(listed), ['api', 'model', 'pr', 'push', 'review', 'whoami'])
        for op in listed:
            self.assertRegex(Path(relay.__file__).read_text(), r"['\"]%s['\"]" % op)
        client = (ROOT / 'scripts' / 'sfk' / 'relay_client.py').read_text()
        for op in listed:
            if op != 'model':  # the model request is made by the client's `run`, through a loopback listener
                self.assertIn("'%s'" % op, client)


class ACardsStates(unittest.TestCase):
    def facts(self, gh):
        return flow.decide(flow.facts(gh, CFG, gh.issue(1), gh.me), CFG)

    def card(self, stage, spec=True, body=CARD):
        gh = FakeGitHub()
        gh.add_issue(1, body, labels=('factory', 'stage/' + stage))
        if spec:
            gh.land_spec(1)
        return gh

    def test_the_states_of_the_picture_are_the_stages(self):
        diagram = mermaid(part("A card's states"))
        names = set(re.findall(r'([a-z]+) -->', diagram)) | set(re.findall(r'--> ([a-z]+)', diagram))
        self.assertEqual(names, set(common.STAGES))

    def test_every_arrow_of_the_picture_is_in_the_table_and_the_table_has_no_other(self):
        diagram = mermaid(part("A card's states"))
        arrows = {(a, b) for a, b in re.findall(r'^\s+([a-z]+) --> ([a-z]+):', diagram, re.M)}
        said = set()
        for cells in rows(part("A card's states").split('| Arrow', 1)[1].join(['| Arrow', ''])):
            frm, to = cells[0].split(' to ')
            for dest in to.split(', '):
                said.add((frm, dest))
        self.assertEqual(arrows, said)

    def test_intake_goes_to_spec_or_to_a_person(self):
        self.assertEqual(self.facts(self.card('intake', False))['stage'], 'spec')
        self.assertEqual(self.facts(self.card('intake', False, '## Goal\nx\n'))['stage'], 'human')

    def test_spec_goes_to_build_when_the_spec_landed(self):
        self.assertEqual(self.facts(self.card('spec'))['stage'], 'build')

    def test_build_goes_to_gate_with_an_open_ready_pull_request_and_not_with_a_draft(self):
        gh = self.card('build')
        gh.open_pr(1)
        self.assertEqual(self.facts(gh)['stage'], 'gate')
        gh = self.card('build')
        gh.open_pr(1, draft=True)
        self.assertEqual((self.facts(gh)['stage'], self.facts(gh)['run']), ('build', 'builder'))

    def test_gate_goes_to_review_with_passing_checks_and_back_to_build_with_failing_ones(self):
        gh = self.card('gate')
        pr = gh.open_pr(1)
        gh.set_checks(pr['head']['sha'])
        self.assertEqual(self.facts(gh)['stage'], 'review')
        gh = self.card('gate')
        pr = gh.open_pr(1)
        gh.set_checks(pr['head']['sha'], 'failure')
        self.assertEqual(self.facts(gh)['stage'], 'build')

    def test_review_goes_to_a_person_once_the_exact_head_is_reviewed(self):
        gh = self.card('review')
        pr = gh.open_pr(1)
        gh.set_checks(pr['head']['sha'])
        gh.review(pr, 'bot-review', 'APPROVED')
        self.assertEqual(self.facts(gh)['stage'], 'human')

    def test_a_person_merging_ends_the_card_and_an_agent_merging_sends_it_to_a_person(self):
        gh = self.card('human')
        gh.merge(gh.open_pr(1), 'a-person')
        self.assertEqual(self.facts(gh)['stage'], 'done')
        gh = self.card('human')
        gh.merge(gh.open_pr(1), 'bot-build')
        self.assertEqual(self.facts(gh)['stage'], 'human')

    def test_a_side_out_of_attempts_is_parked_and_a_release_names_the_stage_it_goes_back_to(self):
        self.assertTrue(flow.out_of_attempts({'fails': CFG['max_failures']}, 1, CFG, 'build'))
        self.assertTrue(flow.out_of_attempts({'rounds': CFG['max_review_rounds']}, 1, CFG, 'build'))
        self.assertEqual(sorted(flow.SIDES), ['build', 'spec'])
        self.assertIn('back to %s', Path(runner.__file__).read_text())


class PlanCheckMemo(unittest.TestCase):
    def test_the_answer_is_kept_in_the_work_folder_and_a_stopped_checkout_is_swept_after_an_hour(self):
        from sfk import queue

        source = inspect.getsource(queue.plan_in_use_problems)
        text = ' '.join(TEXT.split())
        for code, said in (
            ("'.factory' / 'work' / 'plan-check.json'", '`.factory/work/plan-check.json`'),
            ("prefix='plan-'", '`.factory/work/plan-*`'),
            ('> 3600', 'once it is an hour old'),
            ("'key': key", "the commit of main, the kit's own code and the settings"),
        ):
            self.assertIn(code, source)
            self.assertIn(said, text)


class GitCommandsTakeTurns(unittest.TestCase):
    def test_the_kits_git_commands_hold_a_thread_lock_and_a_lock_file_and_the_page_says_so(self):
        import threading

        from sfk import common

        self.assertIsInstance(common.GIT_LOCK, type(threading.Lock()))
        source = inspect.getsource(common._git_run)
        self.assertIn('with GIT_LOCK', source)
        self.assertIn("'factory-git.lock'", source)
        text = ' '.join(TEXT.split())
        self.assertIn("the kit's git commands take turns in a project's one copy", text)
        self.assertIn("a lock file in the project's git folder (`factory-git.lock`)", text)


if __name__ == '__main__':
    unittest.main()
