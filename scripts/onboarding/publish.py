"""The end of set-up: the settings reach main in one pull request, the labels and the page issue exist, and what is
left for the owner is printed as numbered steps, each one sentence. Nothing here asks for or holds a secret."""

import json

from freshstart import older
from setupguard import guard

from sfk.common import DEFAULTS, LOGIN_ENV, STAGES, FactoryError, merge

BRANCH = 'factory/setup'
LABELS = [('factory', '5319e7', 'a card the factory runner moves')]
LABELS += [('factory-page', 'ededed', "the factory's status page")]
LABELS += [('stage/' + s, 'c5def5', 'factory stage') for s in STAGES]
LABELS += [('decision', 'fbca04', 'a design choice that blocks a build: due in 24 h, with a Default: line')]
PAGE_TITLE = 'Factory status page'


def make_page_issue(gh, body, out):
    """The issue the status page is written into. An issue named in the settings is kept, never made twice."""
    if body.get('page_issue'):
        return body
    found = [  # a re-run before the merge finds the one set-up's own account made
        i
        for i in gh.issues('factory-page')
        if i.get('title') == PAGE_TITLE and i['user']['login'].lower() == gh.login().lower()
    ]
    if found:
        out('found the status page issue #%d' % found[0]['number'])
        return dict(body, page_issue=found[0]['number'])
    first = first_page(
        ['The page issue was made'],
        ['Set-up has not finished: run it again, and it carries on from the project as it is'],
    )
    n = gh.create_issue(PAGE_TITLE, first, ['factory-page'])[
        'number'
    ]  # a page from the first minute, never a blank one
    try:
        gh.pin_issue(n)
    except FactoryError:
        pass  # pinning is a nicety: the page works without it
    out('created the status page issue #%d' % n)
    return dict(body, page_issue=n)


def first_page(done, steps):
    """The page as set-up leaves it, before the first machine pass: what is done, and the steps left in order."""
    lines = [
        '<!-- factory-page -->',
        '# Kilburn status page',
        '',
        'Set-up wrote this page. The factory replaces it on its first pass.',
        '',
    ]
    lines += ['## Done'] + ['- ' + d for d in done]
    lines += ['', '## Steps left, in order'] + ['%d. %s' % (i, st) for i, st in enumerate(steps, 1)]
    return '\n'.join(lines) + '\n'


def joined(base, held, new):
    """(the settings text, the keys kept) when a file is written onto a pull request that is already open: a key this
    write changed against main is its own, and any other key is what the pull request holds (the other writer's part:
    set-up's answers or the duties of a fresh start). A file that is not a JSON object is the new text as it is."""
    try:
        b, h, n = (json.loads(x) for x in (base or '{}', held, new))
        assert all(isinstance(x, dict) for x in (b, h, n))
    except (ValueError, AssertionError):
        return new, []
    kept = [k for k in h if k not in n and k not in b or k in n and n[k] == b.get(k) and h[k] != n[k]]
    out = {k: (h[k] if k in kept else v) for k, v in n.items()} | {k: h[k] for k in kept if k not in n}
    return (json.dumps(older.restamp(out), indent=2) + '\n', kept) if kept else (new, [])


def open_settings_pr(builder, main, files, out, own=None):
    """One pull request from the builder account holding every file. Returns its number."""
    mine = dict(own or {})  # set-up's own files, as set-up wrote them, and no more
    mine.update(dict(files))
    branch = guard.usable_branch(builder, main, mine, BRANCH)  # a half-made branch of its own is replaced
    open_now = [p for p in builder.prs_for_branch(branch) if p.get('state', 'open') == 'open']  # not a merged one
    if open_now and builder.pr(open_now[0]['number']).get('mergeable') is False:  # GitHub: it conflicts with main
        out(
            'the settings pull request #%d conflicts with main (a hand edit of the file?): closed, opened again'
            % open_now[0]['number']
        )
        builder.close_issue(open_now[0]['number'])
        branch, open_now = guard.usable_branch(builder, main, mine, BRANCH), []
    if open_now:
        n = open_now[0]['number']
        updated, kept = 0, []
        for path, text in files:  # a later run with other answers brings the open pull request up to date
            old, sha = builder.file_on(branch, path)
            if old and path.endswith('.json'):
                text, more = joined(builder.file_on(main, path)[0], old, text)
                kept += more
            if old != text:
                builder.put_file(branch, path, text, 'Update %s from a later set-up run' % path, sha)
                updated += 1
        kept and out(
            'the open settings pull request already held %s: kept, and this run added its own part' % ', '.join(kept)
        )
        out(
            'the settings pull request #%d is already open%s: merge it yourself when it looks right, then run the same '
            'command again' % (n, '; updated %d file(s)' % updated if updated else '')
        )
        return n
    base = builder.branch_sha(main)
    if files and base and all(builder.file_on(main, p)[0] == t for p, t in files):  # a second set-up, same answers
        out('main already holds these settings: no settings pull request was opened, and there is nothing to merge')
        return 0
    made = builder.branch_sha(branch)  # a branch with no pull request is a publish that stopped half way
    if not base:
        raise FactoryError(
            'I could not find the branch %s on GitHub. The settings pull request cannot be opened without it. '
            'Check the repository name and your access, then run the same command again.' % main
        )
    if not made:
        builder.create_branch(branch, base)
    for path, text in files:
        _old, sha = builder.file_on(branch if made else main, path)
        builder.put_file(branch, path, text, 'Set up Kilburn: %s' % path, sha)
    n = builder.create_pr(
        branch,
        main,
        'Set up Kilburn',
        'The settings, plan templates and starter files that set-up wrote. Read them, then merge this yourself.',
    )['number']
    out('opened the settings pull request #%d as the builder account' % n)
    return n


def publish(body, files, config_rel, gh, builder, main, out, keep=None, fmt=None, own=None):
    """Labels, the page issue, then the pull request. `files` are (path, text) pairs besides the config. Returns
    (the body with the page issue's number, the pull request number)."""
    cfg = merge(DEFAULTS, body)
    mine = [(cfg['label'] if n == 'factory' else n, c, d) for n, c, d in LABELS]  # the card label may be changed
    for name, color, desc in mine + [(r, 'd93f0b', 'needs a second reviewer') for r in cfg['risk_labels']]:
        gh.create_label(name, color, desc)
    out('created the labels the flow uses')
    body = older.stamp(make_page_issue(gh, body, out))  # the stamp is the digest of what is written: with the number
    if keep:
        keep(body)  # the number is kept now, so a failure further on makes no second page issue
    text = json.dumps(body, indent=2) + '\n'
    if fmt:  # through the project's formatter, like every other file in the pull request
        text = fmt(config_rel, text)
    n = open_settings_pr(builder, main, [(config_rel, text)] + list(files), out, own)
    return body, n


def closing_steps(body, kept, env, org, pr, tokens):
    """What only the owner can still do, as sentences (the caller numbers them). `tokens` maps an account key to the
    name of its environment variable; one that is not set in `env` is named."""
    steps = []
    if org:
        steps.append(
            'Ask an administrator of your GitHub organisation to let the builder and reviewer accounts write here.'
        )
    unset = [
        var
        for key, var in tokens.items()
        if var and (body['accounts'].get(key) or kept.get(LOGIN_ENV.get(key, ''))) and not env.get(var)
    ]
    if unset:
        steps.append(
            'On the computer that runs the factory, store %s.'
            % (
                "each account's token in its own variable (%s)" % ', '.join(sorted(unset))
                if len(unset) > 1
                else "the account's token in its variable, %s" % unset[0]
            )
        )
    if body.get('merge_mode') == 'job' and body['accounts'].get('merger'):
        steps.append(
            'Create the account or app %s that lands work, give it write access, and store its token in %s.'
            % (body['accounts']['merger'], tokens.get('merger', 'FACTORY_MERGE_TOKEN'))
        )
    for svc in body.get('services', []):
        steps.append(
            'Store the secret %s for %s in your own terminal; set-up never sees it.' % (svc['secret'], svc['name'])
        )
    if pr:
        steps.append('Read the settings pull request #%d on GitHub and merge it yourself when it looks right.' % pr)
    steps.append(
        'When it is merged, run `factory doctor` and tell me if it reports anything.'
        if pr != 0
        else 'Main already holds these settings, so there is nothing to merge: run `factory doctor` and tell me if it '
        'reports anything.'
    )
    return steps
