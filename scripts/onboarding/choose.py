"""`factory choose where`: the owner's recorded choice of where real work runs its agents. It is a settings change on
main, approved on the page like any other: a file in a working copy is never a choice, and the command is the owner's
alone (the hook refuses it to an agent)."""

import json
import os

from freshstart import older

from sfk import sandbox, words
from sfk.common import FactoryError, config_path

CONFIRM = 'this computer'  # typed with a space; the command line says this-computer, and both are taken
RECORDED = (
    'Recorded: agents will run on this computer, with the reach of your account. You approve it as a settings change.'
)
CONTAINER = (
    "Nothing is recorded for this computer. Real work then needs a container, which holds a copy of the tool's sign-in "
    'and nothing else of yours; until one is set up, no agent starts.'
)
SAY = (
    'Agents will run on this computer, with the reach of your account: your files and sign-ins. Use it only for code '
    'and people you trust. To accept, type: ' + CONFIRM
)


def typed(words):
    """True when the words are the ones asked for: this computer, with a space or a hyphen, in any case."""
    return str(words).strip().lower().replace('-', ' ') == CONFIRM


def accepted(ask, out):
    """True when the owner read the sentence and typed the words back."""
    out(SAY)
    try:
        return typed(ask('> '))
    except EOFError:
        return False


def run(root, cfg, builder, place, ask=input, out=print):
    """Open the settings change that records `place` (this-computer or container); 0 when it is open or already so."""
    from . import publish

    if cfg.get('mode') != 'real':
        raise FactoryError(
            words.say(
                'This project is not marked as real work, so there is no place to choose',
                'Practice work runs its agents on this computer already, with nothing recorded',
                "Run set-up and answer real (in the project's folder, with gh signed in: gh auth login), "
                'or leave it as it is',
            )
        )
    if sandbox.runtime(cfg) != 'none':
        raise FactoryError(
            words.say(
                'A container is named for this project, so its agents run there',
                'A choice to run them here would change nothing',
                'Leave it as it is',
            )
        )
    if sandbox.settings(cfg)['where'] == place:
        out('already recorded: agents run in %s' % ('a container' if place == 'container' else 'this computer'))
        return 0
    if place == 'this-computer' and not accepted(ask, out):
        raise FactoryError(
            words.say(
                'Nothing was recorded: those were not the words',
                'Agents would go on being refused here',
                'Run the same command again and type exactly: %s' % CONFIRM,
            )
        )
    rel = os.path.relpath(str(config_path(root)), str(root))
    text, _sha = builder.file_on(cfg['main'], rel)
    try:
        body = json.loads(text or '')
    except ValueError:
        raise FactoryError(
            words.say(
                'The settings on %s cannot be read' % cfg['main'],
                'No choice can be recorded on top of them',
                'Run set-up again',
            )
        ) from None
    body['sandbox'] = dict(body.get('sandbox') or {}, where=place)
    if not publish.open_settings_pr(
        builder, cfg['main'], [(rel, json.dumps(older.restamp(body), indent=2) + '\n')], out
    ):
        out('main already holds this choice: there is nothing to merge.')
        return 0
    out('Approve it on the page. Until you do, nothing changes.')
    return 0
