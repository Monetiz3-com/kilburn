"""What the kit reads of the one folder a box can write (`hookrec`, docs/CODEX.md): the guard's events, its count of
refusals, a park file and its record of the calls it was asked about. Everything in it was written from the agent's
side, so it is read with care and said in the kit's own words: a file is opened without following a link and without
waiting, must be a plain file by its own descriptor, and is read up to a stated size; anything else there (a pipe, a
link, a folder, a device, an oversize file, a file that vanishes) is a stop of its own, never "nothing there", because
it is what an agent hiding a stop would make; and a row's own words are never printed: the kit's fixed sentence for its
rule is, marked as the box's report. It reads and says; the runner acts. The reading of the folder and the stop line
for what cannot be read are `plain_lines` and `BAD` in `sfk/hook.py`."""

import json

MAX_BYTES = 1000000  # of any one file in the folder the box writes; a larger one is not read, and is a stop
STOP = 'the box left something in its record that is not a plain file: the card is parked'
AS_REPORTED = ' (as the box reports it)'
WORDS = {  # the kit's own sentence for each refusal the card tells the owner of
    'task-paths': "a change to a file outside the task's paths",
    'acceptance': 'a change to an acceptance test',
    'closed-dir': 'a change to a folder agents may not edit',
    'kit': "a change to the kit's own files",
    'factory-files': "a change to the factory's own files",
    'outside-worktree': "a change outside the task's own folder",
    'unknown-target': 'a change to a place the guard could not read',
}


def row(line):
    """A line as a JSON object, else None: any other JSON, text that is not JSON, and a nesting too deep to parse (a
    RecursionError is one more way a line is not an object) are the same answer."""
    try:
        found = json.loads(line)
    except Exception:  # noqa: BLE001
        return None
    return found if isinstance(found, dict) else None
