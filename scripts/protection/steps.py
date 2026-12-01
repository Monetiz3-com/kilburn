"""The owners file by pull request, and the reading of protection a branch already has, for `protect`."""

from readers.workflows import push_words

from sfk import words
from sfk.common import FactoryError
from sfk.mergejob import (
    own_contexts,
    protect_stops,
    protection,
    protection_blocks,
    protection_merged,
    protection_problems,
    rules_lack,
)

from .proposed import PROPOSAL  # the branch the owners file is proposed on
from .shape import put_shape

SEES_NOT_BYPASS = (
    'the kit does not see who may bypass a ruleset or whether it is only evaluating: '
    "check that yourself in the repository's settings, under Rules"
)


def owners_file_proposal(cfg, gh, want, apply, out, owners_path, setup_branch):
    """The owners file never goes onto main: it is put on a branch of its own with a pull request, or, when set-up's own
    pull request is open, said to belong there. Without `apply` it only says what would be done."""
    main = cfg['main']
    setup_pr = next(
        (p for p in gh.open_prs() if str((p.get('head') or {}).get('ref', '')).startswith(setup_branch)), None
    )
    if setup_pr:
        out(
            words.say(
                "Set-up's pull request #%s is still open" % setup_pr['number'],
                'The owners file belongs in it, not on %s' % main,
                'Add %s to it, as written below, and merge it' % owners_path,
            )
            + '\n%s' % want
        )
    elif not apply:
        out('would put %s on the branch %s and open a pull request into %s:\n%s' % (owners_path, PROPOSAL, main, want))
    else:
        have = gh.file_on(PROPOSAL, owners_path)
        pr = next((p for p in gh.open_prs() if (p.get('head') or {}).get('ref') == PROPOSAL), None)
        if gh.branch_sha(PROPOSAL) and have[0] not in (None, want):
            out(
                words.problem(
                    'A branch of this name (%s) exists with other content than %s as written below'
                    % (PROPOSAL, owners_path),
                    'Nothing was changed, so what is on it is not overwritten',
                    'Look at the branch, delete it or add the file below yourself, then run protect again',
                )
                + '\n%s' % want
            )
            raise FactoryError('%s was not proposed; branch protection left unchanged' % owners_path)
        if pr and have[0] == want:
            out('ok      %s was already proposed on the branch %s: merge its pull request' % (owners_path, PROPOSAL))
            return
        other = [
            f
            for f in (gh.changed_files(main, PROPOSAL) if have[0] is None and gh.branch_sha(PROPOSAL) else [])
            if f != owners_path
        ]
        out('putting %s on the branch %s and opening a pull request into %s' % (owners_path, PROPOSAL, main))
        if other:
            out('note    the branch already holds other files: %s' % ', '.join(other))
        try:
            if not gh.branch_sha(PROPOSAL):
                gh.create_branch(PROPOSAL, gh.branch_sha(main))
            if have[0] is None:  # a branch left by a run that stopped half way gets what it lacks
                gh.put_file(
                    PROPOSAL,
                    owners_path,
                    want,
                    'factory protect: %s for the owners' % owners_path,
                    have[1] or gh.file_on(main, owners_path)[1],
                )
            pr = pr or gh.create_pr(
                PROPOSAL,
                main,
                'Give the owners .github/, .factory/ and the kit',
                'Written by `factory protect --apply`.',
            )
        except FactoryError as e:
            out(
                words.problem(
                    'The owners file %s could not be proposed (%s)' % (owners_path, str(e)[:200]),
                    'Branch protection was left as it was so nothing is half done',
                    'Run protect again, or add the file below to %s by pull request yourself' % main,
                )
                + '\n%s' % want
            )
            raise FactoryError('%s was not proposed; branch protection left unchanged' % owners_path) from None
        out(
            'opened pull request #%s: it adds %s; merge it when the owners are right'
            % ((pr or {}).get('number', '?'), owners_path)
        )


def _was(v):
    return v if isinstance(v, str) else v if type(v) is int else 'on' if v else 'off'


def existing_protection(cfg, have, replace, apply, out, gh, knowing=False):
    """What protection and rulesets say today and what the kit would change, in words. Returns the body to set, or
    None; `protect_stops` says when `--apply` must refuse, and it does so before anything is done."""
    rules = gh.branch_rules(cfg['main'])
    blocks = protection_blocks(have, cfg, gh) if have else []
    body = _look(cfg, have, rules, replace, out, blocks)
    stop = protect_stops(have, rules, cfg, replace, knowing, blocks)
    if apply and stop:
        raise FactoryError('protect --apply was refused, and nothing was changed: %s' % stop)
    return body


def _look(cfg, have, rules, replace, out, blocks):
    """Says what is there and what would change; returns the body to set (None when nothing is)."""
    main, lack = cfg['main'], rules_lack(have, rules, cfg) if rules else []
    if rules:
        names = ', '.join(sorted({str(r.get('type') or 'a rule') for r in rules}))
        out('%s is covered by a repository ruleset (rules: %s); the kit does not edit rulesets.' % (main, names))
        out(
            'Add to yours: %s.' % '; '.join(lack) if lack else 'With classic protection it gives all the factory needs.'
        )
        if not lack:
            out(SEES_NOT_BYPASS)
    if not have:
        return None if rules else protection(cfg)
    if blocks:
        out('These settings of yours stop the factory landing work: %s.' % '; '.join(blocks))
    if (have.get('required_linear_history') or {}).get('enabled') and not any('linear' in b for b in blocks):
        out('note    linear history is required: the factory lands by squash merge, which this repository allows')
    problems = protection_problems(have, cfg)
    if not problems:  # the factory's rules are in place: checks beyond them are the owner's
        out('ok      %s is already protected as the factory needs it' % main)
    if not problems or lack:
        return None
    body = put_shape(have)
    raised = protection_merged(body, cfg)
    out('%s already has branch protection. It requires: %s.' % (main, ', '.join(own_contexts(have)) or 'no checks'))
    out(
        'The factory would change: %s.'
        % '; '.join('%s: now %s, becomes %s' % (k.replace('_', ' '), _was(a), _was(b)) for k, a, b in raised)
        if raised
        else 'Nothing of yours would change, and the factory needs nothing more'
    )
    for p in [p for p in problems if p.startswith('others may merge')]:
        out("%s. These accounts can still land work around the factory's checks;" % (p[0].upper() + p[1:]))
        out('remove them yourself; doctor says so until then.')
    kit = protection(cfg)['required_status_checks']['contexts']
    dropped = [c for c in own_contexts(have) if c and c not in kit]
    if dropped and not replace:
        out('Set wholesale, it would drop these required checks of yours: %s.' % ', '.join(dropped))
    out('With --replace-existing everything your protection has is kept; the factory only adds or raises, as said.')
    return body if replace and raised else None


def push_note(root, main, out):
    """Said first, before anything is done: the workflows that start on a push to the default branch."""
    if root and (said := push_words(root, main)):
        out(said)
