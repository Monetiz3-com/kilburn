"""THE WHOLE FIRST DAY on a clean small existing project, in practice mode, from the look to the end of the day: the
look,
set-up at a terminal with an answers file, the settings pull request merged, the cut-over and `protect`, `install` for
both tools, `doctor`, a tiny plan (`plan check`, `plan open`), the queue, the runner and the checks machine for one
pass, the page and the status, `pause`, `resume`, `halt`, `comeback`, `drill`, a second look after set-up landed, and
`fresh uninstall` with one undo. How the walk is built, and what it replaces, is in `test_the_whole_first_day.py`;
the coverage table there says which steps of docs/FIRST-DAY.md each walk drives.
A mark (`known_fault`) whose test passes is stale: remove it."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_days as days
import firstday_shapes as shapes
from firstday_steps import (
    ANSWERS,
    LOOK,
    NOTE,
    NOTE_FILE,
    NOTE_LINE,
    TYPED_PRACTICE,
    YES,
    TheDay,
    lines,
    properties,
    says,
    the_plan,
)

from helpers import need_openssl, needs_sockets

OWNER = {'tty': True}  # the owner's own commands are typed at a terminal


@properties
@needs_sockets
class TheCleanSmallProject(TheDay):
    """A clean small existing project, the whole of the first day."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.clean_small()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.kept = kept
        cls.r = r = {}
        r['look'] = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True)
        r['chat yes'] = d.run('fresh', '--yes', answers={'new_repo': 'no'})
        r['yes follows'] = d.run('fresh', '--yes', *the_plan(r['look']), answers={'new_repo': 'no'}, **OWNER)
        cls.before = firstday.tree(d.project)
        r['setup'] = d.run('setup', answers=dict(ANSWERS, project='existing'), typed=TYPED_PRACTICE, limit=240, **OWNER)
        r['show'] = d.run('comeback', '--show', readonly=True)
        d.merge(1)  # the owner merges the settings pull request on GitHub, and pulls main
        r['show merged'] = d.run('comeback', '--show', readonly=True)
        d.store_tokens()  # and has stored each account's token where the settings name it
        r['protect old'] = d.run('protect', readonly=True)
        days.none_said(d)
        r['cutover 1'] = d.run('cutover', typed=[(r'type its name', 'cutover')], **OWNER)
        d.merge(2)
        r['cutover 2'] = d.run('cutover', typed=[(r'type its name', 'cutover')], **OWNER)
        r['protect dry'] = d.run('protect', readonly=True)
        r['protect'] = d.run('protect', '--apply')
        d.merge(3)
        r['cutover 3'] = d.run('cutover', typed=[(r'type its name', 'cutover')], **OWNER)
        r['install claude'] = d.run('install', '--tool', 'claude-code')
        r['install codex'] = d.run('install', '--tool', 'codex')
        r['doctor'] = d.run('doctor')
        days.tiny_plan(d)
        r['plan check'] = d.run('plan', 'check')
        r['plan open 1'] = d.run('plan', 'open')
        digest = re.search(r'names --yes (\w+)', r['plan open 1'].out)
        if digest:  # the owner is asked to say yes to names: says it, then opens again
            r['names'] = d.run(
                'names', '--yes', digest.group(1) if digest else 'none', typed=[(r'type its name', 'yes')], **OWNER
            )
            r['plan open'] = d.run('plan', 'open')
        else:  # nothing was asked: the first open opened the plan
            r['plan open'] = r['plan open 1']
        r['queue'] = d.run('queue')
        r['run'] = d.run('run', '--once')
        r['git status after run'] = firstday.git(d.project, 'status', '--short')
        r['machine'] = d.run('machine', '--once')
        r['status'] = d.run('status')
        r['page'] = d.run('page')
        r['pause'] = d.run('pause', **OWNER)
        r['resume all'] = d.run('resume', typed=[(r'type its name', 'resume')], **OWNER)
        r['roster paused'] = d.run('roster')
        r['resume card'] = d.run('resume', 'card', '3', typed=[(r'type its name', 'resume')], **OWNER)
        r['halt'] = d.run('halt', **OWNER)
        r['resume halt'] = d.run('resume', typed=[(r'type its name', 'resume')], **OWNER)
        r['run after resume'] = d.run('run', '--once')
        r['drill'] = d.run('drill', readonly=True, **OWNER)
        r['comeback'] = d.run(
            'comeback',
            '--call',
            'practice mode on a small project',
            '--next',
            'merge the plan',
            '--tool',
            'claude',
            **OWNER,
        )
        r['show 2'] = d.run('comeback', '--show', readonly=True)
        r['look 2'] = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True)
        r['uninstall'] = d.run('fresh', 'uninstall')

    # ---- the look, and what the look says to do next
    def test_the_look_reads_a_clean_project_and_stays_where_it_is(self):
        out = self.r['look'].out
        self.holds('What I would do: Stay where the project is' in out, says(LOOK), self.tail(self.r['look']))

    def test_the_look_says_a_next_step_that_works(self):
        nxt = lines(self.r['look'].out, 'Next:')[0]
        self.holds(
            'factory setup' in nxt and 'run the look again' in nxt and '--plan' not in nxt,
            says(YES),
            'the look said "%s": no settings are on this project, so it names set-up first and no plan that set-up '
            'would change' % nxt,
        )
        self.holds(
            'No settings are on this project yet' in self.r['yes follows'].out,
            says(YES),
            'and the yes before set-up says why it waits: %s' % self.tail(self.r['yes follows']),
        )

    # ---- set-up
    def test_set_up_at_a_terminal_runs_to_its_end_and_opens_the_pull_request(self):
        r = self.r['setup']
        self.holds(
            r.code == 0,
            'set-up, at a terminal, with an answers file, in practice mode, runs to its real end',
            self.tail(r),
        )
        self.holds(
            'opened the settings pull request #1' in r.out, 'set-up opens the settings pull request', self.tail(r)
        )

    def test_set_up_leaves_the_owners_files_and_writes_the_note_for_tomorrow(self):
        gone = [n for n in self.kept if not (self.day.project / n).is_file()]
        self.holds(
            not gone,
            'set-up leaves alone "your source code, your tests, your build files, your workflows"',
            'missing: %s' % gone,
        )
        note = self.day.project / '.factory' / 'work' / 'handover' / 'project.next.md'
        self.holds(note.is_file(), says(NOTE_FILE), 'no %s after set-up' % note.relative_to(self.day.project))
        shown = self.r['show merged']
        self.holds('Note for the next chat' in shown.out, says(NOTE), self.tail(shown))

    def test_comeback_show_shows_the_note_right_after_set_up(self):
        shown = self.r['show']
        self.holds('Note for the next chat' in shown.out, says(NOTE), self.tail(shown))

    def test_every_file_set_up_names_at_its_end_exists(self):
        found = [t for tag, t in self.r['setup'].problems if tag == 'missing file' and 'for-whoever' in t]
        self.holds(not found, 'a sentence names only a file that exists', '; '.join(found))

    # ---- merging, the cut-over, protection
    def test_main_is_not_protected_before_the_cut_over_and_the_refusal_says_what_to_do(self):
        r = self.r['protect old']
        self.holds(
            r.code == 1 and 'cut-over' in r.out, 'protect on an existing project waits for the cut-over', self.tail(r)
        )

    def test_the_cut_over_refusals_each_say_a_step_that_works(self):
        one, two, three = (self.r['cutover %d' % n] for n in (1, 2, 3))
        self.holds(
            'opened the settings pull request #2' in one.out, 'the cut-over opens the settings change', self.tail(one)
        )
        self.holds(
            'step 7 done' in two.out and 'step 8 is not true yet' in two.out,
            'after the merge, step 7 is done',
            self.tail(two),
        )
        self.holds(three.code == 0, 'after protect, the cut-over goes on', self.tail(three))

    def test_protect_lists_what_it_would_set_and_then_sets_it(self):
        self.holds(
            self.r['protect dry'].code == 0 and 'factory/review' in self.r['protect dry'].out,
            'protect without --apply lists the rules',
            self.tail(self.r['protect dry']),
        )
        self.holds('protected main' in self.r['protect'].out, 'protect --apply sets them', self.tail(self.r['protect']))

    # ---- install and doctor
    def test_install_writes_the_skills_for_both_tools(self):
        for name in ('install claude', 'install codex'):
            self.holds(
                self.r[name].code == 0 and '20 written' in self.r[name].out,
                "install puts the kit's skills into the tool",
                self.tail(self.r[name]),
            )

    def test_doctor_after_install_has_no_problem_the_day_itself_made(self):
        bad = self.problem_lines(self.r['doctor'])
        self.holds(
            not bad,
            'doctor prints no PROBLEM line after set-up, protect and install',
            '; '.join(b[:120] for b in bad[:3]),
        )

    # ---- the plan
    def test_a_tiny_plan_checks_and_opens(self):
        self.holds(
            self.r['plan check'].code == 0 and 'plan check: ok' in self.r['plan check'].out,
            'a plan with no placeholder checks',
            self.tail(self.r['plan check']),
        )
        self.holds(
            'opened card' in self.r['plan open'].out,
            'plan open makes the plan a change',
            self.tail(self.r['plan open']),
        )

    def test_the_words_the_owner_says_yes_to_are_not_the_plans_own_headings(self):
        asked = lines(self.r['plan open 1'].out, 'refused: Words and links to say yes to')
        self.holds(not asked, 'plan open on a tiny plan goes on', '; '.join(asked))

    # ---- the runner, the machine, the page
    def test_the_queue_the_runner_and_the_machine_each_do_one_pass(self):
        for name in ('queue', 'run', 'machine', 'status', 'page'):
            self.holds(self.r[name].code == 0, 'the %s command runs' % name, self.tail(self.r[name]))
        page = self.r['page']
        wrote = re.search(r'factory page (written|unchanged)', page.out)
        self.holds(wrote, 'page writes the status page', self.tail(page))

    def test_the_kits_own_files_never_show_in_the_owners_git_status(self):
        shown = [x for x in self.r['git status after run'].split('\n') if '.factory/' in x]
        self.holds(
            not shown,
            'set-up adds lines to .gitignore "so the factory\'s own working files are never saved by mistake"',
            'git status shows %s' % shown,
        )

    # ---- pause, resume, halt
    def test_pause_halt_and_resume_each_say_what_they_did(self):
        self.holds('Paused' in self.r['pause'].out, 'pause stops agents from starting', self.tail(self.r['pause']))
        self.holds('Halted' in self.r['halt'].out, 'halt stops everything', self.tail(self.r['halt']))

    def test_resume_ends_a_pause_on_everything(self):
        self.holds(
            'Paused' not in self.r['roster paused'].out,
            '`factory resume` with the same words ends the pause (COMMANDS.md)',
            'after `factory resume`: %s; the roster still said: %s'
            % (self.r['resume all'].out.strip(), lines(self.r['roster paused'].out, '  In force')),
        )

    def test_resume_lifts_the_owners_halt(self):
        self.holds(
            'halted (the owner halted' not in self.r['run after resume'].out,
            'halt: "`factory resume` lets the team start again"',
            'after `factory resume` (%s) the runner said: %s'
            % (self.r['resume halt'].out.strip().split('\n')[-1], lines(self.r['run after resume'].out, '20')[-1:]),
        )

    # ---- the next day
    def test_comeback_prints_the_line_for_tomorrow_and_the_note_shows_it(self):
        self.holds(
            'Open a new chat in an empty folder' in self.r['comeback'].out,
            says(NOTE_LINE),
            self.tail(self.r['comeback']),
        )
        self.holds(
            'next: merge the plan' in self.r['show 2'].out,
            'comeback writes the note again',
            self.tail(self.r['show 2']),
        )

    def test_the_note_names_no_file_that_is_gone(self):
        found = [t for tag, t in self.r['show 2'].problems if tag == 'missing file' and 'kilburn-answers' in t]
        self.holds(not found, 'a sentence names only a file that exists', '; '.join(found))

    def test_drill_only_lists(self):
        self.holds(self.r['drill'].code == 0, 'drill lists what this computer keeps', self.tail(self.r['drill']))

    def test_a_second_look_does_not_call_this_versions_install_older(self):
        out = self.r['look 2'].out
        self.holds(
            'an older install of this kit: no' in out,
            "the look reads the project (the kit's own set-up is not an older install)",
            lines(out, '  an older install'),
        )

    # ---- uninstall
    def test_uninstall_lists_what_the_day_made_and_each_undo_works(self):
        out = self.r['uninstall'].out
        home = self.day.home
        listed = re.findall(r'^\d+\. home \[\w+\]: (\S+)\.', out, re.M)
        missing = [p for p in listed if not __import__('os').path.exists(p)]
        self.holds(
            listed and not missing, 'fresh uninstall lists what the kit made', 'listed but not there: %s' % missing[:3]
        )
        small = re.search(r"^(\d+)\. home \[(\w+)\]: the kit's skills in [^\n]*?\.claude/skills\b", out, re.M)
        undo = self.day.run(
            'fresh',
            'uninstall',
            '--undo',
            '%s:%s' % small.groups(),
            typed=[(r'type its name \((\w+)\)', lambda m: m.group(1))],
            tty=True,
        )
        self.holds(
            not (home / '.claude' / 'skills' / 'factory-flow-small').exists(), 'each undo works', self.tail(undo)
        )


if __name__ == '__main__':
    unittest.main()
