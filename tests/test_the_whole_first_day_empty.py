"""THE WHOLE FIRST DAY in an empty new folder: a folder with nothing in it (no git), and an empty folder that is a git
repository with an empty remote repository on GitHub. The look says what the folder is, the owner's set-up starts the
project, and each refusal on the way names a step that, followed, works. How the walk is built is in
`test_the_whole_first_day.py`.
A mark (`known_fault`) whose test passes is stale: remove it."""

import shutil
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes
from firstday_steps import LOOK, TWO, TheDay, lines, properties, says

from helpers import need_openssl, needs_sockets

OWNER = {'tty': True}
NEW = {
    'repo': 'acme/widgets',
    'project': 'new',
    'builder': 'bot-build',
    'reviewer': 'bot-review',
    'merger': 'bot-merge',
    'runner': 'the-owner',
    'owners': 'the-owner',
    'tool': 'claude',
    'language': 'python',
    'about': 'A tiny counting library.',
}
TYPED = [
    (r'the repository you mean', 'y'),
    TWO,
    (r'practice or real', 'practice'),
    (r'does anything build or go live', 'no'),
    (r'May I make its first commit', 'y'),
    (r'type its name \(first commit\)', 'first commit'),
]


@properties
@needs_sockets
class AnEmptyFolderWithNoGit(TheDay):
    """A folder with nothing in it: no file, no git, no remote."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.empty_folder()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        shutil.rmtree(str(d.project / '.git'))
        cls.r = r = {}
        r['look'] = d.run('fresh', '--look', answers={'new_repo': 'yes'}, readonly=True)
        r['setup'] = d.run('setup', answers=NEW, typed=TYPED, **OWNER)

    def test_the_look_says_an_empty_folder_is_a_new_project(self):
        self.holds('This is a new project' in self.r['look'].out, says(LOOK), self.tail(self.r['look']))

    def test_the_look_says_a_next_step_that_works(self):
        nxt = lines(self.r['look'].out, 'Next:')[0]
        said = 'git init' in nxt or 'git init' not in self.r['setup'].out
        self.holds(said, says(LOOK), '%s -> %s' % (nxt, self.tail(self.r['setup'])))

    def test_set_up_says_what_to_do_and_it_works(self):
        self.holds('git init' in self.r['setup'].out, 'a refusal names a step', self.tail(self.r['setup']))
        firstday.git(self.day.project, 'init', '-q', '-b', 'main')
        again = self.day.run('fresh', '--look', answers={'new_repo': 'yes'}, readonly=True)
        self.holds('This is a new project' in again.out, says(LOOK), 'after git init: %s' % self.tail(again))


@properties
@needs_sockets
class AnEmptyNewProjectOnGitHub(TheDay):
    """An empty folder that is a git repository, with an empty remote repository."""

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.empty_folder()
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.r = r = {}
        cls.looks = looks = {}
        keys = (
            {'new_repo': 'yes', 'outside_wiring': 'no'},
            {'new_repo': 'no', 'outside_wiring': 'no', 'must_stay': 'yes'},
        )
        for n, answers in enumerate(keys):
            looks[n] = d.run('fresh', '--look', answers=answers, readonly=True)
            looks[n + 10] = d.run('fresh', '--look', answers=dict(answers, project='new'), readonly=True)
        r['setup'] = d.run(
            'setup', answers=NEW, typed=TYPED + [(r'Is this table right', 'y'), (r'Write it', 'y')], limit=240, **OWNER
        )

    def test_the_look_of_an_empty_folder_reaches_a_call_whatever_the_owner_answers_beside_new(self):
        for n, r in self.looks.items():
            if n >= 10:  # the owner said `project: new` as well: a call, whatever else the file holds
                call = lines(r.out, 'What I would do')[0]
                self.holds(
                    'I do not know' not in call, says(LOOK), 'answers #%d: %s; %s' % (n, call, lines(r.out, 'Next:'))
                )
            else:  # without that word the look says where to give it, and it is the only way out
                nxt = lines(r.out, 'Next:')[0]
                call = lines(r.out, 'What I would do')[0]
                self.holds(
                    'I do not know' not in call or '`project: new`' in nxt,
                    says(LOOK),
                    'answers #%d: %s; %s' % (n, call, nxt),
                )

    def test_set_up_of_an_empty_project_in_practice_mode_is_not_stopped_by_a_deploy_it_never_found(self):
        out = self.r['setup'].out
        self.holds(
            'found a deploy step' not in out,
            'set-up of a new empty project in practice mode runs to its end',
            self.tail(self.r['setup'], 500),
        )


if __name__ == '__main__':
    unittest.main()
