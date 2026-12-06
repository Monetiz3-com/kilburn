"""THE WHOLE ADOPTION of a half-built project, through the real command line (the harness of
`test_the_whole_first_day.py`: the kit's own `factory.py` as a child, GitHub the only thing replaced, the model tools
scripted stand-ins).

The project (`firstday_shapes.half_built`): a Python service and a TypeScript front; a ROADMAP.md of twenty tasks, two
of them "done" and not there; a CLAUDE.md and an AGENTS.md that contradict each other; a workflow on a timer that
merges every open pull request; three open pull requests of an old agent and one of a person. The owner's chat is
Codex; the arrangement is the default one (Claude Code builds, Codex reviews), no cloud tool on the path.

The walk, in order: set-up in place (practice), the four pull requests, install, adopt (its settings merged), the map,
the old plan (look, take under its heading, the evidence: one verdict whose quoted line is not there is refused, then
the right ones), a requirement and a Master PRD with a trace, one wave of one area, its plan change checked (by Claude)
and landed, the card of the wave from its spec to "approved, lands after the cut-over" in observe mode, then the
cut-over one step at a time (the timer workflow and the old agent's pull requests block it until handled; the person's
pull request never does), and, after it, the approved change lands.

At each step the owner sees plain words: the tests quote what is printed. A mark (`known_fault`) whose test passes is
stale: remove it. Not driven: a real GitHub (a double stands in), the real tools (scripted), containers, the approvals'
signed click (the owner types the practice line), a second computer, the old process's own checks on the old pull
requests, a conflict between the old agents' pull requests and the factory's."""

import json
import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_days as days
import firstday_shapes as shapes
from firstday_steps import ANSWERS, ONE_FAMILY, TYPED_PRACTICE, TheDay, properties

from helpers import need_openssl, needs_sockets

OLD_PRS = (2, 3, 4)  # the old agent's pull requests
PERSON = 5  # the person's
PLAN = 7  # the plan change
SPEC = 8  # the card's spec


@properties
@needs_sockets
class TheWholeAdoption(TheDay):
    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.half_built_day(r)
        d.scripted_agent(codex_guard=True)
        days.advance(d, rounds=10, r=r)  # the plan lands (observe mode), the card's spec is approved and waits
        cls.observe_page = d.on_github('page_body')
        cls.observe_prs = d.on_github('prs_state')
        cls.observe_status = d.run('status')
        cls.said = []
        cls.cutover_done = days.cutover_through(d, cls.said)
        for _ in range(8):
            d.run('run', '--once')
            d.run('machine', '--once')
        cls.after_prs = d.on_github('prs_state')
        cls.after_page = d.on_github('page_body')
        cls.plan_reviews = d.on_github('reviews_of', PLAN)
        cls.refusals = [x.out for x in cls.said if 'is not true yet' in x.out]

    def merged(self, prs, number):
        return [p for p in prs if p[0] == number and p[3] == 'closed' and p[4]]

    # ---- set-up, in place
    def test_set_up_stays_in_place_and_opens_the_settings_change(self):
        out = self.r['setup'].out
        self.holds(
            'opened the settings pull request' in out,
            'set-up in place opens the settings pull request',
            self.tail(self.r['setup']),
        )
        gone = [n for n in self.day.told_to_keep if not (self.day.project / n).is_file()]
        self.holds(not gone, "set-up leaves the project's own files", 'missing: %s' % gone)

    def test_set_up_says_the_timed_workflow_merges_by_itself_and_hides_the_two_instruction_files(self):
        out = self.r['setup'].out
        self.holds(
            'its own merge process on a timer (the workflow auto-merge.yml merges by itself)' in out,
            'set-up names the timed workflow that merges',
            self.tail(self.r['setup']),
        )
        self.holds(
            "Hidden from the factory's agents: AGENTS.md, CLAUDE.md" in out,
            "the two contradicting instruction files are hidden from the factory's agents, and named",
            self.tail(self.r['setup']),
        )

    # ---- adopt, the map, the old plan
    def test_adopt_counts_the_four_open_changes_as_not_ours_and_leaves_them_alone(self):
        out = self.r['adopt'].out
        self.holds(
            '4 open pull requests (4 not ours, left alone)' in out,
            'adopt: the four are left alone',
            self.tail(self.r['adopt']),
        )
        self.holds(
            'opened the settings pull request' in out,
            'adopt proposes its measures in a settings change',
            self.tail(self.r['adopt']),
        )

    def test_the_map_names_both_areas_and_both_languages(self):
        out = self.r['map show'].out
        self.holds(
            'Python' in out and 'TypeScript' in out and '| web |' in out and '| root |' in out,
            'the map names the areas and the languages',
            self.tail(self.r['map show']),
        )

    def test_the_old_plan_is_found_taken_under_its_heading_and_kept(self):
        self.holds(
            'ROADMAP.md' in self.r['oldplan look'].out,
            'oldplan look names the roadmap',
            self.tail(self.r['oldplan look']),
        )
        out = self.r['oldplan take'].out
        self.holds(
            '20 rows, 13 taken, 7 left' in out and 'Proposed, not approved' in out,
            'oldplan take reads the twenty tasks under their heading and says they are only proposed',
            self.tail(self.r['oldplan take']),
        )

    def test_a_verdict_whose_quoted_line_is_not_there_is_refused_in_words_and_nothing_is_stored(self):
        r = self.r['evidence wrong']
        self.holds(
            r.code == 1 and 'T-06' in r.out and 'shop/invoices.py' in r.out and 'Nothing was stored' in r.out,
            'a wrong "exists" is refused with its task and its file, and nothing is stored',
            self.tail(r),
        )
        right = self.r['evidence']
        self.holds(
            right.code == 0 and 'Already there: 2 task(s)' in right.out and 'T-04 (nothing yet)' in right.out,
            'the right verdicts are kept: two tasks already there, the one said done that is not there is first work',
            self.tail(right),
        )

    # ---- the plan, and its change
    def test_the_plan_is_traced_checked_and_opened_as_a_change(self):
        check = self.r['plan check']
        self.holds(check.code == 0 and 'plan check: ok' in check.out, 'plan check passes', self.tail(check))
        self.holds(
            'R-1 is partly there' in check.out and 'R-2 leaves the area root' in check.out,
            'plan check says what the trace shows: what is partly there, what leaves its area to no task',
            self.tail(check),
        )
        self.holds(
            'opened card #501' in self.r['plan open'].out,
            'the plan is opened as a change',
            self.tail(self.r['plan open']),
        )

    def test_the_plan_change_is_checked_by_claude_the_side_that_is_not_the_chats(self):
        marks = [r['body'] for r in self.plan_reviews if 'family=claude' in r.get('body', '')]
        self.holds(
            marks and marks[0].startswith('Factory check: plan_checker family=claude'),
            'the plan change is checked by Claude, with the marker the guard demands',
            repr([r.get('body', '')[:60] for r in self.plan_reviews]),
        )

    # ---- observe mode
    def test_in_observe_mode_the_old_changes_are_not_run_and_the_approved_card_waits_for_the_cut_over(self):
        page = self.observe_page
        self.holds(
            'approved change ready; lands after the cut-over' not in page,
            "the factory's own spec change is not said to wait for the cut-over (it is not the old queue's)",
            page[:800],
        )
        self.holds(
            'Observing only: change #%d would have passed. The old process still decides what lands.' % SPEC in page,
            'the page says what the factory would have done and that the old process decides',
            page[:800],
        )
        open_ = [p[0] for p in self.observe_prs if p[3] == 'open']
        self.holds(
            set(OLD_PRS + (PERSON, SPEC)) <= set(open_),
            'nothing of the old process, and not the approved change, is landed before the cut-over',
            'open: %s' % open_,
        )
        machine = self.r['machine 0'].out
        self.holds(
            all('#%d not run: not created by the factory' % n in machine for n in OLD_PRS + (PERSON,)),
            'the machine says it leaves the old changes alone, each by number',
            machine[-600:],
        )

    # ---- the cut-over
    def test_the_cut_over_is_refused_by_the_timed_workflow_that_merges_and_names_it(self):
        first = self.refusals[0]
        self.holds(
            'step 1 is not true yet' in first and 'auto-merge.yml' in first and 'on a timer' in first,
            'the first refusal names the timed workflow and what to do about it',
            first[-500:],
        )

    def test_the_cut_over_is_refused_by_the_old_agents_changes_and_not_by_the_persons(self):
        text = ' '.join(self.refusals)
        self.holds(
            'labelled agent-ready: #2, #3, #4' in text and 'still have open changes: #2, #3, #4' in text,
            "the old queue's label and the old agent's open changes are named, by number",
            text[-600:],
        )
        self.holds(
            '#%d' % PERSON not in text,
            "the person's pull request never blocks the cut-over, and is never named as blocking",
            text[-600:],
        )

    def test_the_refusals_of_the_first_steps_say_the_way_back(self):
        early = [x for x in self.said if re.search(r'step [123] is not true yet', x.out)]
        self.holds(len(early) == 3, 'three refusals come before the version is written down', '%d' % len(early))
        for x in early:
            self.holds(
                'The way back, if anything goes wrong' in x.out,
                'a refusal of the first steps says the way back',
                x.out[-500:],
            )

    def test_every_refusal_says_the_way_back(self):
        for x in self.said:
            if 'is not true yet' in x.out:
                self.holds(
                    'The way back, if anything goes wrong' in x.out, 'each refusal says the way back', x.out[-500:]
                )

    def test_the_end_of_the_cut_over_is_said(self):
        self.holds(self.cutover_done, 'the cut-over reaches its end', self.tail(self.said[-1]))
        self.holds(
            'every step is done; the factory lands changes' in self.said[-1].out,
            'the end is said in words',
            self.tail(self.said[-1]),
        )

    def test_the_cut_over_goes_one_checked_step_at_a_time(self):
        steps = re.findall(r'cutover: step (\d) done', ' '.join(x.out for x in self.said))
        self.holds(
            steps == [str(n) for n in range(1, 9)],
            'steps 1 to 8 are done in order, once each',
            'steps done: %s' % steps,
        )

    # ---- after the cut-over
    def test_after_the_cut_over_the_approved_change_lands_and_the_persons_change_does_not(self):
        self.holds(
            self.merged(self.after_prs, SPEC) and self.merged(self.after_prs, SPEC)[0][4] == 'bot-merge',
            "the approved change lands, by the checks machine's account",
            'pull requests: %s' % [p[:5] for p in self.after_prs],
        )
        person = [p for p in self.after_prs if p[0] == PERSON]
        self.holds(
            person and person[0][3] == 'open',
            "the person's pull request is not touched",
            'pull requests: %s' % [p[:5] for p in self.after_prs],
        )
        old = [p for p in self.after_prs if p[0] in OLD_PRS and p[3] == 'open']
        self.holds(not old, "the old agents' changes are closed, not landed", 'open: %s' % old)

    def test_the_page_after_the_cut_over_no_longer_says_it_is_only_observing(self):
        self.holds(
            'lands after the cut-over' not in self.after_page and 'Observing only' not in self.after_page,
            'after the cut-over the page no longer waits for it',
            self.after_page[:600],
        )

    def test_the_old_files_are_kept_to_the_end(self):
        self.holds(
            'Traceback' not in ' '.join(x.out for x in self.said), 'no command of the cut-over shows a traceback', ''
        )
        gone = [n for n in self.day.told_to_keep if not (self.day.project / n).is_file()]
        self.holds(not gone, "the project's own source and tests are still there", 'missing: %s' % gone)


@needs_sockets
class TheOldAgentsNamedAsAList(TheDay):
    """A chat writes the old agents' logins as a list in the answers file, as the settings table says (a list of
    text): set-up must keep a list, or say it did not understand."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.half_built()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        answers = dict(
            ANSWERS,
            project='existing',
            tool='codex',
            builder_model='claude',
            reviewer_model='gpt',
            test_cmd=days.CHECK_CMD,
        )
        answers.update(old_agent_accounts=[days.OLD_AGENT], old_queue_label='agent-ready')
        typed = [x for x in TYPED_PRACTICE if x != ONE_FAMILY] + [(r'Write exactly this line', 'n')] * 2
        cls.setup = d.run('setup', answers=answers, typed=typed, limit=240, tty=True)
        d.merge(1)
        cls.config = json.loads((d.project / '.factory' / 'config.json').read_text())

    def test_the_old_agents_are_kept_as_the_list_that_was_given(self):
        self.holds(
            self.config.get('old_agent_accounts') == [days.OLD_AGENT],
            'the old agents named in the answers file are the old agents of the settings',
            'old_agent_accounts is %r' % (self.config.get('old_agent_accounts'),),
        )


if __name__ == '__main__':
    unittest.main()
