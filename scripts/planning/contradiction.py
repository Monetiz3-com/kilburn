"""A requirement the trace says is new ("nothing exists for this yet") is set beside what the code map finds for the
words the plan searched. It is a note and never a refusal: a word found by chance proves nothing, a word not found
proves nothing either, and the plan's checker reads both. The plan's own files (the trace, the PRD, the functional
spec) hold those words by construction and are left out."""

import time

from sfk import codemap, leaks

MOST_WORDS, MOST_HITS = 3, 2
TOTAL_SECONDS = 60  # for the whole check: a large main is searched for each phrase, and the check is not worth minutes
PLAN = ('docs/plan/', 'docs/program/', 'docs/functional/')  # where the words are said, not where the code is


def notes(root, ref, claims):
    """One note for each requirement of `claims` ({id: the words searched, comma apart}) whose words the map finds. The
    whole search has one deadline (`TOTAL_SECONDS`): past it no more phrases are searched, and a last note says how many
    requirements were checked of how many (the others were not searched: that proves nothing either way)."""
    out, end = [], time.monotonic() + TOTAL_SECONDS
    todo = sorted(claims.items())
    for n, (rid, said) in enumerate(todo):
        if time.monotonic() > end:
            out.append(
                'the search of the code for what the plan calls new was stopped at its time limit of %d seconds after '
                '%d of %d requirements: the others were not searched, which proves nothing either way'
                % (TOTAL_SECONDS, n, len(todo))
            )
            break
        for phrase in [x for x in said.split(',') if x.strip()][:MOST_WORDS]:
            found = codemap.ask(root, ref, 'find', phrase.split()) or {}
            hits = [h for h in found.get('hits') or [] if not h['path'].startswith(PLAN)]
            if hits:
                shown = '; '.join(
                    '%s %s' % (h['path'] + (':%d' % h['line'] if h.get('line') else ''), leaks.safe(h['text'], 60))
                    for h in hits[:MOST_HITS]
                )
                cut = ' (the search was cut short)' * bool(found.get('cut'))
                out.append(
                    '%s says nothing exists for it, but the code has %d hit(s) for "%s"%s: %s. '
                    'the search is not a proof either way'
                    % (rid, len(hits), leaks.safe(phrase.strip(), 40), cut, shown)
                )
    return out
