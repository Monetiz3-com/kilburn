"""Carrying out what the owner said yes to: for a new home, the steps in order with a state record, each shown as
done or waiting; for staying in place, the duties in the settings pull request and the settings in their enforcing
values when nothing of the old way is running. The owner's yes, the new repository and the first push are
`outward.py`'s: a step whose function is not there waits and is named."""

import json
from pathlib import Path

from onboarding import publish

from sfk import approvals, common, setupstops
from sfk.common import FactoryError

from . import callwords, command, duties, existing, look, newhome, outward, recordsplace, steps, unknown, words
from .looking import lists, plan

WAY_BACK = 'The old project is unchanged. Run the same command again to go on from the step that stopped (%s).'


def used_up(root, cfg, p):
    """True when the yes for this plan was spent: the core noted the push, and the new home no longer shows it done.
    The note is a hidden file in the owner's records place: whoever can write there can make the owner type
    again, and can never make anything happen without the yes (the core's gates do not read the note)."""
    note = setupstops.pushed_note(cfg, root, setupstops.plan_key(p)[1])
    done = ((newhome.record(p['folder'])[0] if Path(p['folder']).is_dir() else {}).get('steps') or {}).get('push')
    return note.exists() and not (done or {}).get('done')


def before_asking(p, root, cfg):
    """What would refuse the yes later, said before the owner types it."""
    if approvals.open_store(cfg, root)[0] is None:
        raise FactoryError("The owner's records folder is not set, so a yes cannot be kept: run set-up first.")
    if not common.REPO_NAME.fullmatch(p['repo']):
        raise FactoryError('Say which account owns the new repository, as ACCOUNT/NAME: --repo-name ACCOUNT/NAME')
    setupstops.fresh_targets(p, root, outward.GitHub(p['repo']), p.get('public', False))


NOT_THAT = (
    'This is not the plan the look printed: you gave %s, and what this would do is %s. Nothing was done: run the look '
    'again and use the line it prints.'
)


def terminal(question):
    try:
        return input(question + ': ')
    except EOFError:  # no more typing: that is no answer
        return ''


def yes(a, root, cfg, ready=None, runner_gh=None):
    """`factory fresh --yes`: carries out the plan of the look it was given, and refuses another; the exit code."""
    from sfk.github import GitHub

    from . import looking

    got = looking.decide(a, root, cfg)
    answer, p = got[3][0], None
    if answer == 'new_home':
        place, who = recordsplace.hold(a, root, cfg, looking.folder_of(root, a), terminal)  # first: no waiting
        p = plan(root, a, cfg, print)
        name = looking.plan_name(p)
    elif answer in ('in_place', 'question'):
        name = looking.stay_name(root, got)
    else:
        print(callwords.answer(answer) + ' Nothing was done.')
        return 1
    if a.plan != name:
        raise FactoryError(NOT_THAT % (a.plan or 'none', name))
    if p:
        code = new_home(a, root, cfg, p=p, who=who)
        code and place and print(callwords.RESUME % looking.exact(a, name, p, str(place)))
        return code
    if '/' not in str(cfg.get('repo', '')):
        print('No settings are on this project yet: run set-up first (factory setup), then run this again.')
        return 1
    common.owner_asks('say yes to staying in place with these duties', name)  # a terminal, the owner's own typing
    judged = cfg if 'older_install' in got[3][2] else ready(cfg)  # the upgrade is not judged by the old file's values
    return in_place(root, cfg, got, GitHub(cfg['repo'], cfg['tokens'].get('builder', '')), runner_gh(judged))


def new_home(a, root, cfg, out=print, ask=None, commands=None, p=None, who=''):
    """The take-over into the new folder the look printed: exactly that plan, nothing else. The owner's yes is the
    core's (a terminal, the typed name of the plan, the keyed mark); the repository and the push are its too. Returns
    the exit code."""
    p, ask = p or plan(root, a, cfg, out), ask or terminal
    if not setupstops.fresh_yes(cfg, root, p) or used_up(root, cfg, p):  # a yes that stands is not asked for twice
        out('Checking the repository name and the new folder with GitHub (this may take a moment).')
        before_asking(p, root, cfg)
        out('\n'.join(lists(p)))  # whole, right above the prompt
        setupstops.record_fresh_yes(approvals.trusted(root, cfg), root, p, who)  # the owners as the yes is kept under
        if plan(root, a, cfg, out) != p:
            raise FactoryError('The project changed while you were typing: look again, nothing was made.')
    try:
        hooks = outward.hooks(p, root, cfg)
        steps.run_steps(
            p['source'], p['commit'], p['folder'], p['leave_out'], hooks, out, ask, commands, p['keep_workflows']
        )
    except FactoryError as e:
        out('Stopped: %s' % e)
        out(
            WAY_BACK
            % ('or take back what it made' if newhome.marker_path(p['folder']).exists() else 'nothing else changed')
        )
        return 1
    out('\n'.join(command.report(p['folder'])))
    if (newhome.record(p['folder'])[0].get('steps') or {}).get('repository', {}).get('done'):
        try:  # the report is what the kit recorded: one read says whether the repository is still there
            gone = not outward.GitHub(p['repo']).repo_named(p['repo'])
        except FactoryError:
            out('GitHub could not be asked just now, so the repository is not confirmed.')
        else:
            gone and out(
                'The repository %s is no longer there: it was made, but GitHub does not show it now.'
                % newhome.plain(p['repo'])
            )
    out(words.release_unset(p['folder']))
    out(
        'The new home is a copy that is not set up yet. To set it up, run in %s: factory setup'
        % newhome.plain(p['folder'])
    )
    return 0


def in_place(root, cfg, got, builder, gh, out=print):
    """The duties and, when no old queue, timer, agents or open pull request is running, the enforcing settings, in one
    settings pull request. Returns the exit code."""
    from adoption import adopt

    facts, named, todo = got[0], got[2], got[3][2]
    old = facts['timed_job_writes'] or any(existing.find_old_queue(root)) or existing.find_old_agents(root)
    old = old or bool(gh.open_prs())
    changes = {'fresh_duties': duties.entries(todo, named)}
    changes.update({} if old else {'lander': 'factory', 'adoption': 'enforce'})
    gone, copy = unknown.left(builder, cfg['main'])  # keys an older version wrote: left out, the old file kept beside
    pr = [
        x for x in builder.prs_for_branch(publish.BRANCH) if x.get('state', 'open') == 'open'
    ]  # set-up's, before this
    keys = lambda: look._try(lambda: json.loads(builder.file_on(publish.BRANCH, unknown.REL)[0] or ''))  # noqa: E731
    before = keys() if pr else None
    if not adopt.write_settings(cfg, root, builder, changes, out, copy, gone):
        out('No settings pull request was opened: run set-up first (factory setup), then run this again.')
        return 1
    held = keys() if pr else None
    # said only when this run did it: with set-up's pull request open, a key it never held was not left out by this
    said = [k for k in gone if not pr or (isinstance(before, dict) and k in before and k not in (held or {}))]
    said and out(
        'Left out of the new settings: %s. The old file is kept beside them as %s.' % (unknown.shown(said), copy[0][0])
    )
    if pr:
        out("Set-up's settings pull request is open: your settings are in it, and the duties were added. Merge it.")
    elif 'older_install' in todo:
        out('Your settings were kept as they are. Run `factory setup` next: it asks them again.')
    out(
        'The duties are in the settings pull request and show on the status page: %s'
        % '; '.join(map(duties.words, changes['fresh_duties']))
    )
    out(
        'No old queue, timer, agents or open pull request were found, so the settings are written as they will stay.'
        if not old
        else 'Something of the old way still runs: %sonce it stops, run `factory cutover` (it does every true step).'
        % ('' if pr or cfg.get('kit_setup') else 'set-up has not run yet, so run `factory setup` first; ')
    )
    return 0
