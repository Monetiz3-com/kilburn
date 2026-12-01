"""docs/PRACTICE.md and `factory practice` hold the same steps: each step the guide names (a heading, `### Step `id`:`)
is a step of the command, in the same order and with the same real-run items, and the other way round; and every
real-run number either names exists in docs/REAL-RUN.md."""

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from chatstart import practice

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / 'docs' / 'PRACTICE.md').read_text()
FOLDER = '<folder>/.factory/practice-release'
PINNED = {  # the five commands, as the page gives them and as the stand-in run uses them
    'staging': 'echo "staging $FACTORY_RELEASE_SHA" >> "%s/log"' % FOLDER,
    'production': 'echo "$FACTORY_RELEASE_SHA" >> "%s/versions"' % FOLDER,
    'verify': 'test ! -e "%s/fail"' % FOLDER,
    'rollback': 'sed \'$d\' "%s/versions" > "%s/versions.new" && mv "%s/versions.new" "%s/versions"' % ((FOLDER,) * 4),
    'running': 'tail -n 1 "%s/versions"' % FOLDER,
}


def guide_steps(text):
    """[(id, [real-run items])] for each `### Step `id`: ...` section of the guide, in order."""
    out = []
    for part in re.split(r'(?m)^(?=### )', text):
        m = re.match(r'### Step `([a-z-]+)`:', part)
        if m:
            items = re.search(r'Settles real-run items? ([\d, ]+)', part)
            out.append((m[1], [int(x) for x in re.findall(r'\d+', items[1])] if items else []))
    return out


def real_run_numbers():
    return {int(n) for n in re.findall(r'(?m)^(\d+)\. \*\*', (ROOT / 'docs' / 'REAL-RUN.md').read_text())}


class TheGuideAndTheCommandHoldTheSameSteps(unittest.TestCase):
    def test_the_guides_steps_are_the_commands_in_the_same_order_with_the_same_items(self):
        self.assertEqual(guide_steps(GUIDE), [(s[0], list(s[1])) for s in practice.STEPS])

    def test_every_real_run_number_either_names_exists(self):
        have = real_run_numbers()
        self.assertGreater(len(have), 50)
        named = {i for _, items in guide_steps(GUIDE) for i in items} | {i for s in practice.STEPS for i in s[1]}
        self.assertEqual(sorted(named - have), [])
        for number in re.findall(r'(?:real-run )?items? (\d+)', GUIDE):
            self.assertIn(int(number), have)

    def test_a_step_missing_from_either_side_is_found(self):
        cut = re.sub(r'(?s)### Step `halt-lifted`.*?(?=### )', '', GUIDE)
        self.assertNotEqual(guide_steps(cut), [(s[0], list(s[1])) for s in practice.STEPS])
        moved = GUIDE.replace('Settles real-run item 21.', 'Settles real-run item 20.', 1)
        self.assertNotEqual(guide_steps(moved), guide_steps(GUIDE))

    def test_each_step_of_the_guide_says_what_to_see_and_what_a_failure_looks_like(self):
        for part in re.split(r'(?m)^(?=### Step )', GUIDE)[1:]:
            part = part.split('\n## ')[0]
            self.assertIn('What you should see', part, part[:40])
            self.assertIn('What a failure looks like', part, part[:40])

    def test_the_names_are_set_once_and_the_function_comes_before_the_first_factory_line(self):
        setting = GUIDE.index('export KIT="<the folder the kit was cloned into>"')
        function = GUIDE.index('factory() { python3 "$KIT/scripts/factory.py" "$@"; }')
        self.assertLess(setting, function)
        steps = GUIDE[GUIDE.index('## 1. Part one') :]  # the part the owner types from; the lists above only describe
        first = GUIDE.index(re.search(r'(?m)^factory |`factory (?!COMMAND)', steps).group(0), len(GUIDE) - len(steps))
        self.assertGreaterEqual(first, function)  # nothing is typed with `factory` before the line that defines it
        self.assertIn('Type all three lines again in each new window', GUIDE)
        self.assertIn('factory practice --start', GUIDE[function:])

    def test_both_kill_blocks_are_pinned_to_their_full_text_and_nothing_else_kills(self):
        pinned = [
            'SETUP_PID="$(python3 -c \'import json; print(json.load(open(".git/kilburn-setup.lock"))["pid"])\')"\n'
            'ps -p "$SETUP_PID" -o command=\n',
            'ps -p "$(cat .factory/runner.lock)" -o command=\n',
            'kill -9 "$(cat .factory/runner.lock)"',
            'kill -9 "$SETUP_PID"',
        ]
        text = re.sub(r'```[a-z]*\n(.*?)```', lambda m: '\x00%s\x00' % m[1].replace('`', "'"), GUIDE, flags=re.S)
        spans = re.findall(r'\x00(.*?)\x00|`([^`\n]+)`', text, re.S)
        spans = [a or b for a, b in spans]
        found = sorted(x for x in spans if re.search(r'\bkill -9|ps -p|SETUP_PID|runner\.lock|kilburn-setup', x))
        self.assertEqual(found, sorted(pinned))
        self.assertNotIn('pkill', GUIDE)
        self.assertLess(
            GUIDE.index('ps -p "$(cat .factory/runner.lock)"'), GUIDE.index('kill -9 "$(cat .factory/runner.lock)"')
        )
        self.assertIn('The file stays after the kill', GUIDE)
        self.assertIn('never type the kill line a second time', GUIDE)
        self.assertIn('it must print nothing', GUIDE)
        self.assertIn('not a pid', GUIDE)
        self.assertIn("for example `python3 <the kit's folder>/scripts/factory.py setup`", GUIDE)
        self.assertIn(
            'the second and third as they are, and for the first, change folder into the scratch folder', GUIDE
        )
        self.assertIn('about once a minute until it prints a line that starts `running #`', GUIDE)
        self.assertIn(
            "use one that only this practice project uses; the kit does not tell two projects' records apart there",
            GUIDE,
        )
        self.assertIn(
            "Completing the walk shows the kit's decisions and refusals working once, on a throwaway project", GUIDE
        )
        self.assertIn('It does not show the guard against an agent, a real deploy, or that your kill', GUIDE)
        self.assertIn('a card must be ready to start, or an idle runner looks the same as a held one', GUIDE)
        self.assertIn(
            'whose last column, headed `next`, names an agent to run (for example `builder` or `spec_writer`)', GUIDE
        )
        self.assertIn('a card that waits for you shows a note there instead and cannot start an agent', GUIDE)
        self.assertIn(
            'graded by the factory, approved by the reviewing account and landed by the landing account', GUIDE
        )
        self.assertIn('it does not show that the builder built it', GUIDE)
        self.assertIn('whoever opened it', GUIDE)
        self.assertIn('a hand-made second one on that branch turns this step to `shown to have failed`', GUIDE)

    def test_a_second_kill_target_or_a_changed_pid_source_would_not_be_found_equal(self):
        spans = ['kill -9 "$SETUP_PID"', 'kill -9 "$(cat .factory/runner.lock)"']
        self.assertNotEqual(sorted(spans + ['kill -9 1']), sorted(spans))
        self.assertNotIn('.git/other.lock', GUIDE)

    def test_the_rollback_that_needs_a_race_is_marked_optional(self):
        self.assertRegex(GUIDE, r'### Step `rollback-refused`: [^\n]*\(optional: skip it\)')
        self.assertIn('Wait one pass of the runner', GUIDE)

    def commands(self, text=GUIDE):
        return dict(re.findall(r'(?m)^(staging|production|verify|rollback|running)_cmd: +(.+)$', text))

    def test_the_five_release_commands_are_the_pinned_ones_and_the_folder_is_a_full_path(self):
        self.assertEqual(self.commands(), PINNED)
        self.assertIn('type `pwd`: it prints the full path, which starts with a slash', GUIDE)
        self.assertIn(
            'rm -rf .factory/practice-release', GUIDE.split('`mkdir')[0]
        )  # an earlier walk's folder goes first
        self.assertIn('type `rm -rf .factory/practice-release`: it removes the folder', GUIDE)  # and this walk's last

    def changes_outside(self, commands):
        """What the five commands change outside the one folder, run in a scratch tree with files beside it."""
        with tempfile.TemporaryDirectory() as tmp:
            for rel, text in (
                ('proj/README', 'r'),
                ('proj/.factory/other', 'o'),
                ('elsewhere/x', 'x'),
                ('sibling', 's'),
            ):
                os.makedirs(os.path.dirname(os.path.join(tmp, rel)), exist_ok=True)
                Path(tmp, rel).write_text(text)
            home = os.path.join(tmp, 'proj', '.factory', 'practice-release')
            os.makedirs(home)

            def world():
                seen = {}
                for here, _, names in os.walk(tmp):
                    for name in names:
                        full = os.path.join(here, name)
                        if not full.startswith(home + os.sep):
                            seen[full] = Path(full).read_text()
                return seen

            before = world()
            run = lambda name, sha='': subprocess.run(  # noqa: E731
                ['sh', '-c', commands[name].replace('<folder>', os.path.join(tmp, 'proj'))],
                env=dict(os.environ, FACTORY_RELEASE_SHA=sha, PATH=os.environ['PATH']),
                cwd=os.path.join(tmp, 'elsewhere'),
                capture_output=True,
                text=True,
            )
            one, two = 'a' * 40, 'b' * 40
            for sha in (one, two):
                for name in ('staging', 'verify', 'production'):
                    run(name, sha)
            run('running')
            Path(home, 'fail').write_text('')
            failed = run('verify', two).returncode != 0
            run('rollback', two)
            return world() != before, failed, run('running').stdout.strip() == one

    def test_the_five_commands_change_nothing_outside_their_folder_and_do_what_the_practice_says(self):
        outside, failed, back = self.changes_outside(self.commands())
        self.assertEqual((outside, failed, back), (False, True, True))

    def test_a_command_that_writes_elsewhere_or_does_more_fails_a_test(self):
        pinned = dict(PINNED)
        elsewhere = dict(
            pinned, staging=pinned['staging'].replace('<folder>/.factory/practice-release/log', '<folder>/README')
        )
        self.assertTrue(self.changes_outside(elsewhere)[0])
        appended = dict(pinned, production=pinned['production'] + ' && echo more > "<folder>/../sibling"')
        self.assertTrue(self.changes_outside(appended)[0])
        for name, mutant in (
            ('rollback', pinned['rollback'].replace('mv ', 'mv -f ')),
            ('verify', pinned['verify'] + ' ; kill -9 1'),
            ('running', pinned['running'] + ' | tee "<folder>/.factory/practice-release/seen"'),
        ):
            self.assertNotEqual(dict(pinned, **{name: mutant}), PINNED, name)  # the pinned text refuses it

    def test_every_account_arrangement_is_said_where_the_page_names_the_account_that_lands_work(self):
        self.assertIn('a third account, or, where the settings have the two-account arrangement', GUIDE)
        self.assertIn('the reviewing account', GUIDE)


if __name__ == '__main__':
    unittest.main()
