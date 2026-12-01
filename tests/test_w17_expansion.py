"""A `$` expansion or a substitution in an argument of a reading command is refused in an agent's command, through
the hook's own entry (the shell, not the guard, would build the name): `f=.en; cat ${f}v` and `cat $(ls | grep en)`."""

import json
import unittest

from test_hook import Ctx, bash, run_entry


class ShellBuiltNamesAreRefused(unittest.TestCase):
    def test_a_variable_joined_to_text_or_a_substitution_in_a_reading_command_is_refused(self):
        for cmd in (
            'f=$(echo .en); cat ${f}v',
            'cat $(ls | grep en)',
            'cat `ls | grep en`',
        ):  # a word built when the command runs: that one call is refused, with the way out, and no one is halted
            r = run_entry(bash(cmd), Ctx().env)
            self.assertEqual(r.returncode, 2, cmd)
            self.assertIn('is not judged', r.stderr, cmd)
            self.assertFalse(r.stdout.strip(), cmd)
        for cmd in (
            'f=.en; cat ${f}v',  # the name is plain, so it is judged as written out: a credential file
            'f=.en; cat < ${f}v',
            'f=.en; cat <<< ${f}v',
            'f=.en; while read l; do echo $l; done < ${f}v',
        ):  # an input redirection of a built name still ends the turn
            out = json.loads(run_entry(bash(cmd), Ctx().env).stdout)
            self.assertEqual(out['hookSpecificOutput']['permissionDecision'], 'deny', cmd)
            self.assertRegex(out['stopReason'], 'name the file you mean|credential file', cmd)  # written out: judged

    def test_ordinary_commands_still_pass(self):
        c = Ctx()
        for cmd in (
            'git commit -m "$(cat <<\'EOF\'\nmsg\nEOF\n)"',
            'git log --oneline',
            'git log -1 $(git rev-parse HEAD)',
            'git diff $base',
            'python3 -m unittest $(ls tests/test_*.py)',
            'cat < README.md',
            'ls src/*.py',
            'cat README.md',
            'grep -rn foo src',
            "grep -n '$x' src/a.py",
            'echo $PATH',
        ):
            self.assertEqual(run_entry(bash(cmd), c.env).returncode, 0, cmd)

    def test_the_threat_model_names_the_forms_the_guard_does_not_stop(self):
        from pathlib import Path

        text = ' '.join((Path(__file__).resolve().parent.parent / 'THREAT_MODEL.md').read_text().split())
        for word in (
            'rev, paste, dd, jq, source, an editor, `git show`',
            'Only the container stops intent',
            'joins a path from pieces ("split-name") is not stopped',
            '(`helper.py`) that the agent writes and then runs is still allowed',
            "an agent that writes a script can forge an approval record on the owner's computer",
            'the approvals folder is not in the container, and the checks machine believes only a signed record',
            "`$'\\x73rc/...'` is read on a shell that understands",
        ):
            self.assertIn(word, text)


if __name__ == '__main__':
    unittest.main()
