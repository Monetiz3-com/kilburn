"""What the owner is told for an infrastructure secret the checks machine does not have: the one command to run in their
own terminal. The value is typed there, with nothing shown, and goes straight to the store; it is never typed into a
chat, never given to the factory, never in a command's text."""

import re

ENVIRONMENTS = ('infra-plan', 'infra-apply')  # the environments of the secrets of infrastructure work
PREFIX = 'factory/'  # the names the machine may read (`SecretPrefix` in cloud/machine.json)


def store_command(name, prefix=PREFIX):
    """The command that stores one secret under `name` in the store the template makes: it asks for the value itself.
    A name that is not capitals, digits and underscores is never put in the command."""
    name = name if re.fullmatch(r'[A-Z_][A-Z0-9_]{0,63}', str(name)) else 'NAME'
    return (
        'bash -c \'read -rsp "Value for %s: " v; echo; printf %%s "$v" | aws secretsmanager create-secret '
        "--name %s%s --secret-string file:///dev/stdin'" % (name, prefix, name)
    )


def store_fix(svc):
    """The fix `factory doctor` gives for a missing secret of an infrastructure service (a plan or an apply role)."""
    return (
        'Run this in your own terminal, not in a chat: %s . It asks for the value there, shows nothing as you type, '
        'and the factory never sees it. If your secret command reads another store, store it there instead. Then '
        'run doctor again' % store_command(svc.get('secret') or 'NAME')
    )
