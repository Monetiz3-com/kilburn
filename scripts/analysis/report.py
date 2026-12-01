"""The report after set-up, in plain words: what was read, how much of it a model has described, who wrote and who
checked it, what the checker dropped, and what is left; with one kept paragraph beside one dropped paragraph and the
reason, so the owner sees what a drop looks like. Only the stored numbers and the map's own numbers are used: no
model is run. Every analysis text it prints carries the label and the freshness words; with the setting off it says
nothing."""

import codemap
from codemap import builder, query

from sfk.common import git

from . import run as bound
from . import store, words
from .ask import data, landings_ago

# a paragraph made up for the report and marked so: shown only when the checker has dropped nothing yet
SEEDED = (
    'The billing code sends every invoice by post.',
    'the line quoted for it is not in that file',
)


def rounded(n):
    """A number in words the owner reads, not a count to the digit: 'about 3 thousand', 'about 1.2 million'."""
    if n >= 1000000:
        return 'about %.1f million' % (n / 1000000)
    return 'about %s' % ('{:,}'.format(round(n, -3) if n >= 10000 else round(n, -2) if n >= 1000 else n))


def records(root, areas):
    """[(area id, its record)] for every area that has one (an area whose paragraphs were all dropped has a record)."""
    return [(a, r) for a in areas for r in [store.read(root, a)] if r]


def tools(rs):
    """(who wrote, who checked, whether the checking was by the same family) from the stored paragraphs."""
    paragraphs = [p for _, r in rs for p in r['paragraphs']]
    wrote = sorted({(p.get('writer') or {}).get('tool') for p in paragraphs} - {None})
    checked = sorted({(p.get('checker') or {}).get('tool') for p in paragraphs} - {None})
    return wrote, checked, any(p.get('verdict') == 'same family' for p in paragraphs)


def report(root, ref, cfg):
    """The lines of the report for the project at `ref` ([] when the owner said no analysis: pressing Enter)."""
    if cfg.get('analysis') != 'on':
        return []
    commit = builder.ensure(root, ref)
    top = codemap.top(str(root), commit)
    areas = [a['id'] for a in top['areas']]
    state, rs = store.status(root, commit, areas), records(root, areas)
    shares = [v['share'] for v in top['limits']['imports'].values() if v.get('share') is not None]
    imports = ', and %d%% of the imports followed' % round(100 * sum(shares) / len(shares)) if shares else ''
    out = [
        'I read your code: %d areas and %s lines%s.' % (len(areas), rounded(top['totals']['code_lines']), imports),
        'I described %d of the %d areas (%d paragraphs, %d still up to date, %d out of date)%s.'
        % (
            state['described'],
            len(areas),
            state['paragraphs'],
            state['fresh'],
            state['stale'],
            ', and %d wait for the check' % state['waiting_check'] if state['waiting_check'] else '',
        ),
    ]
    wrote, checked, same = tools(rs)
    if wrote:
        out.append('%s wrote them.' % ', '.join(wrote) + (' %s checked them.' % ', '.join(checked) if checked else ''))
    if same:
        out.append('The same tool checked them as wrote them, so the checking is weaker than with two.')
    dropped = [(a, d) for a, r in rs for d in r.get('dropped') or ()]
    out.append(
        'The checker dropped %d paragraph%s because their quoted lines did not support them.'
        % (len(dropped), '' if len(dropped) == 1 else 's')
        if dropped
        else 'The checker has dropped none so far.'
    )
    left = len(areas) - state['described']
    if left:
        runs = 2 * left
        hours = runs * float(cfg.get('agent_timeout_minutes') or 0) / 60
        per_day = int(cfg.get('analysis_runs_per_day') or 0)
        out.append(
            'To describe the other %d area%s: up to %d more run%s%s%s.'
            % (
                left,
                's' * (left != 1),
                runs,
                's' * (runs != 1),
                '; a run is stopped at its time limit, so at most %d hour%s' % (round(hours), 's' * (round(hours) != 1))
                if hours
                else '',
                ' (at most %d runs a day)' % per_day if per_day else '',
            )
        )
    held = store.blobs(root, commit)
    for area, rec in rs:
        for p in rec['paragraphs']:
            if store.fresh(p, held):
                ago = landings_ago(root, p.get('commit'), commit)
                quote = (p.get('quotes') or [{}])[0]
                out.append(
                    'Kept (%s): %s'
                    % (area, words.labelled(data(p['text'], 300), str(p.get('commit') or commit), ago, True))
                )
                if quote.get('quote'):
                    out.append('  [%s: %s]' % (data(quote.get('path'), 120), data(quote['quote'], 120)))
                break
        else:
            continue
        break
    if dropped:
        area, d = dropped[0]
        out.append('Dropped (%s): %s' % (area, words.LABEL % commit[:12]))
        out.append('  %s (%s)' % (data(d.get('text'), 300), data(d.get('reason'), 120)))
    else:
        out.append(
            'Nothing has been dropped yet. So that you know what a drop looks like, here is a paragraph made up for '
            'this report (it is not from your code, and nothing of yours was dropped):'
        )
        out.append('  Made up, not yours: %s (%s)' % SEEDED)
    out.append('These are orientation for the planner and the builders; nothing that decides a merge reads them.')
    return out


def commit_of(args, default='HEAD'):
    """(the commit named by `--commit COMMIT`, or `default`; the words left over), or (`default`, None) when `--commit`
    has no value: the value is taken by its place, so a word equal to it elsewhere stays."""
    if '--commit' not in args:
        return default, list(args)
    at = args.index('--commit')
    if at + 1 >= len(args):
        return default, None
    return args[at + 1], args[:at] + args[at + 2 :]


def status(root, args):
    """The analysis counted against the map's areas, in plain words, with no model: `status [--commit REF]` (what the
    command line of the analysis asks of this). 0 when it answered."""
    if args[:1] != ['status']:
        print('factory analysis: status counts what the analysis holds against the map (no model is run)')
        return 2
    ref, rest = commit_of(args[1:])
    if rest is None or rest:  # `--commit` with no value, or words that are not an option of this command
        print('factory analysis status: the one option is --commit, which takes a commit, such as HEAD')
        return 2
    commit = git(root, 'rev-parse', ref, check=False).stdout.strip()
    top = query.top(root, commit) if commit else None
    if not top:
        print('No map is built for %s, so there are no areas to count: run `factory map build` first.' % ref)
        return 1
    s = store.status(root, commit, [a['id'] for a in top['areas']])
    print(
        '%d of %d areas described; %d paragraphs: %d fresh, %d stale%s.'
        % (
            s['described'],
            s['areas'],
            s['paragraphs'],
            s['fresh'],
            s['stale'],
            '; %d waiting for the check' % s['waiting_check'] if s['waiting_check'] else '',
        )
    )
    left = bound.load(root)
    if left.get('waiting'):
        why = ": the day's runs are used" if left.get('capped') else ''
        print('%d areas wait to be described or described again%s.' % (left['waiting'], why))
    return 0
