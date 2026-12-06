"""What a new home leaves out as a secret: a real value shape, a secret's name beside a literal value, or a credential
file's own name, whatever its size; and never a type, a placeholder, a variable or a sample. Written in pieces: this
file holds no secret-shaped text of its own."""

import subprocess
import unittest
from pathlib import Path
from unittest import mock

import _paths  # noqa: F401  (puts scripts/ on the import path)

import test_w22_fs_21 as base
from freshstart import leaving, looking, newhome

J = ''.join
PW, SEC, KEY = J(['pass', 'word']), J(['sec', 'ret']), J(['api', '_key'])
HEX = '9f86d081884c7d659a2f' + 'eaa0c55ad015a3bf4f1b'  # forty hex characters
UUID = '3f2b8a1c-9d4e-4b7a-8c1d-' + '5e6f7a8b9c0d'
LEFT = {  # a path and its text: each must leave the copy
    '.env': 'DB_%s=Xk29!fj3nQ8zLm\n' % PW.upper(),
    'config/app.env': 'APP_%s=%s\n' % (SEC.upper(), HEX),
    'conf/session.env': 'SESSION_%s=%s\n' % (SEC.upper(), HEX),
    '.npmrc': '//registry.npmjs.org/:_auth%s=%s\n' % ('Token', UUID),
    'auth/.npmrc': '_auth=%s\n' % ('dXNlcjpwYXNzMTIzNDU2Nzg5MA' + '=='),
    '.netrc': 'machine h login u %s zz9k2mQ\n' % PW,
    'notes/aws.md': 'aws_%s_access_key = %s\n' % (SEC, 'wJalrXUtnFEMI/K7MDENG' + '/bPxRfiCYEXAMPLE'),
    'conf/db.yaml': '%s: "%s"\n' % (PW, 'Zq8xK2mV9pLr4'),
    'conf/s.ini': '%s = "%s"\n' % (KEY, HEX[:32]),
    'conf/c.json': '{"client_%s": "%s"}\n' % (SEC, 'GOCSPX-' + 'abcdEFGH1234ijkl'),
    'kube/cfg.yml': 'client-key-data: %s\n' % ('LS0tLS1CRUdJTiBSU0EgUFJJVkFURSBL' + 'RVktLS0tLQo='),
    'src/conn.ts': 'export const url = "%sapp:%s@db/x";\n' % ('postgres' + '://', 'Zq8xK2mV9pLr4'),
    'src/key.ts': 'const x = {%s: "%s"};\n' % (KEY, HEX[:32]),
    'compose.yml': 'services:\n  db:\n    environment:\n      POSTGRES_%s: s3cr3tPassw0rd!\n' % PW.upper(),
    'conf/bare.yaml': '%s: Xk29fj3nQ8zLmPw\n' % KEY,
    'src/a.ts': 'const %s = "Xk29fj3nQ8zLm!";\n' % PW,
    'src/b.ts': 'let %s = "Xk29fj3nQ8zLm!";\n' % SEC,
    'src/c.kt': 'val %s = "Xk29fj3nQ8zLm!"\n' % PW,
    'src/D.java': 'final String %s = "Xk29fj3nQ8zLm!";\n' % PW,
    'src/e.php': "define('DB_%s', 'Xk29fj3nQ8zLm!');\n" % PW.upper(),
    'src/g.php': '$%s = "Xk29fj3nQ8zLm!";\n' % PW,
    'src/f.py': 'os.environ["%s"] = "Xk29fj3nQ8zLm!"\n' % PW.upper(),
    'conf/conn.cfg': 'Server=h;User Id=u;%s=Xk29fj3nQ8zLm;Encrypt=true\n' % PW.capitalize(),
    'bin/run.sh': 'mysql --%s=Xk29fj3nQ8zLm -h db\ncurl -u deploy:Xk29fj3nQ8zLm https://x\n' % PW,
    'conf/pom.xml': '<server><%s>Xk29fj3nQ8zLm</%s></server>\n' % (PW, PW),
    'store/a.jks': 'x\n',
    'store/b.keystore': 'x\n',
    'store/c.p8': 'x\n',
    'store/d.der': 'x\n',
    'store/e.pfx': 'x\n',
    'tls/server.pem': 'x\n',
    'ssh/id_rsa': 'x\n',
    'cloud/credentials': 'x\n',
    '.git-credentials': 'x\n',
    '.pypirc': 'x\n',
    '.dockercfg': 'x\n',
    'infra/service-account-prod.json': '{}\n',
}


def addr(scheme, user, pw, host):
    """An address with a password in it, written in pieces: this file holds no such text of its own."""
    return 'URL=' + scheme + ':' + '//' + user + ':' + pw + '@' + host


SAMPLES = (  # stand-ins in an address: a service's own default, a user's own name, a word that says so
    ('postgres', 'postgres', 'postgres', 'localhost/db'),
    ('redis', '', 'your' + PW, 'h:6379'),
    ('amqp', 'guest', 'guest', 'rabbit'),
    ('postgres', 'u', 'YOUR_' + PW.upper(), 'h'),
    ('mysql', 'app', 'pass1234', 'h'),
    ('postgres', 'app', 'postgres', 'db/x'),
)
KEPT = {  # kept: a type, a placeholder, a variable, a reference, a sample
    'src/sign.ts': 'function sign(%s: Uint8Array) {\n  const %s: string = "";\n  user.%s = input;\n}\n' % (SEC, PW, PW),
    'README.md': 'Set `API_%s=<your-%s>` and `%s: string`; %s%s:${DB_PASS}@db\n'
    % (SEC.upper(), SEC, PW, 'postgres://', 'app'),
    'conf/ref.yaml': '%s: ${DB_PASS}\n%s: %s\n' % (PW, KEY, 'process.env.API_KEY_VALUE'),
    'app.py': '%s = os.environ["APP_%s"]\n%s = getpass.getpass()\n' % (PW, SEC.upper(), SEC),
    '.env.example': 'DB_%s=changeme\nAPP_%s=<forty hex characters>\n' % (PW.upper(), SEC.upper()),
    'sample/.env.example': '\n'.join(addr(*x) for x in SAMPLES) + '\n',
    '.env.sample': 'APP_%s=${APP_%s}\n' % (SEC.upper(), SEC.upper()),
    'keys/id_rsa.pub': 'ssh-rsa AAAA\n',
    'src/t.ts': '%s: Float64Array;\n%s: Uint8Array;\n%s: string\n' % (KEY, SEC, PW),
    'src/u.ts': 'const %s: string = "";\nconst %s = process.env.APP_VALUE;\n' % (PW, SEC),
    'conf/short.env': '%s=Xk29fj3\n' % PW.upper(),
}


class Rule(unittest.TestCase):
    def test_each_value_and_name_and_file_that_holds_a_secret_is_left_out(self):
        for path, text in LEFT.items():
            self.assertTrue(leaving.named(path) or leaving.value_secret(text), path)

    def test_a_type_a_placeholder_a_variable_a_reference_and_a_sample_are_kept(self):
        for path, text in KEPT.items():
            self.assertFalse(leaving.named(path) or leaving.value_secret(text), path)

    def test_the_old_rules_catches_are_left_out_still(self):
        for line in (
            'APP_%s=%s' % (SEC.upper(), HEX),
            'SESSION_%s=%s' % (SEC.upper(), HEX),
            'DB_%s=Xk29!fj3nQ8zLm' % PW.upper(),
            '%s: "%s"' % (PW, 'Zq8xK2mV9pLr4'),
            '%s = "%s"' % (KEY, HEX[:32]),
            '"client_%s": "%s"' % (SEC, 'GOCSPX-' + 'abcdEFGH1234ijkl'),
            '//registry.npmjs.org/:_auth%s=%s' % ('Token', UUID),
        ):
            self.assertTrue(leaving.value_secret(line), line)

    def test_the_eight_character_floor_and_the_word_that_is_a_type(self):
        self.assertEqual(leaving.value_secret('%s=Xk29fj3\n' % PW.upper()), '')  # seven: kept
        self.assertTrue(leaving.value_secret('%s=Xk29fj3n\n' % PW.upper()))  # eight: left out
        self.assertEqual(leaving.value_secret('%s: Float64Array\n' % KEY), '')
        self.assertTrue(leaving.value_secret('%s: Float64Arr4y!\n' % KEY))

    def test_a_long_key_body_alone_is_a_private_key_and_a_short_run_is_not(self):
        body = 'MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC' + 'A' * 70
        self.assertEqual(leaving.value_secret('k = "%s"\n' % body), 'a private key')
        self.assertEqual(leaving.value_secret('MIIEvQIBADANBgkqhkiG9w0B'), '')


BIG = (  # values that only look like stand-ins: mixed characters, or not wholly a stand-in word
    'MyS3cretPass!2024 example-Corp-2024!Pw guest_Acc3ss#99 Changeme2024!Now dummyData!Prod9 xxx_R3alOne!7 '
    'mypassword2024! yourCompany!2024x fake.Prod.Pa55! MyDogRex!2024 Sample#Prod42x NoneOfYour!Biz77 '
    'ChangeMe!2024 Your_Password_Here!2024 dummydata2024x changemenow2024 yourcompany2024x '
    'Password1 password123! Changeme! postgres_2024! changeme-2024 secretpassword adminadmin rootpassword1'
).split()
LOOK = 'Pa55w0rd-Sample-2024 Admin@Prod2024 Password2024!Prod Pass_word-9x! Test!Account99 Root#Pass2024x'.split()
STANDING = (  # what a person writes where a real value goes
    'your_password_here changeme123 password xxxxxxxx <your-key> changeme YOUR_PASSWORD example pass1234 Your-Key-Here '
    'replace_me dummy_value secret test1234 ${DB_PASS} {{token}} postgres guest your-api-key-goes-here'
).split()


class Standing(unittest.TestCase):
    def line(self, value, quote=''):
        return '%s_%s=%s%s%s' % ('APP', SEC.upper(), quote, value, quote)

    def test_a_value_that_only_starts_or_holds_a_stand_in_word_is_left_out(self):
        for value in BIG:
            self.assertTrue(leaving.value_secret(self.line(value)), value)
        for value in LOOK:
            address = 'URL=%s%s:%s@h/x' % ('postgres:' + '//', 'u', value)
            self.assertTrue(leaving.value_secret(address), value)

    def test_a_run_of_stand_in_words_with_separators_is_a_phrase_only_when_it_says_what_to_put_there(self):
        for value in ('secret_password', 'admin-admin', 'root.password2'):
            address = 'URL=%s%s:%s@h/x' % ('postgres:' + '//', 'u', value)
            self.assertTrue(leaving.value_secret(address), value)  # no word that says "put yours here": a real one
        for value in ('your_password_here', 'change-me', 'replace_me_here'):
            self.assertEqual(leaving.value_secret('URL=%s%s:%s@h/x' % ('postgres:' + '//', 'u', value)), '', value)

    def test_a_stand_in_word_or_a_run_of_them_is_kept_whatever_the_digits_and_separators(self):
        for value in STANDING:
            self.assertEqual(leaving.value_secret(self.line(value)), '', value)
            address = 'URL=%s%s:%s@h/x' % ('postgres:' + '//', 'u', value)
            self.assertEqual(leaving.value_secret(address), '', value)

    def test_a_plain_word_in_quotes_beside_a_secrets_name_is_one_and_a_bare_word_after_a_colon_is_a_type(self):
        for value in ('dolphin', 'hunter', 'trustnoone'):
            self.assertTrue(leaving.value_secret('%s: "%s"' % (KEY, value)), value)
            self.assertTrue(leaving.value_secret('client_%s = "%s"' % (SEC, value)), value)
        self.assertEqual(leaving.value_secret('%s: dolphin' % KEY), '')  # a bare word: a type or a name
        self.assertEqual(leaving.value_secret('%s: "hunter2"' % KEY), '')  # one short number: a stand-in
        self.assertEqual(leaving.value_secret('%s: "abc12"' % KEY), '')  # under six: too short to say
        self.assertEqual(leaving.value_secret('%s: "settings.db2.pass3"' % KEY), '')  # a name for a value

    def test_the_stand_in_rule_holds_each_of_its_parts(self):
        self.assertTrue(leaving.stand_in('your_password_here'))
        self.assertTrue(leaving.stand_in('app', 'app'))  # the user's own name
        self.assertFalse(leaving.stand_in('MyS3cretPass!2024'))  # all four kinds of character
        self.assertFalse(leaving.stand_in('mypassword'))  # `my` is not a stand-in word
        self.assertTrue(leaving.stand_in('xxxxxxxx'))


CONFIG = (  # what a config says in quotes beside a secret's name that is no secret: a type, a mask, a name for one
    'boolean required optional REDACTED redacted masked hidden encrypted undefined nullable secretName apiKeyName '
    'MY_SECRET_NAME dbpassword envvar fromenv my_secret_name readonly'
).split()


class Config(unittest.TestCase):
    def test_a_type_a_mask_and_a_name_for_the_secret_are_kept_in_quotes_and_a_dictionary_word_is_not(self):
        for value in CONFIG:
            for name in (PW, 'client_%s' % SEC, KEY, 'token'):
                if value == 'dbpassword' and name != PW:
                    continue  # it repeats `password` only
                self.assertEqual(leaving.value_secret('"%s": "%s"' % (name, value)), '', (name, value))
        for value in ('dolphin', 'sunshine', 'monkey', 'hunter'):
            self.assertTrue(leaving.value_secret('"%s": "%s"' % (KEY, value)), value)

    def test_a_value_that_repeats_the_secrets_own_name_is_a_name(self):
        self.assertTrue(leaving.repeats('dbpassword', 'DB_PASSWORD'))
        self.assertFalse(leaving.repeats('dolphin', 'password'))

    def test_the_two_forms_agree_on_a_value_in_another_script_and_on_a_base64_of_a_stand_in(self):
        other = '\u043f\u0430\u0440\u043e\u043b\u044c1'  # a word in another script, with a number
        for value in (other, 'Y2hhbmdlbWU='):  # and the base64 of `changeme`
            self.assertTrue(leaving.value_secret('%s_%s=%s' % ('APP', SEC.upper(), value)), value)
            self.assertTrue(leaving.value_secret('URL=%s%s:%s@h/x' % ('postgres:' + '//', 'u', value)), value)


class Reading(unittest.TestCase):
    def files(self, n):
        return {'f%03d.txt' % i: ('100644', 'b%039d' % i, 5) for i in range(n)}

    def test_a_kept_file_is_used_only_by_a_real_import_of_its_path(self):
        gone = {'test/config.test.ts', 'src/conn.ts', 'db/schema.sql', 'pkg/db.py', 'src/lib/index.ts', 'x/y.sh'}
        imports = {
            'src/main.ts': ['./conn', './lib', 'react'],
            'src/server.ts': ['./config', 'config', '../test/config'],  # no config.ts: a test file is not "config"
            'app.py': ['py:pkg.db', 'py:os.path'],
            'q.sql': ['x'],
            'run.sh': ['x/y.sh'],
        }
        self.assertEqual(
            leaving.users(gone, imports, {}),
            {
                'src/conn.ts': ['src/main.ts'],
                'src/lib/index.ts': ['src/main.ts'],
                'pkg/db.py': ['app.py'],
                'x/y.sh': ['run.sh'],
            },
        )

    def test_the_specs_read_are_the_paths_written_in_an_import_an_include_or_a_require(self):
        text = 'import a from "./a";\nconst b = require(\'../b\');\n#include "c.h"\nfrom pkg.mod import x\n'
        self.assertEqual(sorted(leaving.specs(text)), sorted(['./a', '../b', 'c.h', 'py:a', 'py:pkg.mod']))

    def test_the_same_files_are_read_once_the_progress_is_said_and_the_budget_leaves_the_same_ones_out(self):
        files, calls = self.files(450), []
        real = leaving.chunks

        def counting(root, wanted):
            calls.append(1)
            ids = sorted(wanted)
            for n in range(0, len(ids), 200):
                yield {i: 'plain text' for i in ids[n : n + 200]}  # the (fake) repository holds a plain file for each

        said, clock = [], iter(range(0, 10**6, 4))
        with (
            mock.patch.object(leaving, 'chunks', counting),
            mock.patch.object(leaving.time, 'monotonic', lambda: next(clock)),
        ):
            leaving._MEMO.clear()
            first = leaving.secrets('/nowhere', files, set(), said.append)
            leaving.secrets('/nowhere', files, set(), said.append)
        self.assertEqual(len(calls), 1)  # the second ask is the memory's
        self.assertTrue(any('so far' in x for x in said), said)  # progress, every few seconds, with a count
        reading = [x for x in said if x.startswith('Reading ')]
        self.assertEqual(len(reading), 1, said)  # the line names what it counted: the files read, of the tracked files
        self.assertIn('Reading %d of the %d tracked files for secrets' % (len(files), len(files)), reading[0])
        self.assertEqual(real.__name__, 'chunks')
        with mock.patch.object(leaving, 'chunks', counting), mock.patch.object(leaving, 'BUDGET', 12):  # two files
            again = leaving.secrets('/nowhere', files, set())
            twice = leaving.secrets('/nowhere', files, set())
        self.assertEqual(again.unread, twice.unread)  # the same ones, whenever it is asked
        self.assertEqual(len(again.unread), 448)  # the budget reads two files of five bytes and counts the rest
        self.assertEqual(first.unread, [])  # every file was read


class Via(unittest.TestCase):
    """A project with a new home to make, from the shared harness: its helpers by name, not its tests again."""

    def setUp(self):
        self.c = base.Carrying('test_a_wrong_typed_name_creates_nothing')
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)

    def __getattr__(self, name):
        if name == 'c':  # not set up yet
            raise AttributeError(name)
        return getattr(self.c, name)


class Through(Via):
    def make(self, files):
        files and self.add(files)
        code, out, err = self.yes(self.name())
        held = subprocess.run(['git', '-C', str(self.home), 'ls-files'], capture_output=True, text=True).stdout.split()
        return code, out + err, held

    def test_the_real_yes_leaves_out_every_one_and_keeps_every_other(self):
        code, out, held = self.make({**LEFT, **KEPT})
        self.assertEqual(code, 0, out)
        for path in LEFT:
            self.assertNotIn(path, held, path)
        for path in KEPT:
            self.assertIn(path, held, path)
        self.assertNotIn(HEX, out)
        self.assertIn('copy it into the new home by hand', out)  # how to put a file that is not a secret back

    def test_a_credential_named_file_too_large_to_read_is_left_out_and_an_ordinary_one_is_kept_and_counted(self):
        big = 'x' * (leaving.LIMIT + 10)
        code, out, held = self.make(
            {'infra/service-account-big.json': big, 'data/big.txt': big + HEX, 'data/ok.txt': 'a'}
        )
        self.assertEqual(code, 0, out)
        self.assertNotIn('infra/service-account-big.json', held)
        self.assertIn('data/big.txt', held)
        self.assertIn('1 files were too large or not text to look inside: look at them before you push', out)
        listed = (self.home / '.git' / newhome.UNREAD).read_text().split()
        self.assertEqual(listed, ['data/big.txt'])

    def test_a_kept_file_that_uses_a_left_out_one_is_named_with_the_two_choices_in_the_look_and_the_yes(self):
        files = {
            'src/conn.ts': LEFT['src/conn.ts'],
            'src/main.ts': 'import { url } from "./conn";\nconsole.log(url);\n',
        }
        self.add(files)
        p = looking.plan(self.root, base.Args(self.home), self.cfg)
        shown = '\n'.join(looking.lists(p, cap=5))
        self.assertIn('kept files that use src/conn.ts: src/main.ts', shown)
        self.assertIn('two honest choices', shown)
        code, out, held = self.make({})
        self.assertIn('kept files that use src/conn.ts: src/main.ts', out)
        self.assertNotIn('src/conn.ts', held)


class Marker(Via):
    def test_a_full_disk_at_the_first_write_leaves_no_marker_and_a_marker_that_cannot_be_read_is_named(self):
        real = newhome.textio.write_text

        def full(path, *a, **k):
            if Path(path).name.endswith('.takeover-unfinished.json'):
                raise OSError(28, 'No space left on device')
            return real(path, *a, **k)

        marker = newhome.marker_path(self.home)
        with mock.patch.object(newhome.textio, 'write_text', full), self.assertRaises(OSError):
            newhome.make(self.root, 'HEAD', self.home, (), (), lambda *_: None)
        self.assertFalse(marker.exists())  # no empty file to jam the next run
        marker.write_text('')  # what a full disk used to leave behind
        with self.assertRaises(newhome.FactoryError) as e:
            newhome.make(self.root, 'HEAD', self.home, (), (), lambda *_: None)
        self.assertIn(str(marker.resolve()), str(e.exception))
        self.assertNotIn('two are never mixed', str(e.exception))


if __name__ == '__main__':
    unittest.main()
