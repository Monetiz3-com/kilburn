"""The words and the shape of the runner's claim on `refs/factory/runner`. What decides (create only where absent, move
only as a fast-forward, when a silent claim is taken over) is in `sfk/halts.py`; this is what the claim says."""

import json

NO_CLAIM = 'I could not claim this project on GitHub, so I do not run: another runner may hold it'
GONE = 'This runner no longer holds the project: another one took it over, so nothing is written'


def message(ident, at, gen=1):
    """What a claim commit says: the runner's id, the time it was written and the generation (a count that rises each
    time the project passes to a new holder), and nothing else (the repository may be public, so no computer is named
    and the commit holds no file)."""
    return json.dumps({'id': ident, 'at': at, 'gen': gen})


def held(at, free, earlier=False):
    """Why this runner starts nothing: another holds the project. `at` is the time the claim says, `free` is when this
    runner will have watched it long enough to take it over."""
    from reporting import haltside

    return haltside.runner_holds(None, at, free, earlier)
