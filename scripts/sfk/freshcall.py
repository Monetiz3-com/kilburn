"""Kilburn's own call on a folder that has a past: a new project, a new home or in place. One table over measured facts,
by rules and never by a model; no text of the old way is read as an instruction. The look that measures the facts and
every sentence are `freshstart/look.py` and `freshstart/callwords.py`.

FACTS: a dict that holds every name below, each of its own type, or the answer is 'ask' (never a guess). Counts are
whole numbers from zero: `files` (the project's own files, the kit's own and its archive left out), `commits`,
`source` (source files), `old_files` and `old_bytes` (the size of the old way). Each of these is true or false:
`notes_only` (all the files are notes or pages), `archive` (the kit's own archive is in the folder), `git`, `origin`
(a remote is set), the hazards `older_install`, `timed_job_writes` (a scheduled job that writes), `merge_hooks`
(project git hooks that act on merge), `checks_read_instruction_files`, `deploy_sign`, `outside_wiring` (what deploys
is wired outside the repository: files cannot show it), `harmless` (only small instruction files) and the owner's
`must_stay` ("the repository must stay") and `typed_new_home` (the typed "new home" that answers the deploy
question). `new_repo` is text: only 'yes' lets a new private repository be made; any other text means no."""

from .common import DEFAULTS

HAZARDS = (
    'older_install',
    'timed_job_writes',
    'merge_hooks',
    'checks_read_instruction_files',
    'deploy_sign',
    'outside_wiring',
    'large',
)
STRONG = (
    'timed_job_writes',
    'large',
    'checks_read_instruction_files',
)  # each alone puts the old way out of the repository's reach
BOOLS = (
    'notes_only', 'archive', 'git', 'origin', 'older_install', 'timed_job_writes', 'merge_hooks',
    'checks_read_instruction_files', 'deploy_sign', 'outside_wiring', 'harmless', 'must_stay', 'typed_new_home',
)  # fmt: skip
COUNTS = ('files', 'commits', 'source', 'old_files', 'old_bytes')
QUESTION_DEFAULT = 'in_place'  # what a 'question' answer means until the owner types "new home"


def unreadable(f):
    """The names of the facts that are missing or of the wrong type (a bool is no count, and a count is no bool)."""
    bad = [k for k in BOOLS if type(f.get(k)) is not bool]
    bad += [k for k in COUNTS if type(f.get(k)) is not int or f[k] < 0]
    return bad + ['new_repo'] * (not isinstance(f.get('new_repo'), str))


def fresh_call(facts, cfg=None):
    """(answer, reasons, duties): the answer is 'ask', 'new', 'in_place', 'new_home' or 'question' (a deploy that the
    owner cannot stop: both consequences are put to the owner, QUESTION_DEFAULT stands until "new home" is typed);
    reasons are the keys of every hazard found, or of the row that decided; duties are what an in-place answer keeps.
    A size setting that is not a whole number above zero is the default, and `default:<name>` says so."""
    c = dict(DEFAULTS, **(cfg or {}))
    bad = [k for k in ('fresh_old_files', 'fresh_old_bytes') if type(c[k]) is not int or c[k] <= 0]
    answer, why, duties = _call(facts, dict(c, **{k: DEFAULTS[k] for k in bad}))
    return answer, why + ['default:' + k for k in bad], duties


def _call(f, c):
    if not isinstance(f, dict) or (bad := unreadable(f)):
        return 'ask', ['unreadable:%s' % k for k in (bad if isinstance(f, dict) else ['facts'])], []
    found = dict(f, large=f['old_files'] > c['fresh_old_files'] or f['old_bytes'] > c['fresh_old_bytes'])
    hazards = [h for h in HAZARDS if found[h]]
    rows = (
        ('notes_only', f['files'] and f['notes_only']),
        ('archive', f['archive'] and not f['files']),
        ('empty', not f['files']),
        ('no_history', f['git'] and not f['commits'] and not f['origin'] and not f['source']),
    )
    row = next((name for name, hit in rows if hit), '')
    if row:
        if hazards or f['must_stay']:  # a new project that holds a danger: the facts disagree, a person decides
            return 'ask', ['disagree:' + row] + hazards + ['must_stay'] * f['must_stay'], []
        return ('ask' if row == 'notes_only' else 'new'), [row], []
    due = [] if f['git'] else ['git_first']  # existing, in no repository: nothing is written until git is started
    lead = [] if f['git'] else ['not_git']
    may, strong = f['new_repo'] == 'yes', any(h in hazards for h in STRONG)
    deploys = 'deploy_sign' in hazards
    if f['must_stay']:
        return 'in_place', lead + hazards + ['must_stay'], due + hazards + ['every_gate']
    if (deploys or 'outside_wiring' in hazards) and may and (strong or (deploys and 'outside_wiring' in hazards)):
        return ('new_home', hazards, []) if f['typed_new_home'] else ('question', lead + hazards, due + hazards)
    if strong and may:
        return 'new_home', hazards, []
    if not hazards:
        return (
            'in_place',
            lead + ['harmless' if f['harmless'] else 'healthy'],
            due + ['keep_visible'] * f['harmless'],
        )
    return 'in_place', lead + hazards, due + hazards
