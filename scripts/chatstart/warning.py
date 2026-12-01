"""The sentences that say what Kilburn has not shown: said to the owner before "practice or real", printed by `run` in
practice mode, and held word for word by the README and the owner skill (tests/test_w22_fs_30.py)."""

from sfk import approvals

from . import answers

NOT_REAL = 'Kilburn has not yet run on a real project; start on a practice one.'
KNOWN = 'Kilburn has not yet run on a real project; you said you understand that.'  # at the end of a real set-up
UNDERSTOOD = 'I understand this has not run for real'  # the yes or no the owner is asked for
PRACTICE = approvals.PRACTICE_LINE  # the one sentence, kept in the core: this is its name here
ASK = NOT_REAL + ' To go on with real work, answer yes to this, in your own words: "%s" (yes or no)' % UNDERSTOOD
KEEP = 'You did not say yes, so this stays a practice project: the mode is practice.'


def understood(a, mode, known=False):
    """(the mode, whether the owner's yes stands): real work is asked for the owner's typed yes to UNDERSTOOD (the key
    `understood` is typed, never from a file) unless the settings already hold it; a no keeps practice, and says so."""
    if mode != 'real' or known:
        return mode, known and mode == 'real'
    a.extra.add('understood')  # always asked: its default is a no, which the kit would otherwise take for the owner
    if answers.yes(a('understood', ASK, 'n', answers.check)):
        return mode, True
    a.out(KEEP)
    return 'practice', False
