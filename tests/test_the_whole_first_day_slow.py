"""THE FIRST DAY AT SCALE (the slow set): the project of `test_the_whole_first_day_own_way.py` with tens of thousands
of files more. The look, set-up and the yes in place run through the real command line; each command prints a line of
progress at least every thirty seconds, writes nothing when the page calls it read-only, and ends in a bound that is
stated here. How the walk is built is in `test_the_whole_first_day.py`.
A mark (`known_fault`) whose test passes is stale: remove it."""

import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)
from _paths import slow

import firstday
import firstday_shapes as shapes
from firstday_steps import ANSWERS, LOOK, SAY_THE_PLAN, TYPED_REAL, TheDay, says, the_plan

from helpers import need_openssl, needs_sockets

OWNER = {'tty': True}
FILES = 30000  # files more than the small shape holds
BOUND = 600  # seconds one command may take at this scale


@slow
@needs_sockets
class TheOwnWayAtScale(TheDay):
    """Tens of thousands of files: the look, set-up, the merge, the yes."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.own_way(scale=FILES)
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.kept = kept
        cls.r = r = {}
        r['look'] = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True, limit=BOUND)
        r['setup'] = d.run('setup', answers=dict(ANSWERS, project='existing'), typed=TYPED_REAL, limit=BOUND, **OWNER)
        d.merge(1)
        d.store_tokens()
        r['look merged'] = d.run('fresh', '--look', answers={'new_repo': 'no'}, readonly=True, limit=BOUND)
        r['yes'] = d.run(
            'fresh',
            '--yes',
            *the_plan(r['look merged']),
            answers={'new_repo': 'no'},
            typed=[(r'deploy wired outside', 'yes'), SAY_THE_PLAN],
            limit=BOUND,
            **OWNER,
        )

    def test_the_look_reads_a_project_of_tens_of_thousands_of_files(self):
        out = self.r['look'].out
        self.holds(
            'files of the project: %d' % (FILES + 326) in out or 'What I found' in out,
            says(LOOK),
            self.tail(self.r['look']),
        )
        self.holds(
            self.r['look'].seconds < BOUND,
            'the look ends in %d seconds at this scale' % BOUND,
            '%.0f seconds' % self.r['look'].seconds,
        )

    def test_set_up_and_the_yes_end_in_the_bound(self):
        for name in ('setup', 'yes'):
            self.holds(
                self.r[name].seconds < BOUND,
                'each command ends in %d seconds at this scale' % BOUND,
                '%s took %.0f seconds' % (name, self.r[name].seconds),
            )

    def test_every_command_prints_progress_at_least_every_thirty_seconds(self):
        self.no_problem('silent')

    def test_a_read_only_command_writes_nothing(self):
        self.no_problem('read-only wrote')

    def test_no_traceback(self):
        self.no_problem('traceback')

    def test_no_command_reaches_the_network(self):
        self.no_problem('network')

    def test_the_owners_files_are_all_still_there(self):
        gone = [n for n in self.kept if not (self.day.project / n).is_file()]
        self.holds(not gone, "set-up leaves alone the project's own files", 'missing: %s' % gone)


if __name__ == '__main__':
    unittest.main()
