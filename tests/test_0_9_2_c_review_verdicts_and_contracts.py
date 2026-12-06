"""0.9.2, track C: what a review's change request must name, how many rejected candidates a task may have, and the goal
contract of a plan. DESIGN ONLY: the product code is not written. Every test of a rule not built yet is marked
`expectedFailure` with the item it belongs to (docs/program/BUILD-0.9.2-C.md); the controls (what holds today, and must
still hold) are plain tests. When an item is built its mark comes off in the same change. The builder's read-back
(P3a-readback) is not in 0.9.2: its tests are not here.

Blocker line, as designed: `Blocker: <id> <evidence> actual: <...> expected: <...>`. The id is a served `R-n` or a
consumed `<task>#<k>`. The evidence is `<file>:<line>` (the file among the pull request's changed files, any line), or
`trace:<check or acceptance test on this head>` / `journey:<public step>` (no line), or `<file>:<line>` in an unchanged
file with a consumed `<task>#<k>` (an inherited defect: the card is held, no round for the builder). When the changed
files are unknown, any `<file>:<line>` is accepted (fail closed)."""

import copy
import unittest
from pathlib import Path

import test_plan as tp
import test_runner as tr

import fake  # noqa: F401  (puts scripts/ on the path)
from fake import CFG, FakeGitHub
from sfk import flow, mergejob, plan

CARD = '## Goal\nexport\n\n## Acceptance\n- csv\n\n## Spec\ndo it\n'
CHECK = 'Factory check: build_checker'
HEAD = 'b' * 40
SERVED = {'R-1': 'h1', 'task:goal': 'h2'}  # what `reqs` gives a card of a wave task that serves R-1
TAIL = ' actual: the header row is dropped expected: the header row is kept'


def said(text):
    return '%s\n%s' % (CHECK, text)


def blocker(id_, evidence):
    return said('Blocker: %s %s%s' % (id_, evidence, TAIL))


class Review(unittest.TestCase):
    """A build card at the review stage, one reviewer account, the head `HEAD` with `app.py` changed."""

    def setUp(self):
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.gh.add_issue(1, CARD, labels=('factory', 'stage/review'))
        self.gh.land_spec(1)
        self.pr = self.gh.open_pr(1, head=HEAD)
        self.gh.pushed[HEAD] = {'app.py': 'x'}
        self.gh.set_checks(HEAD)

    def facts(self, reqs=SERVED):
        return flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me, reqs=lambda issue: dict(reqs))

    def decide(self, reqs=SERVED, state=None, changed='as read', extra=None):
        f = self.facts(reqs)
        f['state'] = dict(f['state'], **(state or {}))
        if changed != 'as read':
            f['active_files'] = changed  # None: the files are not known (300 or more)
        f.update(extra or {})  # facts the build adds: check conclusions, consumed paths, line counts
        return flow.decide(f, self.cfg)

    def asks(self, body, who='bot-review'):
        self.gh.review(self.pr, who, 'CHANGES_REQUESTED', body)

    def sent_back(self, d):
        return d['stage'] == 'build' and d['run'] == 'builder'

    def lands(self, d):
        return (d['stage'], d['waiting']) == ('human', 'merge')


class AChangeRequestNamesABlocker(Review):
    """P2 (F9, KI-78): on for everyone. A change request counts only when it names a blocker."""

    # ---- controls: what holds today and must still hold, one for each valid form of a blocker
    def test_control_a_requirement_the_card_serves_with_a_file_and_a_line_sends_the_card_back(self):
        self.asks(blocker('R-1', 'app.py:12'))
        self.assertTrue(self.sent_back(self.decide()))

    def test_control_any_line_of_a_changed_file_counts_also_one_in_an_untouched_region(self):
        for line in (1, 9999):
            self.asks(blocker('R-1', 'app.py:%d' % line))
            self.assertTrue(self.sent_back(self.decide()), line)

    def test_control_a_trace_of_a_check_that_did_not_succeed_sends_the_card_back(self):
        self.asks(blocker('R-1', 'trace:lint'))
        self.assertTrue(self.sent_back(self.decide(extra={'check_conclusions': {'lint': 'failure', 'ci': 'success'}})))

    def test_control_a_predecessor_guarantee_the_card_consumes_sends_the_card_back(self):
        self.asks(blocker('A#1', 'app.py:12'))
        self.assertTrue(self.sent_back(self.decide(reqs=dict(SERVED, **{'depends:A': 'h3'}))))

    def test_control_when_the_changed_files_are_not_known_any_file_and_line_counts(self):
        self.asks(blocker('R-1', 'elsewhere.py:3'))  # 300 files or more: the list is None, and fails closed
        self.assertTrue(self.sent_back(self.decide(changed=None)))

    def test_control_an_approval_is_not_a_change_request(self):
        self.gh.review(self.pr, 'bot-review', 'APPROVED', CHECK)
        self.assertTrue(self.lands(self.decide()))

    def test_control_the_parser_reads_a_bullet_a_lower_case_label_and_a_crlf_body(self):
        line = 'Blocker: R-1 app.py:12' + TAIL
        for body in ('- ' + line, line.replace('Blocker', 'blocker'), line + '\r\nmore words\r\n'):
            self.asks(said(body))
            self.assertTrue(self.sent_back(self.decide()), repr(body))

    # ---- negative: a review that names no valid blocker is a third state, never an approval, and spends no round
    def test_a_change_request_of_style_remarks_is_not_sent_back_and_is_not_an_approval(self):
        self.asks(said('- rename the variable x to rows\n- prefer a list comprehension'))
        d = self.decide()
        self.assertFalse(self.sent_back(d), d)
        self.assertFalse(self.lands(d), d)  # GitHub's own standing change request blocks the merge: not "lands"
        self.assertEqual(d.get('bump'), None)  # no attempt, no round

    def test_the_same_reviewer_is_run_once_more_and_asked_to_name_a_blocker_or_approve(self):
        self.asks(said('- rename the variable x to rows'))
        d = self.decide()
        self.assertEqual(d['run'], 'build_checker')
        self.assertIn('name a valid Blocker line or approve', d['note'])

    def test_a_second_change_request_with_no_blocker_goes_to_the_owner(self):
        self.asks(said('- rename the variable x to rows'))
        d = self.decide(state={'advisory_asked': [HEAD]})  # the first was asked already, on this head
        self.assertEqual(d['stage'], 'human')
        self.assertIn('names no blocker', d['note'])

    def test_the_remarks_of_such_a_review_are_kept_as_advisory(self):
        self.asks(said('- rename the variable x to rows'))
        self.assertEqual(self.decide().get('advisory'), ['rename the variable x to rows'])

    def test_control_the_merge_job_never_counts_a_change_request_as_an_approval(self):
        self.asks(said('- rename the variable x to rows'))
        self.assertNotIn('bot-review', mergejob.approvers(self.gh.reviews(self.pr['number']), HEAD))
        self.gh.review(self.pr, 'bot-review', 'APPROVED', CHECK)  # the rerun's new review supersedes the request
        self.assertIn('bot-review', mergejob.approvers(self.gh.reviews(self.pr['number']), HEAD))

    def test_control_the_runner_never_dismisses_a_change_request_by_itself(self):
        self.asks(said('- rename the variable x to rows'))
        self.decide()
        flow.decide(self.facts(), self.cfg)
        self.assertEqual([e for e in self.gh.log if e[0] == 'dismiss'], [])

    def test_the_owner_accepting_a_nameless_request_dismisses_the_agents_request_and_never_a_persons(self):
        self.gh.prot = {
            'required_approving_review_count': 1,
            'dismiss_stale_reviews': False,
        }  # one approval, no change request
        self.asks(said('- rename the variable x to rows'))  # the agent reviewer's
        self.asks("a person's native review\n- prefer a list comprehension", who='a-person')
        flow.accept_advisory(self.gh, self.cfg, self.pr['number'], agents=['bot-review'])  # the owner's `accept`
        states = {r['user']['login']: r['state'] for r in self.gh.reviews(self.pr['number'])}
        self.assertEqual(states['bot-review'], 'DISMISSED')
        self.assertEqual(states['a-person'], 'CHANGES_REQUESTED')  # a person's is never dismissed by the kit

    def test_a_blocker_needs_an_actual_and_an_expected(self):
        self.asks(said('Blocker: R-1 app.py:12 the export is wrong'))
        self.assertFalse(self.sent_back(self.decide()))

    # ---- adversarial: the words alone decide nothing
    def test_an_invented_requirement_id_is_refused_as_a_blocker(self):
        self.asks(blocker('R-99', 'app.py:12'))
        self.assertFalse(self.sent_back(self.decide()))

    def test_an_active_requirement_the_card_does_not_serve_is_refused_as_a_blocker(self):
        self.asks(blocker('R-2', 'app.py:12'))
        self.assertFalse(self.sent_back(self.decide(reqs={'R-1': 'h1'})))  # R-2 is on the plan, not on this card

    def test_a_retired_or_gone_requirement_is_refused_as_a_blocker(self):
        for state in ('retired', 'gone'):
            self.asks(blocker('R-1', 'app.py:12'))
            self.assertFalse(self.sent_back(self.decide(reqs={'R-1': state})), state)

    def test_a_signature_key_that_is_not_a_requirement_is_refused_as_an_id(self):
        # Track A adds task:* keys and `_v` to the signature; the served set is the `R-n` keys and nothing else
        reqs = {'R-1': 'h1', '_v': 2, 'task:goal': 'h2', 'name:x': 'h3'}
        for id_ in ('_v', 'task:goal', 'name:x', 'depends:A'):
            self.asks(blocker(id_, 'app.py:12'))
            self.assertFalse(self.sent_back(self.decide(reqs=reqs)), id_)

    def test_a_file_the_pull_request_does_not_change_is_refused_when_no_predecessor_is_named(self):
        self.asks(blocker('R-1', 'other.py:3'))
        self.assertFalse(self.sent_back(self.decide()))

    def test_line_zero_and_a_line_that_is_not_a_number_are_refused(self):
        for evidence in ('app.py:0', 'app.py:-3', 'app.py:x', 'app.py:'):
            self.asks(blocker('R-1', evidence))
            self.assertFalse(self.sent_back(self.decide()), evidence)

    def test_a_trace_that_does_not_exist_on_this_head_or_that_succeeded_is_refused(self):
        seen = {'check_conclusions': {'lint': 'failure', 'ci': 'success'}}
        for evidence in ('trace:no-such-check', 'trace:ci', 'trace:'):  # a passing check shows no fault
            self.asks(blocker('R-1', evidence))
            self.assertFalse(self.sent_back(self.decide(extra=seen)), evidence)

    def test_a_journey_is_no_blocker_it_is_advisory_and_flagged_to_the_owner(self):
        self.asks(blocker('R-1', 'journey:open the exported file'))
        d = self.decide()
        self.assertFalse(self.sent_back(d), d)
        self.assertEqual(d.get('flags'), ['1 journey cited, shown to the owner'])

    def test_loud_words_without_an_id_decide_nothing(self):
        self.asks(said('CRITICAL BLOCKER!!! app.py:1 must fix before merge'))
        self.assertFalse(self.sent_back(self.decide()))

    def test_a_blocker_line_inside_a_quote_or_an_unclosed_fence_is_not_read(self):
        line = 'Blocker: R-1 app.py:12' + TAIL
        for body in ('> ' + line, '```\n' + line, 'text\n```\nsample\n' + line + '\n(no closing fence)'):
            self.asks(said(body))
            self.assertFalse(self.sent_back(self.decide()), body)

    def test_only_the_first_twenty_lines_are_read(self):
        lines = ['Blocker: R-99 app.py:1' + TAIL] * 20 + ['Blocker: R-1 app.py:12' + TAIL]
        self.asks(said('\n'.join(lines)))
        self.assertFalse(self.sent_back(self.decide()))  # the valid one is the 21st

    def test_an_acceptance_line_of_a_predecessor_the_card_does_not_consume_is_refused(self):
        self.asks(blocker('B#1', 'app.py:12'))
        self.assertFalse(self.sent_back(self.decide(reqs=dict(SERVED, **{'depends:A': 'h3'}))))  # it consumes A

    # ---- an inherited defect: held, never approved, the owner told, no round for this builder; and it costs something
    INHERITED = {'consumed_paths': {'A': ['caller.py']}, 'file_lines': {'caller.py': 100}}

    def inherited(self, evidence='caller.py:30', extra=None, state=None):
        self.asks(blocker('A#1', evidence))
        reqs = dict(SERVED, **{'depends:A': 'h3'})
        return self.decide(reqs=reqs, extra=dict(self.INHERITED, **(extra or {})), state=state)

    def test_a_defect_in_an_unchanged_caller_with_a_consumed_predecessor_holds_the_card_and_tells_the_owner(self):
        d = self.inherited()
        self.assertEqual(d['stage'], 'human')
        self.assertIn('caused by A#1, found at %s' % HEAD[:12], d['note'])
        self.assertEqual(d.get('bump'), 'rounds')  # one rejected head, counted as a verdict: no attempt of the builder
        self.assertFalse(self.lands(d))  # never approved

    def test_an_invented_file_a_file_outside_the_predecessors_paths_and_a_line_past_the_end_do_not_hold(self):
        for evidence, extra in (
            ('invented.py:3', None),  # the file does not exist at the head
            ('other.py:3', {'file_lines': {'other.py': 50}}),  # exists, but not among A's paths
            ('caller.py:101', None),  # past the end of a 100-line file
        ):
            d = self.inherited(evidence, extra)
            self.assertNotEqual(d.get('held'), 'inherited', evidence)
            self.assertEqual(d['run'], 'build_checker', evidence)  # an advisory: the reviewer is asked once more

    def test_a_hold_is_written_once_for_a_head_and_a_guarantee_and_counts_as_a_verdict(self):
        first = self.inherited()
        self.assertEqual(first.get('hold'), (HEAD, 'A#1'))  # the ledger line `Factory hold: <head> A#1`
        self.gh.say(1, self.gh.me, 'Factory hold: %s A#1' % HEAD)
        again = self.inherited()
        self.assertEqual(again['stage'], 'human')  # still held
        self.assertIsNone(again.get('hold'))  # but not written, so not counted, twice

    def test_an_unchanged_file_with_no_consumed_predecessor_is_not_a_blocker(self):
        self.asks(blocker('R-1', 'caller.py:30'))
        self.assertFalse(self.sent_back(self.decide(extra=self.INHERITED)))

    # ---- the owner's accept ends: the head is not asked again
    def test_accept_is_offered_for_the_nameless_request_hold(self):
        state = {'parked': 'build', 'parked_from': 'build', 'parked_why': 'advisory'}
        self.assertIn('accept', flow.allowed_choices(state, CFG))  # today `accept` is a plan park's choice only

    def test_after_accept_the_card_goes_on_and_the_same_head_is_never_asked_again(self):
        self.asks(said('- rename the variable x to rows'))
        self.gh.dismiss_reviews(
            self.pr['number'], 'the owner accepted it', who='bot-review', states=('CHANGES_REQUESTED',)
        )  # what accept does
        self.gh.say(
            1, self.gh.me, 'Factory advisory: accepted %s' % HEAD
        )  # in the runner's ledger, not the state comment
        d = self.decide()
        self.assertNotEqual(d['run'], 'build_checker')  # not asked again
        self.assertTrue(self.lands(d), d)  # the next step: the owner's merge wait

    def test_the_short_manifest_check_takes_an_unknown_file_list_as_not_short(self):
        # 300 files or more: `active_files` is None, and `sorted(None)` raised in `short_manifest`
        self.assertFalse(flow.short_manifest('small', ['a.py'], ['a.py'], [], self.cfg, None, 'T'))

    # ---- the shared function: the merge job reads reviews with the same arguments
    def test_the_merge_job_and_the_runner_read_one_review_one_way(self):
        self.asks(said('- prefer a list comprehension'))
        reviews = self.gh.reviews(self.pr['number'])
        got = flow.review_state(reviews, HEAD, (), 'check', served={'R-1'}, changed={'app.py'})
        self.assertEqual(got, {'bot-review': 'advisory'})  # a third state, not 'approved' and not 'changes'
        self.assertNotIn('bot-review', mergejob.approvers(reviews, HEAD, served={'R-1'}, changed={'app.py'}))


class RunnerWorld(unittest.TestCase):
    """The runner end to end (test_runner's world): the old limits apply, and a passing card never parks at two."""

    setUp = tr.RunnerTest.setUp
    ticks = tr.RunnerTest.ticks
    person_merges_specs = tr.RunnerTest.person_merges_specs
    failing = tr.RunnerTest.failing

    def rejecting(self):
        """A world whose builder pushes a new head every pass and whose checker asks for changes on every head."""
        self.gh = FakeGitHub()
        self.cfg = copy.deepcopy(CFG)
        self.gh.add_issue(1, tr.CARD)
        self.gh.land_spec(1)
        w = tr.World(self.gh)
        w.behave['builder'] = lambda text: w._push(w.n(), spec=False) and self.touch()
        w.behave['build_checker'] = lambda t: (
            self.gh.review(self.gh.prs[-1], 'bot-review', 'CHANGES_REQUESTED', blocker('R-1', 'app.py:1')) or True
        )
        return w

    def touch(self):  # the head changes app.py, the file the blocker line names
        self.gh.pushed[self.gh.prs[-1]['head']['sha']] = {'app.py': 'x'}
        return True

    def state(self):
        return flow.facts(self.gh, self.cfg, self.gh.issue(1), self.gh.me)['state']

    def test_control_the_old_limits_apply(self):
        w = self.rejecting()
        self.ticks(w, 20)
        self.assertEqual(w.ran.count('build_checker'), 4)  # today: three rounds, then the other family's head too

    def test_control_a_passing_plain_card_and_a_passing_risky_card_do_not_park_at_two(self):
        for labels in (('factory',), ('factory', 'risk/security')):
            self.gh = FakeGitHub()
            self.cfg = copy.deepcopy(CFG)
            self.gh.add_issue(1, tr.CARD, labels=labels)
            self.gh.land_spec(1)
            self.ticks(tr.World(self.gh), 12)
            self.assertNotIn('review verdicts', ' '.join(c['body'] for c in self.gh.comments_.get(1, [])), labels)


class APlanStatesItsGoalContract(unittest.TestCase):
    """P3a: from the first plan change of a project with no landed build, or of a project whose requirement file already
    holds `## Goal contract` (the owner's opt-in), the requirement file holds that section with `Prohibited outcome:`,
    `Environment:`, `Final observer:` and `Deciding observation:` (what the final observer sees that decides pass or
    fail); `Number:` is optional and, when present, holds a digit. Read from main, so that only a contract that came
    through an owner-approved plan change counts. A project with a landed build and no section is untouched."""

    CONTRACT = (
        '\n## Goal contract\n- Prohibited outcome: an export that drops a row\n- Environment: a laptop, no network\n'
        '- Final observer: the owner opens the file in a spreadsheet\n'
        '- Deciding observation: the sheet shows every row of the report and the header\n'
    )

    def problems(self, requirement, **kw):
        return plan.check(tp.plan_dir(**{'docs/plan/requirement.md': requirement}), **kw)

    def asked_for(self, requirement, **kw):
        """The check as `plan open`, `plan check` and the plan card's gate make it: `contract=True` (the queue's pass
        does not pass it)."""
        return self.problems(requirement, contract=True, **kw)

    def test_control_a_plan_whose_requirement_file_has_no_contract_passes_today(self):
        self.assertEqual(self.problems(tp.BARE), [])

    def test_a_new_project_with_no_landed_build_and_no_contract_is_refused_in_one_plain_sentence(self):
        got = self.asked_for(tp.BARE)
        self.assertTrue(any('Add a "## Goal contract" section to docs/plan/requirement.md' in p for p in got), got)

    def test_an_empty_a_whitespace_only_and_a_heading_only_requirement_file_are_refused_for_a_new_project(self):
        for text in ('', ' \n\t\n', '# Requirement\n'):
            self.assertTrue(any('goal contract' in p.lower() for p in self.asked_for(text)), repr(text))

    def test_each_required_line_is_needed_and_the_number_is_not(self):
        for gone in ('Prohibited outcome', 'Environment', 'Final observer', 'Deciding observation'):
            text = tp.BARE + ''.join(x + '\n' for x in self.CONTRACT.splitlines() if gone not in x)
            self.assertTrue(any(gone in p for p in self.asked_for(text)), gone)

    def test_control_a_complete_contract_with_no_number_passes(self):
        self.assertEqual(self.problems(tp.BARE + self.CONTRACT), [])

    def test_a_number_that_is_present_holds_a_digit(self):
        for value in ('fast', 'as quick as possible'):
            text = tp.BARE + self.CONTRACT + '- Number: %s\n' % value
            self.assertTrue(any('Number' in p for p in self.asked_for(text)), repr(value))
        self.assertEqual(self.asked_for(tp.BARE + self.CONTRACT + '- Number: 10,000 rows\n'), [])

    def test_an_empty_or_placeholder_line_does_not_count(self):
        for value in ('', 'TBD', '<write it>', 'none', 'n/a', '-'):
            text = tp.BARE + self.CONTRACT.replace('a laptop, no network', value)
            self.assertTrue(any('Environment' in p for p in self.asked_for(text)), repr(value))

    def test_a_contract_in_the_prd_or_in_a_fence_is_none(self):
        prd = tp.PRD + self.CONTRACT
        root = tp.plan_dir(**{plan.PRD: prd, 'docs/plan/requirement.md': tp.BARE})
        self.assertTrue(any('goal contract' in p.lower() for p in plan.check(root, contract=True)))
        fenced = tp.BARE + '\n```\n' + self.CONTRACT + '\n```\n'
        self.assertTrue(any('goal contract' in p.lower() for p in self.asked_for(fenced)))

    def test_a_plan_that_adds_the_heading_is_held_to_all_its_lines_even_with_a_landed_build(self):
        half = tp.BARE + '\n## Goal contract\n- Environment: a laptop\n'
        got = self.asked_for(half, project='existing')
        self.assertTrue(any('Prohibited outcome' in p for p in got), got)

    def test_the_template_carries_the_section(self):
        text = (Path(__file__).resolve().parent.parent / 'templates' / 'plan' / 'requirement.md').read_text()
        self.assertIn('## Goal contract', text)


class TheQueuePassNeverAsksForTheContract(unittest.TestCase):
    """P3a, sibling: `queue.plan_in_use_problems` runs `plan.check` on main every pass, and a problem in a `.md` file
    opens no card. `started` means a build landed, not that cards exist: a main with waves and open cards and nothing
    merged yet is "not started", so the queue's pass must not ask (`contract` is off unless an entry passes it)."""

    def main(self, landed):
        from repo_helpers import Project

        p = Project(
            files={
                plan.REQUIREMENT: tp.BARE,
                plan.PRD: tp.PRD,
                'docs/plan/wave-1.json': tp.GOOD,
                'README.md': tp.README,
                'app.py': 'x\n',
            }
        )
        if landed:  # a task planned (its manifest on main), then a build of it landed
            p.main_commit('plan the task', {'docs/tasks/A/task.json': '{}\n'})
            p.main_commit('Build A\n\nTask: A', {'app.py': 'y\n'})
        return p

    def asked(self, landed, project):
        from sfk import queue

        p = self.main(landed)
        return [x for x in queue.plan_in_use_problems(p.root, dict(p.cfg(), project=project)) if 'oal contract' in x]

    def test_control_the_queue_pass_on_a_main_with_waves_and_no_landed_build_asks_nothing_and_must_keep_so(self):
        self.assertEqual(self.asked(landed=False, project='new'), [])  # its cards open, today and after the build

    def test_control_the_queue_pass_on_a_main_with_a_landed_build_asks_nothing(self):
        self.assertEqual(self.asked(landed=True, project='existing'), [])

    def test_plan_check_of_a_new_project_asks_when_it_is_told_to(self):
        p = self.main(landed=False)
        got = plan.check(p.root, ref='refs/remotes/origin/main', project='new', contract=True)
        self.assertTrue(any('goal contract' in x.lower() for x in got), got)


class TheBuildSkillTellsTheBuilderToNameABlockingAssumption(unittest.TestCase):
    """In 0.9.2 the builder's read-back is a line of the build skill (zero core lines); the run itself is 0.9.3."""

    def test_the_build_skill_says_to_stop_and_name_an_assumption_that_blocks(self):
        text = (Path(__file__).resolve().parent.parent / 'skills' / 'flow' / 'build.md').read_text()
        self.assertIn('if an assumption blocks you, stop and name it on the card before writing code', text)


if __name__ == '__main__':
    unittest.main()
