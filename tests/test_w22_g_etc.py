"""A read reaches the few files of /etc a program needs and not the ssh folder, the private certificates or the
password and sudo files; a Glob is judged by the fixed front of its pattern (through the real hook entry)."""

import unittest

import _paths  # noqa: F401

import test_w22_fs_06 as base


class Etc(unittest.TestCase):
    def fresh(self):
        h = base.Home()
        self.addCleanup(base.shutil.rmtree, str(h.tmp), True)
        return h

    def test_what_a_program_needs_is_read_and_what_guards_the_machine_is_not(self):
        for path in ('/etc/hostname', '/etc/hosts', '/etc/resolv.conf', '/etc/ld.so.cache', '/etc/os-release'):
            if base.os.path.exists(path):
                self.assertEqual(self.fresh().ask('Read', file_path=path).returncode, 0, path)
        for path in (
            '/etc/shadow',
            '/etc/sudoers',
            '/etc/ssh/ssh_host_rsa_key',
            '/etc/ssl/private/x.key',
            '/etc/group-',
        ):
            r = self.fresh().ask('Read', file_path=path)
            self.assertTrue(base.refusal(r), path)

    def test_a_glob_is_judged_by_where_it_lists(self):
        h = self.fresh()
        r = h.ask('Glob', pattern=str(h.sibling) + '/*')
        self.assertIn('outside this task', base.refusal(r))
        self.assertEqual(self.fresh().ask('Glob', pattern='*.txt').returncode, 0)
        self.assertEqual(self.fresh().ask('Glob', pattern='src/**/*.py').returncode, 0)
        self.assertTrue(base.refusal(self.fresh().ask('Glob', pattern='../../../../*')))


if __name__ == '__main__':
    unittest.main()
