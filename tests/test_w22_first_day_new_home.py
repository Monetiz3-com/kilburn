"""The yes of a NEW HOME through the real command line (the first-day harness: a child process, a pseudo-terminal that
types the owner's words, GitHub as the tests' double): on an older install whose settings name no owner, the owner types
the login, names a records place, types the plan's name, and the new home is made, pushed, and the old project is as it
was but for the one note the plan says."""

import re
import unittest

import _paths  # noqa: F401  (puts scripts/ on the import path)

import firstday
import firstday_shapes as shapes

from helpers import need_openssl, needs_sockets


@needs_sockets
class NewHomeNoOwner(unittest.TestCase):
    day = None

    @classmethod
    def setUpClass(cls):
        need_openssl()
        files, executable, kept = shapes.older_install(gone_key=False)
        body = dict(files['.factory/config.json'])
        body.pop('owners')  # an older install's settings: nobody is named as the owner
        files['.factory/config.json'] = body
        cls.day = d = firstday.Day(files, executable, kept=kept)
        cls.answers = {
            'new_repo': 'yes',
            'outside_wiring': 'yes',
        }  # a deploy it cannot stop: a new home is the owner's word
        cls.folder = d.area / 'widgets-home'
        cls.place = d.area / '.factory-records' / 'widgets-home' / 'approvals'
        new = [(r'new home', 'new home')]
        where = ['--folder', str(cls.folder), '--repo-name', 'acme/widgets-new']
        cls.look = d.run(
            'fresh', '--look', '--new-home', *where, answers=cls.answers, tty=True, typed=new, readonly=True
        )
        plan = re.search(r"--plan '([^']+)'", cls.look.out)
        cls.name = plan.group(1) if plan else 'none'
        cls.typed = new + [
            (r'GitHub login', 'the-owner'),
            (r'type its name', cls.name),
            (r'own test commands', 'n'),
            (r'PROJECT-MOVED', 'n'),
        ]
        more = ['--records', str(cls.place), '--plan', cls.name]
        cls.yes = d.run('fresh', '--yes', '--new-home', *where, *more, answers=cls.answers, tty=True, typed=cls.typed)

    @classmethod
    def tearDownClass(cls):
        cls.day and cls.day.close()

    def test_the_look_proposes_the_place_and_prints_the_exact_command(self):
        self.assertIn('--records %s' % self.place, self.look.out)
        self.assertIn('Never touched: the old repository', self.look.out)

    def test_the_login_typed_is_the_one_that_says_the_yes_and_the_new_home_is_made(self):
        # a harness whose GitHub double has no bare repository stops at the push: the yes then says how to go on
        self.assertIn(self.yes.code, (0, 1), self.yes.out[-1500:])
        self.assertNotIn('is not an owner', self.yes.out)
        self.assertTrue((self.folder / '.git').is_dir())
        self.assertTrue(list(self.place.glob('*')), 'the yes is a record in the place the owner named')

    def test_the_yes_says_progress_before_each_long_step_and_how_to_resume(self):
        for words in ('Reading ', 'Making the new private repository'):
            self.assertIn(words, self.yes.out)
        if self.yes.code:
            self.assertIn('To go on later, give the same records place again', self.yes.out)
            self.assertIn('--records %s' % self.place, self.yes.out)


if __name__ == '__main__':
    unittest.main()
