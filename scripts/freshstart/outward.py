"""The three named places of the steps of a fresh start (`yes`, `repository`, `push`): this file only puts them in order
and gives each its words. What refuses is in the core (`sfk/setupstops.py`): the repository is made, and pushed to,
only by the functions there, each of which checks the owner's yes for the exact plan and the targets itself."""

from pathlib import Path

from sfk import setupstops
from sfk.common import FactoryError
from sfk.github import GitHub

from . import newhome
from .words import FRESH


def shape(plan, folder):
    """(source, commit, folder, what is left out, which hosted workflows are kept) of a plan, the last two sorted; the
    steps name the folder `target`, the owner's plan `folder`."""

    def path(key):
        return str(Path(plan[key]).resolve())

    return (
        path('source'),
        plan['commit'],
        path(folder),
        *(sorted(plan.get(k) or []) for k in ('leave_out', 'keep_workflows')),
    )


def hooks(plan, root, cfg, gh=None):
    """{step name: function(home, state)} for `steps.run_steps`, for one plan: the source and its commit, the new folder
    and the new repository's name."""
    gh = gh or GitHub(plan['repo'])

    def yes(home, state):
        if not setupstops.fresh_yes(cfg, root, plan):
            raise FactoryError('no yes is recorded for this exact plan: nothing outward was done')
        if shape(state['plan'], 'folder') != shape(
            plan, 'folder'
        ):  # what is left out is half of what the owner agreed to
            raise FactoryError(
                FRESH['plan'] % 'the source, the commit, the folder, what is left out or the workflows kept'
            )
        made = Path(home, '.git', newhome.MADE).is_file()  # a re-run: the folder is the one this plan made
        setupstops.fresh_targets(plan, root, gh, plan.get('public', False), made)  # before any folder is made
        return True  # exactly True: the steps accept nothing else

    def repository(home, state):
        setupstops.fresh_repo(cfg, root, plan, gh, plan.get('public', False))
        return 'private repository made: %s' % plan['repo']

    def push(home, state):
        setupstops.fresh_push(cfg, root, plan, gh)
        return 'pushed to %s' % plan['repo']

    return {'yes': yes, 'repository': repository, 'push': push}
