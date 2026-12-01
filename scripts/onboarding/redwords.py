"""What set-up says when the project's own tests do not pass in its proof of the gate: the cause, in plain words, with
the last lines of the tests' own output (a secret in them is withheld). It words a failure the proof has found."""

import re

from chatstart import endings

from sfk import leaks, words

NO_SERVICE = ('connection refused', 'econnrefused', 'could not connect', 'connection reset', 'no route to host')


def why_red(cfg, code, seconds, text, install=False):
    """What happened when the tests of the project as it is did not pass, in three sentences that name the cause: too
    slow (the limit and the time taken), the command not found, the services not starting, or the tests failing."""
    limit = cfg['test_timeout_minutes']
    if install and code != 124:  # the step that installs the packages failed: the tests never ran
        return words.say(
            endings.install_red(code, text),
            'So nothing was tested',
            'Make the install work (or give set-up a different install command), then run set-up again',
        )
    if code == 124:
        return words.say(
            'Your tests took longer than the time limit: the limit is %s minutes and they were stopped after %d seconds'
            ' (the command run was `%s`)' % (limit, round(seconds), cfg['test_cmd'][:80]),
            'The proof of the gate was not finished, so nothing is shown proved; a change could not be judged if its '
            'tests never finish',
            'Make them faster or raise the time limit (test_timeout_minutes), then run set-up again',
        )
    missing = re.search(r'(\S+): (?:command )?not found', text)  # the program the shell could not find (turbo, say)
    if code == 127 or 'command not found' in text.lower():
        return words.say(
            'The test command could not be run: the command was not found (%s)'
            % (missing.group(1) if missing else cfg['test_cmd']),
            'So nothing was tested',
            'Install what it needs or give set-up a different test command, then run set-up again',
        )
    if any(x in text.lower() for x in NO_SERVICE):
        return words.say(
            'Your tests could not reach the services they need: the connection was refused',
            'The servers did not start, so this says nothing about your code',
            'Start the services (or change the test command so it starts them), then run set-up again',
        )
    tail = ' | '.join(x.strip() for x in text.strip().splitlines()[-3:])  # the last lines, on the owner's own screen
    for kind, found in leaks.scan_text(tail, [], 'builtin'):  # only a secret is withheld: names and paths are theirs
        tail = tail.replace(found, leaks.SECRET_WITHHELD) if kind == 'secret' else tail
    return words.say(
        'Your tests fail on your project as it is%s' % (' (%s)' % tail[:240] if tail else ''),
        'A new change could not be told apart from this failure',
        'Fix them or give set-up a different test command, then run set-up again',
    )
