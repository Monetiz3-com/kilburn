"""`factory fresh --look`: asks the first question, reads the project, and says what it found (each finding with where
it was read), the call in one sentence, every reason, every duty and the exact next command. It writes nothing."""

import hashlib
import json
import shlex
import sys
from pathlib import Path

from hostos import textio

from sfk import approvals, common, freshcall, setupstops

from . import callwords, look, newhome, older, recordsplace, signscan, unknown
from . import duties as duty_state

FIRST = (
    'May I make a new private repository for this project? '
    'It may be forbidden by your organisation (yes / no / not sure)'
)
WIRING = (
    'Is a deploy wired outside this repository (a hosting service, a server), where you cannot stop it '
    '(yes / no / not sure)'
)
SAID = {'y': 'yes', 'yes': 'yes', 'n': 'no', 'no': 'no', 'not sure': 'unsure', 'unsure': 'unsure', 's': 'unsure'}


def check(v):
    return None if str(v).strip().lower() in SAID else 'say yes, no or not sure'


def folder_of(root, a):
    """Where a new home is made: the folder named, else one beside this project."""
    top = Path(root).resolve()
    return Path(a.folder).resolve() if a.folder else top.parent / (top.name + '-kilburn')


def plan(root, a, cfg=None, out=None):
    """The one plan a new home is recorded for: the source and its commit, the new folder, the new repository's name
    (`account/name`; the account defaults to the one that owns this project's repository)."""
    top = Path(root).resolve()
    folder = folder_of(root, a)
    commit = look._git(top, 'rev-parse', 'HEAD') or ''
    owner = str((cfg or {}).get('repo') or _try_owner(top)).split('/')[0]
    name = a.repo_name or ('%s/%s' % (owner, folder.name) if owner else folder.name)
    leave_out, why = newhome.left_out(top, commit.strip(), (), out) if commit.strip() else ([], {})
    return {
        'source': str(top),
        'commit': commit.strip(),
        'folder': str(folder),
        'repo': name,
        'leave_out': leave_out,
        'keep_workflows': [],  # the command offers no choice of kept workflows yet: the path stays for a later one
        'reasons': why,  # not in the plan's key: the key covers the paths
        'uses': getattr(why, 'uses', {}),
        'unread': len(getattr(why, 'unread', ())),
        'secrets': getattr(why, 'secrets', 0),
    }


def _try_owner(top):
    from . import repo

    try:
        return repo.detect_repo(top)
    except Exception:  # noqa: BLE001  (no address to read: the owner names the account)
        return ''


def plan_name(p):
    """What the owner types to say yes to exactly this plan: the core's own name for it."""
    return setupstops.plan_key(p)[2]


def stay_name(root, got):
    """What the owner types to say yes to staying in place with exactly these duties, at this commit."""
    from . import duties

    commit = (look._git(root, 'rev-parse', 'HEAD') or '').strip()
    seen = json.dumps([str(Path(root).resolve()), commit, duties.entries(got[3][2], got[2])])
    return 'in-place-' + hashlib.sha256(seen.encode()).hexdigest()[:10]


def exact(a, name, p=None, records=''):
    """The one command that carries out the plan this look printed (its name is in it: another plan is refused)."""
    more = (
        ['--answers', str(Path(a.answers or '.').resolve())] * bool(a.answers)  # one spelling: the real one
        + ['--must-stay'] * bool(a.must_stay)
        + ['--new-home'] * bool(p and a.new_home)
    )
    more += ['--folder', str(Path(p['folder']).resolve()), '--repo-name', p['repo']] if p else []
    more += ['--records', str(Path(records).resolve())] * bool(records)
    return ' '.join(['factory fresh --yes'] + [shlex.quote(x) for x in more] + ['--plan', shlex.quote(name)])


def whole_list(a, p):
    """The file that holds the whole list of what a new home leaves out, beside the chat's answers file (the one place
    outside the project a look may write to), or '' when there is none to write beside or nothing to list."""
    if not (a.answers and p['leave_out']):
        return ''
    where = Path(a.answers).with_name(Path(a.answers).stem + '-left-out.txt')
    try:
        textio.write_text(where, '\n'.join(lists(p)) + '\n')
    except OSError:
        return ''
    return str(where)


def lists(p, cap=None, whole=''):
    """The plan in plain lines: where from and at which commit, the new folder, the repository's name, every path left
    out under its reason (each name cleaned for the terminal; whole, or `cap` and a count for each reason), the master
    document that is moved, and every hosted workflow that comes along."""
    clean, why = newhome.plain, p.get('reasons') or {}
    out = ['  from the old project %s at commit %s' % (clean(p['source']), p['commit'])]
    out += ['  into the new folder %s' % clean(p['folder']), '  as the new private repository %s' % clean(p['repo'])]
    moved = [x for x in why if why[x] == newhome.CAUSES['master']]
    every = list(p['leave_out']) + [x for x in moved if x not in p['leave_out']]  # the yes lists the moved one too
    out += ['  left out of the copy, %d path(s), each under its reason:' % len(every)] * bool(every)
    for reason, mine in newhome.cause_order(why, every):
        out += ['  left out, %s (%d files):' % (reason or 'named in the plan', len(mine))]
        out += ['    ' + clean(x) + (' (%s)' % k if k else '') for x, k in (mine if cap is None else mine[:cap])]
        if cap is not None and len(mine) > cap:
            out += ['    and %d more' % (len(mine) - cap)]
    out += ['  nothing is left out'] * (not every)
    out += ['  all %d paths, each with its reason, are in the file %s' % (len(every), whole)] * bool(whole)
    for x, by in sorted((p.get('uses') or {}).items()):
        out += [
            '  kept files that use %s: %s' % (clean(x), ', '.join(map(clean, by[:5])) + ' and more' * (len(by) > 5))
        ]
    out += ['  ' + newhome.USES_SAY] * bool(p.get('uses'))
    out += ['  ' + newhome.KEEP_BACK] * bool(p.get('secrets'))
    out += ['  ' + newhome.unread_say(range(p['unread']))] * bool(p.get('unread'))
    if moved:
        out += [
            '  the old master requirements document is moved to %s%s: it is kept there as history'
            % (newhome.HISTORY, clean(Path(moved[0]).name))
        ]
    out += ['  hosted workflows that come along:'] + ['    ' + clean(x) for x in p['keep_workflows']]
    out += ['  no hosted workflow comes along; an engineer adds what the new home needs'] * (not p['keep_workflows'])
    return out + ['  the short code at the end of the name you type stands for the left-out and kept lists']


KEYS = (
    'new_repo',
    'outside_wiring',
    'must_stay',
    'release_none',
    'project',
)  # the keys an answers file of the look may hold


def typed(prompt):
    """A question at the terminal; with none, the way out is the answers file (the command asks, not set-up)."""
    try:
        return input(prompt)
    except EOFError:
        raise common.FactoryError(
            'input ended before "%s" was answered: ask at a terminal, or give the answers in a file (--answers FILE)'
            % prompt[:80]
        ) from None


def source(ask, key, treated):
    """Where an answer came from: the owner's, or a default a file left to stand (said, never called the owner's)."""
    return 'not said: taken as not sure, so treated as ' + treated if key in ask.defaulted else 'your answer'


def decide(a, root, cfg):
    """Asks the first question, reads the project and makes the call: (facts, sources, named, call). Writes nothing."""
    from onboarding import wizard  # at the call: the wizard imports this package

    said = json.loads(Path(a.answers).read_text(encoding='utf-8')) if a.answers else None
    if unknown := sorted(set(said or {}) - set(KEYS)):  # a wrong key would fall to its default without a word
        raise common.FactoryError(
            'the answers file holds a key I do not know: %s (it may hold %s)' % (', '.join(unknown), ', '.join(KEYS))
        )
    ask = wizard.Asker(ask=typed, answers=said, file=said is not None)
    ask.extra.update(('new_repo', 'outside_wiring'))
    ask.cmd = 'fresh --look' if a.look else 'fresh --yes'  # a refusal begins with the command the owner typed
    owner = {'new_repo': SAID[ask('new_repo', FIRST, 'not sure', check).strip().lower()]}
    if 'project' in (said or {}):  # the owner's word: new or existing, nothing else is taken for either
        word = said['project'].strip().lower() if isinstance(said['project'], str) else ''
        if word not in ('new', 'existing'):
            raise common.FactoryError(
                'project in the answers file must be new or existing, not %s' % str(said['project'])[:30]
            )
        owner['project'] = word
    sys.stderr.isatty() and print(
        callwords.READING, file=sys.stderr
    )  # before the steps that take long on a large project
    with signscan.fetching():  # a look is a careful place: the origin is asked (it may hold nothing yet), then read
        facts, sources, named = look.gather(root, owner)
    sources['new_repo'] = source(ask, 'new_repo', 'no')
    if facts['deploy_sign']:
        facts['outside_wiring'] = SAID[ask('outside_wiring', WIRING, 'not sure', check).strip().lower()] != 'no'
        sources['outside_wiring'] = source(ask, 'outside_wiring', 'yes')
    word = (said or {}).get('must_stay', 'no')  # read as the other answers are: yes, no or not sure (not sure stays)
    word = 'yes' if word is True else 'no' if word is False else word
    if why := check(word):
        raise common.FactoryError('must_stay in the answers file: %s' % why)
    facts['must_stay'] = bool(a.must_stay) or SAID[str(word).strip().lower()] != 'no'
    sources['must_stay'] = 'your answer' if a.must_stay or 'must_stay' in (said or {}) else 'not said: taken as no'
    sources['must_stay'] += ': not sure, treated as yes' * (SAID[str(word).strip().lower()] == 'unsure')
    if owner.get('project') == 'new' and not facts['files'] and facts['must_stay']:  # nothing is there to stay with
        facts['must_stay'], sources['must_stay'] = False, 'set aside: the folder is empty and you said it is new'
    if a.new_home:
        common.owner_asks('say new home', 'new home')
        facts['typed_new_home'], sources['typed_new_home'] = True, 'what you typed'
    return facts, sources, named, freshcall.fresh_call(facts, cfg)


def run(a, root, cfg):
    got = decide(a, root, cfg)
    facts, sources, named, (answer, reasons, duties) = got
    say = print
    duties = [d for d in duties if duty_state.still_open(root, cfg, d)]  # a duty done since the first look is not said
    say('What I found (and where I read it):')
    for k, v in facts.items():
        say('  %s: %s (%s)' % (callwords.LABELS[k], callwords.value(v), sources[k]))
    if gone := cfg.get('_unknown'):  # the keys an older version's settings file holds, which the door read around
        say('  settings of the older install that this version does not know: %s' % unknown.shown(gone))
    for line in unknown.nested(cfg):  # a key inside an object the kit knows: kept as it is, said in one line
        say('  ' + line)
    if duty_state.settled(cfg) and answer in ('in_place', 'question'):
        say('This project is set up and lands its work through the factory: no take-over is left to carry out.')
        return 0
    say('\nWhat I would do: %s' % callwords.answer(answer))
    say('Why:')
    for r in reasons:
        say('  - ' + callwords.reason(r, named.get(r, '')))
        if r == 'deploy_sign' and named.get('deploy_unread'):
            say('  - Some files were not read, so there may be more: %s.' % newhome.plain(named['deploy_unread']))
    for line in callwords.notes(facts, named):
        say('  - ' + line)
    if older.old_master(root) and answer in ('in_place', 'question'):
        say('  - ' + older.MASTER_LOOK)
    if stops := older.agent_stops(root):  # only when there are such hooks
        say(older.AGENT_STOPS % ', '.join(stops))
    if answer in ('in_place', 'question') and duties:
        say('What stays to be done:')
        for d in duties:
            say('  - ' + callwords.duty(d, named.get(d, '')))
    records = ''
    if answer == 'new_home':
        p = plan(root, a, cfg, say)
        say('The plan, which your yes is recorded for (a different commit, folder or name voids it):')
        whole = whole_list(a, p)  # a chat's look is cut to five of each reason, and the whole list is in a file
        say('\n'.join(lists(p, cap=5 if whole else None, whole=whole)))  # the yes shows them whole in any case
        say('  to say yes you type its name: %s' % plan_name(p))
        says = approvals.open_store(cfg, root)[0] is None
        say(callwords.TOUCHED)
        records = str(a.records or recordsplace.proposed(p['folder'])) if says else ''
        says and say(callwords.RECORDS_PLACE % records)
    first = callwords.GIT_FIRST * (answer == 'new' and not facts['git'])
    if answer in ('in_place', 'question') and '/' not in str(cfg.get('repo', '')):
        first = callwords.SETTINGS_WAIT + '. Then: ' if look.waiting_pr(root) else callwords.SET_UP_FIRST
    elif (
        'older_install' not in got[3][2]
        and answer in ('in_place', 'question')
        and (bad := look._try(common.config_problems, cfg, root))
    ):
        first = callwords.FIX_FIRST % '; '.join(bad[:2])  # the yes runs this very check: it is said before the yes
    later = answer in ('in_place', 'question') and bool(first)  # set-up changes what the plan's name is made of
    nxt = {'in_place': 'To stay in place with these duties: %s', 'new_home': 'To make the new home: %s'}
    here = exact(a, stay_name(root, got)) if answer in ('in_place', 'question') and not later else ''
    if answer == 'in_place' and not later:
        say('  to say yes you type its name: %s' % stay_name(root, got))
    if answer == 'question':
        nxt['question'] = 'To stay in place: %s. To choose a new home instead: factory fresh --look --new-home' % here
    elif answer == 'in_place':
        nxt['in_place'] %= here
    elif answer == 'new_home':
        nxt['new_home'] %= exact(a, plan_name(p), p, records)
    nxt.update({answer: callwords.LOOK_AGAIN + callwords.OR_NEW_HOME * (answer == 'question')} if later else {})
    say(
        "\nNothing was written in your files (a look may update git's own record of the origin).\nNext: "
        + first
        + nxt.get(
            answer, callwords.NEW_PROJECT_WORD if answer == 'ask' and not facts['files'] else callwords.NEXT[answer]
        )
    )
    return 0
