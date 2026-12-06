"""THE WHOLE ADOPTION OF A LARGE HALF-BUILT PROJECT (the slow set): the project of `test_the_whole_adoption.py` with
twenty thousand tracked files more in hundreds of folders, four hundred code files that talk about a deploy window, a
`package.json` whose scripts hold a test and `db:*` commands, a stand-in `aws` on the path, and four open pull requests
of a person. The harness is the one of `test_the_whole_first_day.py`.

The walk: set-up in practice (the reach question is asked because a cloud tool is on the path: the owner answers no and
types the words; the deploy question: no, and the typed words), the settings merged, doctor, install, adopt, the map,
the old plan (look, take, evidence), the plan written and opened with the names said yes to, one card to observe mode,
the cut-over with the three typed "there is none" (label, workflow, agents) and the steps one at a time, the approved
change landing after it, and the uninstall listing in under thirty seconds. At each step the tests quote the plain
words, and the seconds each command took are bounded by what is said here.

The second class makes the deploy scan too small for the project (`FACTORY_SCAN_BYTES` lowered): set-up asks for the
owner's own check, typed ("I have checked: nothing here goes live"), and keeps it "partly read". Not driven: a real
project of this size, a machine other than this one, the page's own time to load.
A mark (`known_fault`) whose test passes is stale: remove it."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

import firstday_days as days
from firstday_steps import TheDay, properties

from helpers import need_openssl, needs_sockets

SCALE = 20000  # tracked files more than the small half-built project holds
BOUND = 900  # seconds one command may take at this scale
PERSONS = (2, 3, 4, 5)  # the four open pull requests of a person
PLAN, SPEC = 7, 8


@properties
@slow
@needs_sockets
class TheLargeAdoption(TheDay):
    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = d = days.large_day(r, scale=SCALE)
        d.scripted_agent(codex_guard=True)
        days.advance(d, rounds=10, r=r)  # the plan lands, the card's spec is approved and waits (observe mode)
        cls.observe_page = d.on_github('page_body')
        cls.observe_prs = d.on_github('prs_state')
        cls.said = days.cutover_large(d, r)
        for _ in range(8):
            d.run('run', '--once')
            d.run('machine', '--once')
        cls.after_prs = d.on_github('prs_state')
        days.timed(r, 'uninstall', d, 'fresh', 'uninstall', readonly=True, limit=60)

    # ---- set-up
    def test_set_up_asks_the_reach_question_because_a_cloud_tool_is_on_the_path_and_keeps_the_typed_words(self):
        out = self.r['setup'].out
        self.holds(
            'I found the cloud tools aws' in out and 'Can any command of this project' in out,
            'set-up names the cloud tool it found and asks whether a command can change anything there',
            self.tail(self.r['setup']),
        )
        self.holds(
            'type its name (no, nothing here reaches a cloud)' in out and 'opened the settings pull request' in out,
            'the typed reach no is asked for and set-up reaches its end',
            self.tail(self.r['setup']),
        )

    def test_set_up_says_what_it_will_run_before_the_tests_and_which_package_scripts_an_agent_may_run(self):
        out = self.r['setup'].out
        self.holds(
            'a fresh copy of your project needs its packages installed first, so I will run npm install' in out,
            'set-up says it will install the packages first',
            self.tail(self.r['setup']),
        )
        self.holds(
            'not db:migrate, db:seed' in out,
            'set-up says an agent runs the test script and not the database scripts, by name',
            self.tail(self.r['setup']),
        )

    def test_doctor_after_the_merge_has_no_problem(self):
        d = self.r['doctor']
        problems = [x for x in d.out.split('\n') if x.startswith('PROBLEM')]
        self.holds(
            d.code == 0 and not problems and 'Doctor found nothing that needs you.' in d.out,
            'doctor finds nothing that needs you after the settings are merged',
            self.tail(d),
        )

    # ---- adopt, the map, the old plan
    def test_adopt_leaves_the_four_open_changes_alone(self):
        out = self.r['adopt'].out
        self.holds(
            '4 open pull requests (4 not ours, left alone)' in out,
            'adopt: the four are left alone',
            self.tail(self.r['adopt']),
        )

    def test_the_map_counts_the_files_of_the_large_project_and_names_its_parts(self):
        out = self.r['map show'].out
        self.holds(
            re.search(r'Of its [\d,]{6,} files', out) and '| data |' in out and '| lib |' in out,
            'the map counts more than twenty thousand files and names the data and the code folder',
            self.tail(self.r['map show']),
        )

    def test_the_old_plan_is_read_and_kept(self):
        self.holds(
            'ROADMAP.md' in self.r['oldplan look'].out,
            'oldplan look names the roadmap',
            self.tail(self.r['oldplan look']),
        )
        self.holds(
            'Proposed, not approved' in self.r['oldplan take'].out,
            'oldplan take says the plan is only proposed',
            self.tail(self.r['oldplan take']),
        )
        self.holds(self.r['evidence'].code == 0, 'the evidence is kept', self.tail(self.r['evidence']))

    # ---- the plan, the names, the card
    def test_the_names_asked_are_said_yes_to_and_the_plan_is_opened(self):
        self.holds(
            'names --yes' in self.r['plan open 1'].out,
            'plan open asks for the yes to the names',
            self.tail(self.r['plan open 1']),
        )
        self.holds(
            'Said yes to' in self.r['names'].out and 'opened card #501' in self.r['plan open'].out,
            'the yes is taken, and the plan is opened as a change',
            self.tail(self.r['plan open']),
        )

    def test_in_observe_mode_the_persons_changes_are_left_alone_and_the_specs_change_is_not_said_to_wait(self):
        page = self.observe_page
        self.holds(
            'approved change ready; lands after the cut-over' not in page,
            "the factory's own spec change is not said to wait for the cut-over (it is not the old queue's)",
            page[:800],
        )
        open_ = {p[0] for p in self.observe_prs if p[3] == 'open'}
        self.holds(
            set(PERSONS + (SPEC,)) <= open_,
            'nothing but the plan has landed before the cut-over',
            'open: %s' % sorted(open_),
        )

    # ---- the cut-over
    def test_the_cut_over_takes_the_three_typed_nones_in_the_owners_words(self):
        label, workflow, agents = self.said[:3]
        for x in (label, workflow, agents):
            self.holds(x.code == 0, 'the owner says there is none, typed, and it is taken', self.tail(x))
        self.holds('there is no old label' in label.out, 'the owner types "there is no old label"', self.tail(label))
        self.holds(
            'there is no old workflow' in workflow.out,
            'the owner types "there is no old workflow"',
            self.tail(workflow),
        )
        self.holds(
            'there is no old agents' in agents.out, 'the owner types "there is no old agents"', self.tail(agents)
        )
        steps = ' '.join(x.out for x in self.said)
        self.holds(
            'and you said there is none' in steps,
            'the steps say it was the owner who said there is none',
            steps[-600:],
        )

    def test_the_cut_over_goes_one_step_at_a_time_to_its_end_and_the_approved_change_lands(self):
        steps = re.findall(r'cutover: step (\d) done', ' '.join(x.out for x in self.said))
        self.holds(
            steps == [str(n) for n in range(1, 9)],
            'steps 1 to 8 are done in order, once each',
            'steps done: %s' % steps,
        )
        self.holds(self.r['cutover done'], 'the cut-over reaches its end', self.tail(self.said[-1]))
        landed = [p for p in self.after_prs if p[0] == SPEC and p[3] == 'closed' and p[4] == 'bot-merge']
        self.holds(landed, 'the approved change lands after the cut-over', '%s' % [p[:5] for p in self.after_prs])
        persons = [p for p in self.after_prs if p[0] in PERSONS and p[3] != 'open']
        self.holds(not persons, "the persons' pull requests are not touched", '%s' % persons)

    # ---- the uninstall, and the seconds
    def test_the_uninstall_lists_in_under_thirty_seconds(self):
        u = self.r['uninstall']
        self.holds(
            u.code == 0 and u.seconds < 30,
            'fresh uninstall lists what the day made in under 30 seconds',
            '%.1f s' % u.seconds,
        )
        self.holds('Nothing was removed' in u.out, 'the uninstall listing says it removed nothing', self.tail(u))

    def test_the_seconds_of_each_step_are_printed(self):
        rows = sorted(((v, k[:-8]) for k, v in self.r.items() if k.endswith(' seconds')), reverse=True)
        print('\nseconds of each step at %d more files: %s' % (SCALE, ', '.join('%s %.0f' % (k, v) for v, k in rows)))
        self.holds(rows, 'the steps are timed', '')

    def test_every_step_ends_in_the_bound_of_this_scale(self):
        slow = {k[:-8]: round(v) for k, v in self.r.items() if k.endswith(' seconds') and v >= BOUND}
        self.holds(not slow, 'each command of the walk ends in %d seconds' % BOUND, 'too slow: %s' % slow)


@properties
@slow
@needs_sockets
class TheCutScanAndTheOwnersVouch(TheDay):
    """The deploy scan is smaller than the project (FACTORY_SCAN_BYTES lowered), a cloud tool is on the path: set-up
    cannot say nothing goes live, so it asks the owner to type the check as their own (the vouch), and asks the reach
    question; both typed, the owner's check is kept "partly read" and set-up reaches its end."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        cls.r = r = {}
        cls.day = days.large_day(r, scale=2000, cut=True)

    def test_set_up_says_the_scan_is_smaller_than_the_project_and_asks_for_the_owners_own_check(self):
        out = self.r['setup'].out
        self.holds(
            re.search(r'larger than the scan reads \(it read \d+ of the \d+ files', out)
            and 'larger than the scan reads' in out
            and 'I have checked: nothing here goes live' in out
            and 'kept as "partly read"' in out,
            'set-up says how much the scan read, asks for the typed check, and says it is kept as partly read',
            self.tail(self.r['setup']),
        )

    def test_set_up_with_both_typed_checks_reaches_its_end_and_keeps_the_note_partly_read(self):
        out = self.r['setup'].out
        self.holds(
            self.r['setup'].code == 0 and 'opened the settings pull request' in out and 'marked partly read' in out,
            'set-up with both checks typed opens the settings pull request and says the no is partly read',
            self.tail(self.r['setup']),
        )

    def test_doctor_after_the_merge_says_partly_read_and_has_no_problem(self):
        d = self.r.get('doctor')
        self.holds(
            d is not None
            and d.code == 0
            and not [x for x in d.out.split('\n') if x.startswith('PROBLEM')]
            and 'partly read' in d.out,
            'doctor after the merge: partly read, no problem',
            self.tail(d) if d is not None else 'there was no merge: set-up wrote nothing',
        )


if __name__ == '__main__':
    unittest.main()
