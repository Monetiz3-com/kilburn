"""The page's notes about waits and stops: a model side that waits, test servers that never start, a full run that
failed or is overdue. The holds, the statuses and the full run are decided and kept by `sfk/runner.py`,
`sfk/gateprofile.py` and `sfk/fullrun.py`; these only say them."""

import re
from datetime import datetime, timezone

from chatstart import precheck

from sfk import fullrun, gateprofile, runner, use, words
from sfk.common import made_by, makers, now


def deadline_said(minutes):
    """How long a wait may last, in the plainest unit: whole hours, else minutes (never "0 hours")."""
    hours = minutes // 60
    if minutes % 60 or not hours:
        return '%d minute%s' % (minutes, '' if minutes == 1 else 's')
    return '%d hour%s' % (hours, '' if hours == 1 else 's')


def side_wait_notes(gh, cfg):
    """Page lines for the model sides that wait: a lost sign-in needs the owner at once; a usage limit needs nobody and
    says when the factory tries again. Read from the cards' own state, as the sides' waits are."""
    me = cfg['accounts'].get('runner') or gh.login()
    out = []
    for side, w in sorted(runner.all_holds(gh, cfg, me, gh.issues(cfg['label'])).items()):
        who = runner.side_names(cfg, side)
        who = who[0].upper() + who[1:]
        if w['why'] == 'not signed in':
            out.append(
                words.say(
                    '%s is signed out' % who,
                    'Nothing on that side can run until it is signed in again',
                    precheck.side_says(cfg, side) or 'Sign in again on the computer that runs the factory',
                )
            )
        elif w['why'] == 'day limit':
            out.append(
                words.say(
                    "%s has reached the day's limit of use you set (%s)" % (who, w['what']),
                    'No new work starts on that side until %s; what is running finishes, and the kit counts what the '
                    'tools report, not what a subscription charges' % runner.local_clock(w['until']),
                    'Wait, or raise the limit (day_limit_tokens or day_limit_minutes) if you want it to go on',
                )
            )
        elif w['why'] == 'usage limit':
            since = ' since %s' % runner.local_clock(w['since']) if w.get('since') else ''
            reset = (
                'the tool said when its limit resets'
                if w.get('told')
                else 'the tool gave no time, so the factory asks again every %d minutes' % cfg['wait_retry_minutes']
            )
            out.append(
                words.say(
                    '%s has used up its usage limit%s' % (who, since),
                    'There is nothing to do: the factory tries again at %s (%s)'
                    % (runner.local_clock(w['until']), reset),
                    'Wait, or raise the limit with the AI provider if this keeps happening; a card that has waited %s '
                    'is handed to you' % deadline_said(cfg['wait_deadline_minutes']),
                )
            )
    out += [
        words.say(x, 'A day limit in tokens counts nothing for it', 'Use a limit in minutes for it')
        for x in use.blind(gh, cfg, me)
    ]
    return out


def stuck_notes(gh, cfg):
    """Page lines: the servers never start. A change "not run" for that reason longer than the deadline, in the
    machine's grade or in the runner's own gate, is not a quiet wait any more: it is the first thing the page says."""
    limit = float(cfg.get('gate_servers_deadline_minutes', gateprofile.DEADLINE_MINUTES)) * 60
    out = []
    for pr in sorted(gh.open_prs(), key=lambda p: p['number']):  # only the newest status of a head counts
        sha = (pr.get('head') or {}).get('sha')
        for st in (next(made_by(gh, sha, c, makers(cfg)), None) for c in ('factory/grader', 'factory/test')):
            text, since = (st or {}).get('description') or '', (st or {}).get('created_at')
            if text.startswith('not run: the hidden checks folder is missing') and not out:
                out.append(
                    words.say(
                        "The machine's folder of hidden checks is missing or unreadable, so changes are not graded",
                        'No card is blamed and no attempt is used, and nothing lands until it is back',
                        'Restore the folder on the computer that runs the machine, or run the hidden-checks sync',
                    )
                )
            if (
                short := re.match(
                    r'not run: the checks machine has too little disk: it needs about \d+ MB and \d+ MB are free: '
                    r'free at least (\d+) MB',
                    text,
                )
            ) and not out:
                out.append(
                    words.say(
                        'The checks machine has too little disk, so changes are not graded',
                        'No card is blamed and no attempt is used; each change is graded by itself when room returns',
                        'Free %s MB on the computer that runs the machine' % short.group(1),
                    )
                )
            m = re.match(r'not run: the test servers did not start \(exit \d+(?:: (.*))?\)', text)
            if m and since:
                began = datetime.strptime(since, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
                if (now() - began).total_seconds() > limit:
                    out.append('the test servers do not start: %s (since %s)' % (m.group(1) or 'no output', since))
    return out[:1]


def full_run_notes(gh, cfg, root):
    """The page's first item: the full run failed, with the change most likely to have broken it, or is overdue."""
    if not fullrun.needed(cfg):
        return []
    st = fullrun.state(gh, cfg, root)
    bad, last = st.get('failed'), fullrun.age_hours(st.get('passed_at'))
    if bad and (last is None or (fullrun.age_hours(bad.get('at')) or 0) < last):
        who = (
            'most likely the change "%s" (%s)' % (bad['title'], bad['change'])
            if bad.get('title')
            else 'one of the %s changes since it last passed' % bad.get('count', 'several')
        )
        return [
            words.say(
                'The full run of main failed (%s)' % bad.get('why', ''),
                'Single changes passed because each ran only what it reaches; this one is %s' % who,
                'Look at that change first',
            )
        ]
    if last is None or last > 2 * float(cfg.get('full_run_hours', 24)):
        return [
            words.say(
                'The full run of main is overdue',
                'It has never passed' if last is None else 'It last passed %s' % words.ago(st['passed_at']),
                'Nothing is released until it passes: the machine runs it on its next pass',
            )
        ]
    return []
