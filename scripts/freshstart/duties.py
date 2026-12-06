"""The duties of staying in place, kept in the settings as the kit's own duty keys (`key`, or `key:name` where a duty
names a file) and never as free text: the page and every printed line say them in the words of `callwords.DUTIES`, a
name cleaned for the terminal, and an entry the table does not hold is "an entry Kilburn does not know"."""

import re
from pathlib import Path

from . import callwords, older, timed


def entries(todo, named):
    """The settings value for the duties: each key, with the name it carries as data."""
    return ['%s:%s' % (d, named[d]) if named.get(d) else d for d in todo]


def words(entry):
    key, _, name = str(entry).partition(':')
    return callwords.duty(key, name)


def still_open(root, cfg, entry):
    """Whether the state a duty names is still true: read now from the project, never from the first look's record. A
    duty with no state to read stays open."""

    key, _, name = str(entry).partition(':')
    hidden = cfg.get('surface_choice') == 'hidden'
    if key == 'older_install':  # set-up's own settings stamp is in place: the older install was taken over
        return not older.written_here(root, cfg)
    if (
        key == 'timed_job_writes'
    ):  # while any workflow the look would call a writing timed job stands (a rename is no end)
        return bool(timed.split(root, cfg)[0])  # main as the origin has it: a file left in this folder is no duty
    if key in ('keep_visible', 'merge_hooks', 'checks_read_instruction_files', 'large'):
        return not hidden
    if key == 'deploy_sign':
        return not cfg.get('deploy_handling')
    if key == 'git_first':
        return not (Path(root) / '.git').exists()
    if key == 'old_tests':  # open while a tracked file of the project still reads the older install's settings
        from sfk import common

        try:
            return bool(older.readers(root, common.config_path(root)))
        except common.FactoryError:
            return True  # the settings folder could not be read: said, not closed
    return True


def settled(cfg):
    """A project that is set up and cut over: the factory lands its work, and no take-over is left to carry out."""
    return cfg.get('lander') == 'factory' and cfg.get('adoption') != 'observe' and bool(cfg.get('kit_setup'))


def page_lines(root, cfg):
    """The status page's line for the duties still open ([] when there are none): each shown only while it is true."""
    todo = [
        x for x in cfg.get('fresh_duties') or [] if root is None or still_open(root, cfg, x)
    ]  # no project folder: nothing to read, all are said
    shown = ' '.join('(%d) %s' % (i, words(x)) for i, x in enumerate(todo, 1))
    return ['Duties of staying in place, still open: ' + shown] * bool(todo)


def own_spec(pr, logins):
    """True when the pull request is the factory's own spec change: a head `task/<id>.s` opened by one of the factory's
    accounts (`logins`, lower case). A person's branch of that shape is not."""
    ref = (pr.get('head') or {}).get('ref') or ''
    return bool(re.fullmatch(r'task/[^/]+\.s', ref)) and ((pr.get('user') or {}).get('login') or '').lower() in logins
