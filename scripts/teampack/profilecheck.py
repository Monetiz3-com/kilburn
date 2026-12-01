"""The profiles of a pack, seen from the pack reader: which of a pack's files are a profile and its fixtures, and the
commands each profile would have the kit run (`pack_commands`). What a profile may hold, and whether the output of its
tool is read as the fixtures say, is checked in the core (`sfk.pack`). Nothing here decides a grade: the reading of a
profile at grade time is `sfk.gateprofile`."""

import json
import re

PACK_FILE = re.compile(r'(?:\.factory/packs/)?([^/]+)/profiles/([\w.-]+)\.json')


def pack_profile_files(files):
    """[(pack, name, text, {path below the profile's folder: text})] for the profile files in `files` (path under
    .factory/packs/ -> text), by pack and name."""
    out = []
    for path in sorted(files):
        m = PACK_FILE.fullmatch(path)
        if m:
            folder = path[: m.end(1) + len('/profiles/')]
            out.append(
                (
                    m.group(1),
                    m.group(2),
                    files[path],
                    {k[len(folder) :]: v for k, v in files.items() if k.startswith(folder)},
                )
            )
    return out


def pack_commands(files):
    """[(what it is, the command in full)] of each profile in the packs' files: one test and all tests."""
    out = []
    for pack, name, text, _ in pack_profile_files(files):
        try:
            data = json.loads(text)
        except ValueError:
            continue
        # the check says "must be an object with its settings as an object"; there is nothing to list
        if not isinstance(data, dict):
            continue
        for what, cmd in (
            ('one test', (data.get('settings') or {}).get('acceptance_test_cmd')),
            ('all tests', data.get('all_cmd')),
        ):
            if cmd:
                out.append(('%s/%s: %s' % (pack, name, what), cmd))
    return out
