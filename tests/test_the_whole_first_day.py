"""THE WHOLE FIRST DAY, end to end, through the kit's REAL command line, on synthetic projects shaped like real ones.

Each test of the kit drives one piece, often with a helper that switches real behaviour off. This walk switches nothing
off: it runs `python3 scripts/factory.py ...` as a child process (`tests/firstday.py`), in a temporary project, with a
private home and temp folder, no network (a connection is refused and fails the walk), a real pseudo-terminal for the
owner's commands (the harness types the owner's answers) and no terminal for a chat's, the model tools, `gh` and `npm`
as stand-ins on the path, and GitHub as the tests' in-memory double over a real bare repository, kept between commands.
Nothing of `tests/_paths.py` is loaded in the child: the owner's typed checks, the terminal asks and the clean-up of
set-up are the real ones. Each step asserts what docs/FIRST-DAY.md PROMISES, with the page's sentence in the message.

A fault the walk finds is reported to the builders who own it and is marked `known_fault('one-line reason')`: the test
passes whether the fault is still there or already fixed, and `python3 tests/firstday_marks.py` prints the table of
marks with whether each still fails. A mark whose test passes is stale: remove it.

COVERAGE: each step of docs/FIRST-DAY.md against the walk that drives it. The walks, one module for each shape:
  this file                 the older install (A: the look and set-up with an answers file, B: the settings as they were
                            found, C: set-up with no answers file, D: the yes)
  ..._clean.py              a clean small existing project, the whole day, in practice mode (E)
  ..._own_way.py            a project with its own way of working and no kit: in place (F) and in a new home (G)
  ..._empty.py              an empty new folder: with no git, and as an empty repository with an empty remote (H, I)
  ..._card.py               one card on the clean project, plan to landing by the machine, with a scripted agent
  ..._slow.py               the same own-way project at scale: tens of thousands of files (slow set only)

  step of the page                           driven by                          not driven, and why
  -----------------------------------------  ---------------------------------  --------------------------------------
  Before you start: tools, a terminal        every set-up: the check; a pty     real sign-ins (stand-in files)
  1. a new conversation in an empty folder   H, I: the empty folder             a chat itself: not the kit
  2. the first line; the look + answers      A, B, E, F, G, H, I: the look      the chat fetching the kit (no network)
  2. the look asks only at a terminal        A: the look with no file           -
  2. `fresh --yes` is the owner's            A, D, E, F, G: a yes with and      -
                                             without a terminal; in place and
                                             in a new home (`--folder`)
  set-up, at a terminal                      A, E, F, G: an answers file;       a yes in the owner's own words that
                                             C: none (crashes today)            the page says a file never gives: the
                                                                                typed words are typed here
  the settings pull request merged           E, F, G: merged in the double       merging on real GitHub
  3. the note for tomorrow; `comeback`       A, E: after set-up, `--show`       the next day's chat (not the kit)
  4. two projects on one computer            -                                  not driven: one home, two days (next)
  5. what the guard covers                   -                                  containers, a real agent run
  If something goes wrong: next steps        E (look, yes, cut-over, plan open, resume), H, I: each followed

  Past the page (the rest of the day): protect, the cut-over, install, doctor, plan check/open, names, queue, run,
  machine, page, status, pause, resume, halt, drill, a second look, `fresh uninstall` and one undo: E. One card, from
  the plan to a landing by the machine (the plan checked by the second account, the owner's typed approvals, a spec,
  a build, each checked and landed), with a scripted agent behind `claude` and `codex`: the card walk. Not driven: a
  reviewing run by the other tool whose output shows none of the guard's lines (see the card walk's heading).

Not driven at all, and why: real GitHub (a double stands in), real sign-ins (stand-in files), containers (no runtime), a
Mac (this is Linux), real model tools (stand-ins answer `ok`), `hidden` (a checks machine's own folder), `merge-job`.
"""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes
from firstday_steps import ANSWERS as WALK_ANSWERS
from firstday_steps import (
    DECLINED,
    DEFAULT_ARRANGEMENT,
    LOOK,
    LOOK_FILE,
    NOTE,
    NOTE_LINE,
    ONE,
    ONE_FAMILY,
    REACH_KEPT,
    SAY_THE_PLAN,
    TYPED_NO_FILE,
    TYPED_REAL,
    YES,
    TheDay,
    says,
    the_plan,
)

from helpers import need_openssl, needs_sockets

# what other modules import for a set-up of their own: here the owner approves under the name `owner`
ANSWERS = dict(WALK_ANSWERS, owners='owner')
DEFAULT_TOOLS = {k: v for k, v in ANSWERS.items() if k not in ('builder_model', 'reviewer_model')}


@needs_sockets
class TheOlderInstall(TheDay):
    """Walk A: a TypeScript project that holds an older install, and a chat and its owner on the first day."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.kept = kept
        # step 2, a chat: the look with the answers file a chat writes (each answer that changes the call)
        cls.look = {
            a: d.run('fresh', '--look', answers={'new_repo': a}, readonly=True, label='look ' + a)
            for a in ('yes', 'no', 'unsure')
        }
        cls.look_stay = d.run('fresh', '--look', '--must-stay', answers=ONE, readonly=True)
        cls.look_no_file = d.run('fresh', '--look', readonly=True)  # a chat has no terminal to answer it at
        # a chat may not run the owner's commands
        cls.chat_yes = d.run('fresh', '--yes')
        cls.chat_setup = d.run('setup', answers=ANSWERS)
        cls.before = firstday.tree(d.project)
        # the owner, at a terminal: set-up with the answers file (real mode: the project's own files can put it live)
        cls.setup = d.run('setup', tty=True, answers=ANSWERS, typed=TYPED_REAL, limit=240)
        cls.show = d.run('comeback', '--show', readonly=True)

    # ---- the look
    def test_the_look_reads_the_project_and_writes_nothing(self):
        for answer, r in self.look.items():
            page = says(LOOK)
            self.holds(r.code == 0, page, 'the look with new_repo=%s: %s' % (answer, self.tail(r)))
            self.holds('What I found' in r.out and 'What I would do' in r.out, page, 'a part is missing: ' + answer)
            self.holds('Nothing was written in your files' in r.out, page, 'it does not say so for ' + answer)

    def test_the_look_names_an_older_install_and_the_deploy_it_found(self):
        out = self.look['no'].out
        self.holds('an older install of this kit: yes' in out, says(LOOK), 'it did not name the older install')
        self.holds('deploy.yml' in out, says(LOOK), 'it did not name the deploying workflow')

    def test_each_answer_that_changes_the_call_changes_it(self):
        call = {a: self.look[a].out.split('What I would do:')[1].split('\n')[0] for a in self.look}
        self.holds(call['yes'] != call['no'], 'a new repository may be made: the call changes', repr(call['yes']))
        self.holds(
            call['unsure'] == call['no'],
            'not sure is taken as no',
            'unsure gave %r, no gave %r' % (call['unsure'], call['no']),
        )
        stay = 'You said the repository must stay where it is'
        self.holds(stay in self.look_stay.out, 'the repository must stay: said back to the owner', 'it does not say it')

    def test_the_look_asks_its_question_only_at_a_terminal(self):
        r = self.look_no_file
        self.holds(r.code != 0 and 'terminal' in r.out, says(LOOK_FILE), self.tail(r))

    # ---- what a chat may not do
    def test_the_yes_and_set_up_are_the_owners_and_need_a_terminal(self):
        r = self.chat_yes
        self.holds(r.code != 0 and 'terminal' in r.out, says(YES), 'a yes with no terminal: ' + self.tail(r))
        r = self.chat_setup
        self.holds(r.code != 0 and 'owner' in r.out, "set-up is the owner's, at a terminal", self.tail(r))

    # ---- set-up, at a terminal, with the answers file
    def test_set_up_ends_with_the_pull_request_opened(self):
        out = self.setup.out
        self.holds(
            'opened the settings pull request' in out, 'set-up opens the settings pull request', self.tail(self.setup)
        )
        self.holds('What is left for you' in out, 'set-up says what is left for the owner', self.tail(self.setup))

    def test_the_owners_own_files_are_all_still_there_after_set_up(self):
        gone = [name for name in self.kept if not (self.day.project / name).is_file()]
        left = 'set-up leaves alone "your source code, your tests, your build files, your workflows ..."'
        self.holds(not gone, left, 'missing after set-up: %s' % gone)
        now = firstday.tree(self.day.project)
        removed = [n for n in self.before if n not in now and not n.startswith('.factory/state')]
        self.holds(not removed, "set-up removes none of the project's files", 'removed: %s' % removed)

    def test_set_up_wrote_the_note_for_tomorrow(self):
        note = self.day.project / '.factory' / 'work' / 'handover' / 'project.next.md'
        self.holds(note.is_file(), says(NOTE), 'there is no %s after set-up' % note.relative_to(self.day.project))
        self.holds('Open a new chat in an empty folder' in self.show.out, says(NOTE_LINE), self.tail(self.show))

    def test_the_typed_words_that_say_nothing_goes_live_are_taken(self):
        self.holds(
            'approval_store is not set' not in self.setup.out,
            'set-up asks the owner to type: no, nothing goes live here',
            'it then said: approval_store is not set: there is nowhere to write the record',
        )

    def test_a_parameter_named_secret_is_not_a_secret(self):
        said = [x for x in self.setup.out.split('\n') if 'look like secrets' in x]
        self.holds(not said, "set-up reads the project's files for secrets", 'it said: %s' % said)

    def test_set_up_does_not_end_with_a_problem_it_made_itself(self):
        self.holds(
            'that nobody has chosen what to do with' not in self.setup.out,
            'set-up lists the old files and hides them ("2 old instruction files hidden from agents: verified")',
            'it then ended with a PROBLEM '
            'about .agents/skills/x/SKILL.md, which its own list (AGENTS.md, CLAUDE.md) never held',
        )

    def test_the_look_names_each_file_once(self):
        for r in self.look.values():
            twice = re.search(r'(\b[\w.-]+\.yml), \1\b', r.out)
            self.holds(not twice, 'the look lists the files it found', 'it said %r' % (twice and twice.group(0)))

    # ---- the properties of every command
    def test_no_traceback(self):
        self.no_problem('traceback')

    def test_no_line_over_the_limit(self):
        self.no_problem('long line')

    def test_no_command_over_its_bound(self):
        self.no_problem('slow')

    def test_a_read_only_command_writes_nothing(self):
        self.no_problem('read-only wrote')

    def test_nothing_is_written_outside_the_project_the_home_and_the_temp_folder(self):
        self.no_problem('wrote outside')

    def test_no_command_reaches_the_network(self):
        self.no_problem('network')

    def test_a_line_of_progress_at_least_every_thirty_seconds(self):
        self.no_problem('silent')

    def test_your_answer_is_printed_only_for_a_key_that_was_given(self):
        self.no_problem('your answer')

    def test_no_sentence_names_a_file_that_does_not_exist(self):
        self.no_problem('missing file')


@needs_sockets
class TheOlderInstallAsFound(TheDay):
    """Walk B: the same shape with the settings exactly as an older version wrote them (a gone key included)."""

    @classmethod
    def setUpClass(cls):
        files, executable, kept = shapes.older_install(gone_key=True)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.look = d.run('fresh', '--look', answers=ONE, readonly=True)

    def test_the_look_reads_settings_with_a_key_this_version_no_longer_has(self):
        ok = self.look.code == 0 and 'What I found' in self.look.out
        self.holds(ok, says(LOOK), 'the look of settings with a key this version lacks: ' + self.tail(self.look))


@needs_sockets
class TheOlderInstallYes(TheDay):
    """Walk D: the yes the look ends with, typed by the owner at a terminal, on an older install."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.look = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True)
        typed = [(r'new private repository', 'no'), (r'deploy wired outside', 'yes'), SAY_THE_PLAN]
        cls.yes = d.run('fresh', '--yes', *the_plan(cls.look), tty=True, typed=typed)

    def test_the_yes_carries_out_the_plan_the_look_printed(self):
        said = 'I do: upgrade the older install in place: the settings this version knows are kept as they are'
        self.assertIn(said, self.look.out)
        self.holds(self.yes.code == 0, says(YES), 'the yes after that look: ' + self.tail(self.yes))


@needs_sockets
class TheOlderInstallSetUpWithNoFile(TheDay):
    """Walk C: set-up at a terminal with no answers file (the owner answers every question)."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.setup = d.run('setup', tty=True, typed=TYPED_NO_FILE, limit=240)

    def test_set_up_at_a_terminal_with_no_file_does_not_crash(self):
        self.no_problem('traceback')

    def test_set_up_at_a_terminal_with_no_file_reaches_its_end(self):
        said = 'opened the settings pull request' in self.setup.out
        self.holds(said, 'set-up runs to its end', self.tail(self.setup))


@needs_sockets
class TheDefaultArrangementOnAnOlderInstall(TheDay):
    """Walk J: the default arrangement (Claude Code builds, Codex reviews) on a project with deploy files, the owner
    declining one family for both. The other walks go on by a chosen way out: ONE MODEL FAMILY FOR BOTH SIDES, by the
    owner's typed yes (`firstday_steps.ONE_FAMILY`); this one is the state a real owner meets first."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.before = firstday.tree(d.project)
        typed = [t for t in TYPED_REAL if t != ONE_FAMILY] + [DECLINED, REACH_KEPT]
        cls.setup = d.run(
            'setup', tty=True, answers=dict(DEFAULT_ARRANGEMENT, project='existing'), typed=typed, limit=200
        )

    def test_the_default_arrangement_stops_with_the_ways_out_and_writes_nothing(self):
        r = self.setup
        self.holds(
            r.code != 0 and 'No tool may run these jobs' in r.out, 'set-up says which jobs have no tool', self.tail(r)
        )
        self.holds(
            'wrote nothing' in r.out and 'What you give up:' in r.out,
            'and what it gives up, for each way out (one family for both is the way the other walks take)',
            self.tail(r),
        )
        changed = firstday.changes(self.before, firstday.tree(self.day.project))
        kept = [x for x in changed[0] if not x.startswith('.factory/state')] + changed[1] + changed[2]
        self.holds(not kept, 'a stopped set-up writes nothing', 'it wrote: %s' % kept[:6])


if __name__ == '__main__':
    unittest.main()
