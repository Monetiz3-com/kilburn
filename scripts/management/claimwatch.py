"""When this computer first saw the tip of the runner's claim, kept in a small file inside the project's git folder so a
runner started afresh each pass learns how long the claim has been silent. Both readings are this computer's own clock,
which is why a wall-clock time is right here (the time written in a claim is not). What the silence means is decided in
`sfk/halts.py`."""

import json
import os
import sys

SAID = set()  # the paths whose unwritable folder was said
UNWRITABLE = (
    "runner: this folder's git directory cannot be written: a runner started afresh here will not take over a "
    'silent claim; use `factory takeover`'
)


def first_seen(path, tip, now):
    """The time (seconds) this computer first saw `tip`, from the file at `path`; `now`, and the file rewritten, when
    the file is missing, unreadable, names another tip, or holds a time in the future."""
    try:
        with open(path) as f:
            held = json.load(f)
        if held['tip'] == tip and 0 <= held['at'] <= now:
            return held['at']
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        with open(path, 'w') as f:
            json.dump({'tip': tip, 'at': now}, f)
    except OSError:  # a folder that cannot be written: the watch is this process's own, and that is said once
        if path not in SAID:
            SAID.add(path)
            print(UNWRITABLE, file=sys.stderr)
    return now


def where(git_dir):
    return os.path.join(git_dir, 'factory-claim-seen')
