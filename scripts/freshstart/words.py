"""freshstart.words: what install says about the skills folders it writes, and what observe mode and the cut-over say.
Each observe sentence is one row of OBSERVE, and a test drives the code for every row."""

from sfk import words as plain

# observe mode: (key, what the code does, sentence); a sentence that claims more than the code does fails its row
OBSERVE = (
    ('posts', 'does', "The merge job posts each change's result under one name, factory/observe."),
    (
        'grader',
        'does not',
        "No change of the project's is posted under factory/grader, the name used once the factory lands.",
    ),
    ('merges', 'does not', "It merges nothing of the project's: the old process still lands that work."),
    ('own', 'does', 'The factory still lands its own files (the settings, the plan and the lessons).'),
    ('guard', 'does not', 'Observe mode does not change the guard of agents: that is a separate setting (hook_mode).'),
)
OLD_THINGS = (  # the old process's long-lived chats and scheduled tasks, by kind: what, and where it is stopped
    ('open chats of a coding assistant on this project', 'close each where it runs'),
    ("scheduled tasks of an assistant's own scheduler", "switch each off in that assistant's list of them"),
    ('timed workflows in the repository', 'on GitHub, Actions, disable each'),
    ('timers on a computer', 'remove the entry from its crontab or list of services'),
)


def observe_says():
    return ' '.join(s for _, _, s in OBSERVE)


def stop_words():
    """What the owner stops before the cut-over, by kind, each with where it is stopped."""
    return 'the owner: switch the old agents off, by kind (%s), and close or merge what they opened' % '; '.join(
        '%s: %s' % x for x in OLD_THINGS
    )


def folders_line(folders):
    """Before install writes: each skills folder, and whether every conversation on this computer reads it."""
    where = ', '.join(
        '%s (%s)' % (p, 'read by every conversation here' if shared else "this project's") for p, shared in folders
    )
    return plain.say(
        'Install writes the kit skills into %s' % where,
        'A skill of yours with the same name stays and is the one kept, and a newer kit set stays unless you say yes',
        'To undo it, delete the factory-flow folders in them',
    )


def yours_wins(name, folder):
    return (
        'kept    %s in %s was not written by the kit: yours wins here, and it is left alone, with or without --force'
        % (
            name,
            folder,
        )
    )


def clean(text):
    """A word taken from a file, with its control characters left out."""
    return ''.join(c for c in str(text) if c.isprintable())[:60]


def newer_kept(names, owner, version, where):
    return plain.say(
        'The skills %s in this shared folder are at kit %s, put there for %s'
        % (', '.join(names), clean(version), clean(owner) if owner else 'a project it does not name'),
        'That is newer than this kit, so I changed nothing; if you did not install a newer Kilburn, that stamp may be '
        'wrong: look at the last line of %s' % where,
        'Run it again with --take-over, typing its name when asked, if you mean to replace them',
    )


FRESH = {  # what the fresh start's outward steps refuse (`sfk/setupstops.py`), each with what to do next
    'plan': "what the steps are about to do is not the plan the owner's yes covers (%s): nothing was made",
    'no_yes': 'nothing was done: no yes is recorded for this exact plan, typed by the owner at a terminal',
    'public': 'a new repository is made private only: a public one is refused',
    'name': (
        '%r is not a repository name (owner/name: the owner of letters, digits and hyphens, then the name of letters, '
        'digits, hyphen, underscore and dot; no "..", no leading or trailing dot, no ".git")'
    ),
    'inside': 'the new folder is the old project or inside it: nothing was made',
    'folder': 'the new folder is not %s (%s): nothing was made',
    'taken': 'a repository named %s exists already: choose another name',
    'not_mine': '%s is not the copy this plan describes (%s): nothing was made or pushed from it',
    'private': 'nothing was pushed: %s is not a private repository that exists',
    'config': "the new home's own configuration holds %r, which steers git: nothing was pushed",
    'origin': 'the new home has an origin or a rewrite rule (%s) that is not %s: nothing was pushed',
    'push': (
        'the push failed (%s): %s exists and is private; run the fresh start again to push once more, or leave the '
        'new folder and the repository as they are: the old project was not touched'
    ),
    'not_private': '%s was made but GitHub does not say it is private: look at it before anything else',
}
RELEASE_UNSET = (
    'In this new home nothing the kit knows of goes live until release is connected: give the release commands, or '
    'record "none: nothing goes live from here".'
)
CAME_ALONG = ' These hosted workflows came along and run as they did: %s.'


def release_unset(root):
    """The sentence of a new home with no release connected: it names the hosted workflows that were kept."""
    from . import newhome

    kept = (newhome.record(root)[0] if root is not None else {}).get('workflows') or []
    return RELEASE_UNSET + CAME_ALONG % ', '.join(kept) * bool(kept)


CUTOVER_WAY_BACK = (
    'The way back, if anything goes wrong: run set-up again so the old process lands, merge what it proposes, '
    'put the old checks back in the branch protection, and give the old queue its label again on its changes.'
)
CUTOVER_UNREADABLE = (
    'The cut-over record on the page issue cannot be read (%s), so approved changes are held and none is '
    'handed to the old queue; delete that comment or run the cut-over back'
)
CUTOVER_AT_STEP = "the cut-over is at step %d, so the factory's queue is paused and opens no card"

NOT_ONE = {  # a folder that is no project, and what it is
    'home': 'your home folder',
    'kit': "the kit's own folder",
    'parent': 'a folder that holds other repositories',
    'deep': 'a folder that holds more than I look through',
    'bare': 'a bare repository',
    'below': 'inside a repository, below its top',
}
