"""the mount probe runs one program through the operator's grade wrapper and refuses to grade behind a
container that is wider than the work. Checked against a stand-in wrapper that prints canned reports (not yet run
through a real container tool); the narrow shape and the others are constructed from the runtime's documentation."""

import json
import os
import shutil
import unittest
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import probe_standin as stand
from infra import probe

from sfk import mergejob

NARROW = stand.NARROW


def cfg_with(wrapper_text):
    return {'_wrapper': json.loads(wrapper_text), 'mode': 'real'}


class TheProbeRefusesWhatIsWiderThanTheWork(unittest.TestCase):
    def setUp(self):
        mergejob.WRAPPER_ASKED.clear()
        self.made = []

    def tearDown(self):
        for folder in self.made:
            shutil.rmtree(folder, ignore_errors=True)

    def ask(self, report):
        text, folder = stand.make(report)
        self.made.append(folder)
        return mergejob.wrapper_refusal(cfg_with(text)), folder, text

    def test_a_narrow_wrapper_is_not_refused(self):
        why, folder, _ = self.ask(NARROW)
        self.assertEqual(why, '')
        self.assertEqual(stand.calls(folder), 1)

    def test_each_wide_shape_is_refused_with_its_own_sentence(self):
        shapes = (
            (
                'a host mount',
                NARROW + 'mountinfo 6 1 8:1 /srv/me /data rw - ext4 /dev/sda1 rw\n',
                'it mounts /srv/me from your computer (as /data)',
            ),
            (
                'a read mount two levels into a system folder',
                NARROW + 'mountinfo 6 1 8:1 /usr/lib /usr/lib ro - ext4 /dev/sda1 ro\n',
                'it mounts /usr/lib from your computer',
            ),
            (
                'a whole device',
                NARROW + 'mountinfo 6 1 8:2 / /disk rw - ext4 /dev/sdb1 rw\n',
                'it mounts /disk from your computer',
            ),
            ('root', stand.with_lines(NARROW, **{'status Uid': 'status Uid:\t0\t0\t0\t0'}), 'it runs as root'),
            (
                'an extra capability',
                stand.with_lines(NARROW, **{'status CapEff': 'status CapEff:\t0000000000000400'}),
                'capabilities',
            ),
            (
                'privileged (every capability)',
                stand.with_lines(NARROW, **{'status CapEff': 'status CapEff:\t000001fffeffffff'}),
                'capabilities',
            ),
            (
                'seccomp off',
                stand.with_lines(NARROW, **{'status Seccomp': 'status Seccomp:\t0'}),
                'confinement the container tool gives',
            ),
            (
                'apparmor unconfined',
                stand.with_lines(NARROW, attr='attr unconfined'),
                'confinement the container tool gives',
            ),
        )
        for name, report, words in shapes:
            mergejob.WRAPPER_ASKED.clear()
            why, _, _ = self.ask(report)
            self.assertIn(words, why, name)
            self.assertIn('nothing is graded', why, name)

    def test_the_four_wide_containers_a_reviewer_built_are_refused(self):
        """A container that mounts the computer's own folders under names that look like the tool's own."""
        shapes = (
            (
                'a folder at a name that starts like /dev',
                'mountinfo 6 1 8:1 /srv/data /devstuff rw - ext4 /dev/sda1 rw',
            ),
            ('a folder bound into /dev', 'mountinfo 6 1 8:1 /srv/data /dev/x rw - ext4 /dev/sda1 rw'),
            ('a tmpfs at a name that starts like /proc', 'mountinfo 6 1 0:5 / /procx rw - tmpfs tmpfs rw'),
            ('a folder bound into /proc', 'mountinfo 6 1 8:1 /srv/data /procx rw - ext4 /dev/sda1 rw'),
            (
                'a project file at /etc/hosts',
                'mountinfo 6 1 8:1 /srv/project/.factory/config.json /etc/hosts rw - ext4 /d rw',
            ),
            (
                'a home file named hosts at /etc/hosts',
                'mountinfo 6 1 8:1 %s/hosts /etc/hosts rw - ext4 /dev/sda1 rw' % os.path.expanduser('~'),
            ),
            ("the computer's /run (a tmpfs)", 'mountinfo 6 1 0:5 / /r rw - tmpfs tmpfs rw'),
            ("the computer's / (an overlay)", 'mountinfo 6 1 0:6 / /host rw - overlay overlay rw'),
            ("the computer's own /dev", 'mountinfo 6 1 0:7 / /dev rw - devtmpfs devtmpfs rw'),
        )
        for name, line in shapes:
            mergejob.WRAPPER_ASKED.clear()
            why, _, _ = self.ask(NARROW + line + '\n')
            self.assertIn('wider than it should be', why, name)

    def test_what_the_tool_fills_itself_and_a_tmpfs_the_operator_names_are_not_refused(self):
        own = (
            'mountinfo 6 1 0:8 / /dev/shm rw - tmpfs shm rw',
            'mountinfo 7 1 0:9 / /dev/pts rw - devpts devpts rw',
            'mountinfo 8 1 0:2 /bus /proc/bus ro - proc proc ro',
            'mountinfo 9 1 0:10 /null /proc/kcore ro - tmpfs tmpfs rw',
            'mountinfo 10 1 0:11 / /sys/firmware ro - tmpfs tmpfs ro',
        )
        for line in own:
            mergejob.WRAPPER_ASKED.clear()
            why, _, _ = self.ask(NARROW + line + '\n')
            self.assertEqual(why, '', line)
        mergejob.WRAPPER_ASKED.clear()
        report = NARROW + 'mountinfo 6 1 0:12 / /tmp rw - tmpfs tmpfs rw\n'
        self.assertIn('/tmp', self.ask(report)[0])  # nobody named it
        mergejob.WRAPPER_ASKED.clear()
        text, folder = stand.make(report, extra='--tmpfs=/tmp')  # the operator asked for it
        self.made.append(folder)
        self.assertEqual(mergejob.wrapper_refusal(cfg_with(text)), '')

    def test_a_word_that_merely_equals_a_place_does_not_name_a_tmpfs(self):
        """A word that equals a place (`-w /data`, `-v x:/data`) is not a request for a tmpfs there."""
        report = NARROW + 'mountinfo 6 1 0:5 / /data rw - tmpfs tmpfs rw\n'
        for extra in ('-w', '/data', 'x:/data', '--tmpfs-size=/data'):
            probe_text, folder = stand.make(report, extra=extra)
            self.made.append(folder)
            mergejob.WRAPPER_ASKED.clear()
            self.assertIn('wider than it should be', mergejob.wrapper_refusal(cfg_with(probe_text)), extra)
        for extra in ('--tmpfs=/data:rw,size=1m', '--mount=type=tmpfs,dst=/data', '--mount=type=tmpfs,target=/data'):
            probe_text, folder = stand.make(report, extra=extra)
            self.made.append(folder)
            mergejob.WRAPPER_ASKED.clear()
            self.assertEqual(mergejob.wrapper_refusal(cfg_with(probe_text)), '', extra)
        self.assertEqual(probe.tmpfs_named(['--tmpfs', '/a:rw', '--mount', 'type=tmpfs,destination=/b']), {'/a', '/b'})

    def test_a_rootless_runtime_keeps_its_three_files_under_the_home_and_a_look_alike_is_refused(self):
        home = os.path.expanduser('~')
        cid = 'a1b2c3d4e5f6' * 5
        own = (
            '%s/.local/share/containers/storage/overlay-containers/%s/userdata/hosts' % (home, cid),
            '%s/.local/share/docker/containers/%s/hosts' % (home, cid),
        )
        for source in own:
            mergejob.WRAPPER_ASKED.clear()
            line = 'mountinfo 6 1 8:1 %s /etc/hosts rw - ext4 /dev/sda1 rw\n' % source
            self.assertEqual(self.ask(NARROW + line)[0], '', source)
        for source in (  # a file named hosts in the home, in the project or in a folder that only looks like the store
            '%s/hosts' % home,
            '%s/containers/notanid/hosts' % home,
            '%s/containers/%s/hosts' % (os.getcwd(), cid),
        ):
            mergejob.WRAPPER_ASKED.clear()
            line = 'mountinfo 6 1 8:1 %s /etc/hosts rw - ext4 /dev/sda1 rw\n' % source
            self.assertIn('wider than it should be', self.ask(NARROW + line)[0], source)

    def test_no_confinement_said_is_not_unconfined(self):
        why, _, _ = self.ask(NARROW.replace('attr\n', 'attr\n'))  # the file answered nothing (Invalid argument)
        self.assertEqual(why, '')

    def test_a_wrapper_that_does_not_start_or_does_not_run_the_probe_is_refused(self):
        why, _, _ = self.ask(NARROW.replace('nonce @TOKEN@\n', ''))
        self.assertIn('could not be checked', why)
        mergejob.WRAPPER_ASKED.clear()
        why = mergejob.wrapper_refusal({'_wrapper': ['/no/such/wrapper', '{work}']})
        self.assertIn('does not start', why)

    def test_it_is_asked_once_per_wrapper_text_and_again_when_the_text_or_a_file_changes(self):
        text, folder = stand.make(NARROW)
        self.made.append(folder)
        cfg = cfg_with(text)
        for _ in range(3):
            self.assertEqual(mergejob.wrapper_refusal(cfg), '')
        self.assertEqual(stand.calls(folder), 1)
        script = folder / 'wrap.sh'
        script.write_text(script.read_text() + '# changed\n')  # the wrapper's own bytes
        mergejob.wrapper_refusal(cfg)
        self.assertEqual(stand.calls(folder), 2)
        mergejob.wrapper_refusal(cfg_with(json.dumps(json.loads(text) + ['extra'])))  # another text
        self.assertEqual(stand.calls(folder), 3)
        with mock.patch.object(mergejob, 'WRAPPER_FRESH', -1):  # the answer is old: a loop's next pass looks again
            mergejob.wrapper_refusal(cfg)
        self.assertEqual(stand.calls(folder), 4)

    def test_the_program_is_constant_and_leaves_nothing_behind(self):
        seen = []
        real = mergejob.run

        def spy(argv, **kw):
            seen.append((argv, kw))
            return real(argv, **kw)

        text, folder = stand.make(NARROW)
        self.made.append(folder)
        with mock.patch.object(mergejob, 'run', spy):
            mergejob.wrapper_refusal(cfg_with(text))
        argv, kw = seen[0]
        token = argv[-1].split('nonce ')[1].split('"')[0].strip()
        self.assertEqual(argv[-3:], ['sh', '-c', probe.PROGRAM % token])  # nothing from the settings is in it
        self.assertEqual({k for k in kw['env'] if not k.startswith('LC_')} - probe_env_names(), set())  # base only
        self.assertFalse(os.path.exists(kw['cwd']))  # the probe's folder is gone


def probe_env_names():
    from sfk.common import BASE_ENV

    return set(BASE_ENV)


if __name__ == '__main__':
    unittest.main()
