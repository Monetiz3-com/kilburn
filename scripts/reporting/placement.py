"""Where the agents of a real project run, said in plain words: for doctor, the page and the runner's start. Nothing is
said unless the owner recorded the choice to run them on this computer (`sandbox.where`, read from main)."""

import os

from sfk import approvals, mergejob, sandbox


def sentences(cfg, environ=None):
    """The plain sentences of what the owner's choice means here, [] when it was not made: where agents run, whether an
    agent here can make an approval, where the checks run, and whether the tests of a change are apart."""
    if not sandbox.on_this_computer(cfg):
        return []
    if cfg.get('checks_on') == 'machine':  # the machine's own wrapper is what grades, and it is required there
        checks = [
            'The checks run on a separate machine, in a container: the token that lands work is not on this computer.',
            'The tests of a change run on that machine, behind its container wrapper.',
        ]
    elif mergejob.wrapper_from_env(os.environ if environ is None else environ):
        checks = [
            'The checks run here, as you: the token that lands work is on this computer, so a test can read it.',
            'The tests of a change run behind your wrapper, which the kit has not proved.',
        ]
    else:
        checks = [
            'The checks run here, as you: the token that lands work is on this computer, so a test can read it.',
            'The tests of a change run as you here and are not isolated from each other.',
        ]
    return [
        'Agents run on this computer, with the reach of your account (your files and sign-ins).',
        "An agent here could also act as the runner's GitHub account, whose token is on this computer: it could write "
        "the runner's own notes on a card, such as attempt counts; it cannot approve or land work.",
        'Your approvals are signed by the approval function, so an agent here cannot make one.'
        if approvals.strength(cfg) == 'signed'
        else 'Your approvals are not protected from the agents here: no signing key is set.',
        *checks,
    ]
