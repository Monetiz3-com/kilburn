"""What a command says when it cannot start: the words for a folder with no settings."""

from sfk import setupstops, words
from sfk.common import project_root, run


def no_settings():
    """The words for a folder with no settings: no project, a settings change waiting, or no set-up finished."""
    if said := setupstops.not_a_project(project_root()):
        return said
    ask = ['git', '-C', str(project_root()), 'ls-remote', '--heads', 'origin', 'factory/setup*']
    found = run(ask, timeout=10)  # a host that does not answer is the unreachable case, not a wait of minutes
    todo = 'Merge the settings pull request that set-up opened, pull main, then try again'
    if found.returncode == 0 and not found.stdout.strip():
        todo = (
            'No set-up has finished here (a refused or look-only one keeps nothing but a log of what GitHub '
            'answered): run set-up'
        )
    elif found.returncode:
        todo = (
            'If set-up has not finished (a refused or look-only one keeps nothing), run set-up with gh signed in; '
            'if its settings pull request is open, merge it and pull main, then try again'
        )
    from freshstart import look  # at the call: the look reads the project through the core

    todo = look.first_step(project_root(), todo)
    return words.say(
        'There are no settings in this folder yet',
        'Nothing can be checked or started until they are here',
        todo,
    )
