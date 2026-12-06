"""A requirement the trace says is new ("nothing exists for this yet") is set beside what the code map finds for the
words the plan searched. It is a note and never a refusal: a word found by chance proves nothing, a word not found
proves nothing either, and the plan's checker reads both. The plan's own files (the trace, the PRD, the functional
spec) hold those words by construction and are left out."""

import json
import re
import time
from pathlib import Path

from sfk import codemap, leaks
from sfk.common import FactoryError, git

MOST_WORDS, MOST_HITS = 3, 2
TOTAL_SECONDS = 60  # for the whole check: a large main is searched for each phrase, and the check is not worth minutes
PLAN = ('docs/plan/', 'docs/program/', 'docs/functional/')  # where the words are said, not where the code is


STORE = '.factory/work/plan-check-code.json'  # what was searched for one commit of main: a second run goes on from it


def _kept(root, commit):
    try:
        got = json.loads(Path(root, STORE).read_text(encoding='utf-8'))
        return got['done'] if got.get('commit') == commit and isinstance(got.get('done'), dict) else {}
    except (OSError, ValueError, AttributeError, KeyError):
        return {}


def _keep(root, commit, done):
    """True when what was searched is kept (a folder that cannot be written promises nothing)."""
    from chatstart import filesafe

    try:
        filesafe.write(root, STORE, json.dumps({'commit': commit, 'done': done}) + '\n')
        return True
    except (OSError, FactoryError):
        return False


def notes(root, ref, claims):
    """One note for each requirement of `claims` ({id: the words searched, comma apart}) whose words the map finds. The
    whole search has one deadline (`TOTAL_SECONDS`): past it no more phrases are searched, and a last note says how many
    requirements were checked of how many, which were not reached, and that the same command goes on from what was
    kept for this commit of main (a requirement whose words are unchanged is not searched again)."""
    commit = git(root, 'rev-parse', ref, check=False).stdout.strip()
    done, out, end = _kept(root, commit) if commit else {}, [], time.monotonic() + TOTAL_SECONDS
    todo, left, can = (
        sorted(claims.items(), key=lambda kv: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', kv[0])]),
        [],
        bool(commit),
    )
    for rid, said in todo:
        if done.get(rid, {}).get('words') == said:
            out += done[rid]['notes']
            continue
        if time.monotonic() > end:
            left.append(rid)
            continue
        mine = []
        for phrase in [x for x in said.split(',') if x.strip()][:MOST_WORDS]:
            found = codemap.ask(root, ref, 'find', phrase.split()) or {}
            hits = [h for h in found.get('hits') or [] if not h['path'].startswith(PLAN)]
            if hits:
                shown = '; '.join(
                    '%s %s' % (h['path'] + (':%d' % h['line'] if h.get('line') else ''), leaks.safe(h['text'], 60))
                    for h in hits[:MOST_HITS]
                )
                cut = ' (the search was cut short)' * bool(found.get('cut'))
                mine.append(
                    '%s says nothing exists for it, but the code has %d hit(s) for "%s"%s: %s. '
                    'the search is not a proof either way'
                    % (rid, len(hits), leaks.safe(phrase.strip(), 40), cut, shown)
                )
        out += mine
        done[rid] = {'words': said, 'notes': mine}
        can = can and _keep(root, commit, done)
    if left:
        out.append(
            'the search of the code for what the plan calls new was stopped at its time limit of %d seconds after '
            '%d of %d requirements (not searched: %s%s): the others were not searched, which proves nothing either '
            'way%s'
            % (
                TOTAL_SECONDS,
                len(todo) - len(left),
                len(todo),
                ', '.join(left[:5]),
                ' and %d more' % (len(left) - 5) if len(left) > 5 else '',
                '. Run the same command again to go on: what was searched is kept for this commit of main' * can,
            )
        )
    return out
