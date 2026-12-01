"""What set-up says and asks of the chat side beyond the answers file's own words: the private names, what the chat
states of itself and the stop at a computer check that found a problem. It asks and words; it lands nothing."""

import os
import sys
from pathlib import Path

from freshstart import ownsettings

from sfk.common import FactoryError, need_terminal

from . import answers, family, namefold, names, precheck

NAMES_BAD = 'Say none, or give the names separated by commas.'
GO_ON = 'go on'


def names_asked(a):
    """The private names, asked in plain words: parsed and kept by `store_names` once the owner says to write."""
    ok = lambda v: None if str(v).strip() else NAMES_BAD  # noqa: E731
    a.names = names.parse(a('private_names', names.ASK, 'none', ok))


def store_names(root, found, out):
    keep, said = names.prepare(found)
    for line in said:
        out(line)
    if new := names.store(root, keep):
        if many := len([x for x in new if not namefold._is_drop(x)]):
            out('Kept %d private name(s) in a list this project does not track.' % many)
        for line in namefold.drops_told(root, new):
            out(line)


def chat_stated(given, out, builds, reviews):
    """What the chat states of itself, from an answers file: what its tool loaded and which tool it is."""
    if isinstance(given, dict):
        precheck.record_loaded(given, str(given.get('loaded') or ''))
        if family.record(given, str(given.get('tool') or '')):
            out(family.sentence(given['chat_family'], builds, reviews))


def go_on(ask, lines, bad, root=None):
    """A computer check that found problems stops set-up with its own sentences, unless the owner types the words; when
    the folder's tool settings are the project's own tracked files, one plain question stands in for the words."""
    if bad and ask is input:
        need_terminal()  # a pipe is not the owner: refused in plain words
    own, why = ownsettings.question(root, lines, bad, Path.home()) if root else ('', '')
    bad = bad or int(bool(own or why))  # a thing found in a file the check does not count is a problem too
    try:
        said = (
            ask(own or why + ' To set up anyway with %d problem(s), type exactly: %s ' % (bad, GO_ON)).strip()
            if bad
            else GO_ON
        )
    except EOFError:  # no terminal: nobody typed it
        said = ''
    if said == GO_ON or own and said.lower() in ('yes', 'y'):
        return
    raise FactoryError(
        'setup: stopped before the questions. '
        + why
        + ' '.join(x for x in lines if x.startswith(('PROBLEM', 'BLOCKED', 'NEEDS')))
    )


def seen_accounts(cfg, login, env=os.environ, given=None):
    """How many separate accounts the kit can see: the settings' logins, the answers file's, the environment's, and
    the signed-in one."""
    from sfk.common import LOGIN_ENV

    have = {str(v).lower() for v in (cfg.get('accounts') or {}).values() if v}
    have |= {
        str(given[k]).lower()
        for k in ('builder', 'reviewer', 'reviewer2', 'merger', 'runner')
        if given and given.get(k)
    }
    have |= {env[v].lower() for v in LOGIN_ENV.values() if env.get(v)} | ({login.lower()} if login else set())
    return len(have)


def opening(out, cfg, login, terminal=None, given=None):
    """The words said at once, with the first questions: the accounts, the terminal, and that the demo needs none."""
    tty = bool(sys.stdin and sys.stdin.isatty()) if terminal is None else terminal
    seen = seen_accounts(cfg, login, given=given)
    for line in answers.opening(seen, tty):  # before the owner names any account, the count is what this computer shows
        out(line if given else line.replace('and you have %d;' % seen, 'and this computer shows %d so far;' % seen))


def hazard(said, signs):
    """One sentence on what a merge may set off, or '' when nothing says it may."""
    if said == 'no' or not (said or signs):
        return ''
    if signs:
        from freshstart import signkinds  # at the call: that package reads the kit's settings

        named = signkinds.said(signs)
        return 'A merge here may put your live site in danger: ' + (
            'set-up has found a deploy step (%s).' % named
            if named
            else 'set-up could not read some places, so it cannot say that nothing deploys.'
        )
    return 'A merge here may put your live site in danger: you said a merge may build or go live by itself.'
