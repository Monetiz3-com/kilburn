"""The stand-in for the operator's wrapper when the kit asks it for the mount probe (tests/probe_wrapper_standin.py),
and the reports it prints (tests/fixtures/probe/): started as the kit starts a wrapper (a clean environment,
`sh -c <program>` last), it echoes the program's own nonce, counts its calls, and recognises nothing of the real
probe."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import probe_wrapper_standin

PROGRAM = 'while IFS= read -r l; do :; done </proc/self/status\necho "attr "\necho "nonce %s"'


class StandIn(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = tempfile.mkdtemp(dir=self.tmp.name)

    def run_wrapper(self, shape, program, with_home=False):
        argv = [
            x.replace('{work}', self.work).replace('{home}', '/run/home')
            for x in json.loads(probe_wrapper_standin.write(self.tmp.name, shape, with_home))
        ]
        return subprocess.run(
            argv + ['sh', '-c', program], capture_output=True, text=True, env={'PATH': '/usr/bin:/bin'}, cwd=self.work
        )

    def test_it_prints_the_report_with_the_folders_it_was_given_then_the_programs_own_nonce(self):
        got = self.run_wrapper('narrow-constructed', PROGRAM % 'ab12cd34')
        lines = got.stdout.splitlines()
        self.assertEqual(lines[-1], 'nonce ab12cd34')
        self.assertIn('status Uid:\t1000\t1000\t1000\t1000', lines)
        self.assertIn('mountinfo 710 701 8:1 %s /work rw,relatime - ext4 /dev/sda1 rw' % self.work, lines)
        self.assertFalse([x for x in lines if x.startswith('#')])

    def test_the_second_folder_word_is_the_home_folder(self):
        self.assertEqual(self.run_wrapper('narrow-constructed', PROGRAM % 'aa', with_home=True).returncode, 0)

    def test_a_wrong_nonce_none_or_a_wrapper_that_does_not_start_are_what_the_test_writes_beside_it(self):
        probe_wrapper_standin.write(self.tmp.name, 'narrow-constructed')
        for mode, last in (('wrong', 'nonce ' + '0' * 32), ('none', 'attr ')):
            probe_wrapper_standin.set_file(self.tmp.name, 'nonce', mode)
            got = subprocess.run(
                [str(Path(self.tmp.name, 'wrapper.sh')), self.work, 'sh', '-c', PROGRAM % 'ab12'],
                capture_output=True,
                text=True,
            )
            self.assertEqual(got.stdout.splitlines()[-1], last, mode)
        Path(self.tmp.name, 'nonce').unlink()
        probe_wrapper_standin.set_file(self.tmp.name, 'exit', '125')
        started = subprocess.run(
            [str(Path(self.tmp.name, 'wrapper.sh')), self.work, 'sh', '-c', PROGRAM % 'ab12'],
            capture_output=True,
            text=True,
        )
        self.assertEqual((started.returncode, started.stdout), (125, ''))

    def test_it_counts_its_calls_by_the_text_of_the_program(self):
        for token in ('aa', 'aa', 'bb'):
            self.run_wrapper('narrow-constructed', PROGRAM % token)
        rows = probe_wrapper_standin.calls(self.tmp.name)
        self.assertEqual(len(rows), 1 + 1 + 1)
        self.assertNotEqual(rows[1][0], rows[2][0])  # another text, another checksum


class Reports(unittest.TestCase):
    def test_every_report_says_what_it_is_and_keeps_to_the_probes_line_kinds(self):
        for path in sorted(probe_wrapper_standin.REPORTS.glob('*.txt')):
            with self.subTest(path.name):
                lines = path.read_text().splitlines()
                first = (
                    "# not recorded here: constructed from the runtime's documentation"
                    if path.name.endswith('-constructed.txt')
                    else "# recorded from this sandbox's kernel, scrubbed"
                )
                self.assertTrue(lines[0].startswith(first))
                body = [x for x in lines if not x.startswith('#')]
                self.assertEqual(sorted({x.split(' ', 1)[0] for x in body}), ['attr', 'mountinfo', 'status'])
                self.assertEqual(body[-1].split(' ', 1)[0], 'attr')
                for key in ('Uid:', 'CapEff:', 'NoNewPrivs:', 'Seccomp:'):
                    self.assertEqual(len([x for x in body if x.startswith('status ' + key)]), 1, key)
                for mount in [x for x in body if x.startswith('mountinfo ')]:
                    self.assertTrue(re.match(r'mountinfo \d+ \d+ \d+:\d+ \S+ \S+ \S+ - \S+ \S+ \S+$', mount), mount)


if __name__ == '__main__':
    unittest.main()
