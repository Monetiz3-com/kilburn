"""Where a new home's yes is kept when the old project's settings on main name no records folder: a place the owner
names at the terminal for this run (`--records`), held in memory only and never read from a file, a setting, the
take-over record or an answers file. Outside every git repository, and in a folder named `.factory-records` (the guard
keeps agents away from those by name); the one the kit proposes is beside the new home in the form set-up uses, so the
new home's own set-up finds the same folder and the same key."""

from pathlib import Path

from sfk import approvals
from sfk.common import FactoryError, run

from . import newhome

FOLDER = '.factory-records'
WAYS = (
    "Your yes needs a place to be kept, and the old project's settings on main name none. Two ways: name a place now "
    '(outside every repository, in a folder named %s; the kit proposes %s): add --records PLACE to the line the look '
    'printed; or run `factory setup` in the old project once and merge its settings pull request, which adds to the '
    'old repository its own starter settings, the card template, ignore lines, plan files, labels and a status page '
    'issue.'
)
AGAIN = (
    'This take-over was started with a records place that is not remembered: give it again to go on, with '
    '--records PLACE (the kit proposed %s).'
)
HAS = "The old project's settings already name a records folder, so there is nothing to name here: leave --records out."


def proposed(folder):
    """Beside the new home, as set-up names the records folder of a project: its new home finds it there."""
    folder = Path(folder).resolve()
    return folder.parent / FOLDER / folder.name / 'approvals'


def check(place, root, folder, resume=False):
    """The place as a resolved path, or a refusal that says what is wrong with it."""
    place, root, folder = Path(place).expanduser().resolve(), Path(root).resolve(), Path(folder).resolve()
    if FOLDER not in place.parts:
        raise FactoryError(
            'The records place must be inside a folder named %s (agents are kept away from those): %s' % (FOLDER, place)
        )
    if root in (place, *place.parents) or folder in (place, *place.parents) or place in (root, folder):
        raise FactoryError('The records place must not be inside the old project or the new home: %s' % place)
    if place.name == FOLDER:
        raise FactoryError('The records place must be a folder inside %s, not %s itself.' % (FOLDER, FOLDER))
    here = next(p for p in (place, *place.parents) if p.exists())
    for folder_ in {here, here.parent} if here == place else {here}:  # the place, or the nearest folder that exists
        if folder_.stat().st_mode & 0o022:
            raise FactoryError(
                '%s can be written by other accounts: your yes must be kept where only you can write.' % folder_
            )
    if not resume and place.is_dir() and any(place.iterdir()):
        raise FactoryError('%s already holds records (of another project, as far as this take-over knows).' % place)
    if not here.is_dir() or run(['git', '-C', str(here), 'rev-parse', '--show-toplevel']).returncode == 0:
        raise FactoryError('The records place must be outside every git repository, and %s is inside one.' % here)
    return place


def hold(a, root, cfg, folder, ask):
    """Nothing when the settings on main name a records folder; else the place the owner named, checked, with the
    owner's login, held in memory for this run (`approvals.FIRST`) and the owner's key made for it; (place, login)."""
    if approvals.open_store(cfg, root)[0] is not None:
        if a.records:
            raise FactoryError(HAS)
        return None, ''
    suggestion = proposed(folder)
    if not a.records:
        pre = AGAIN % suggestion + ' ' if (Path(folder) / '.git').is_dir() else ''
        raise FactoryError(pre + WAYS % (FOLDER, suggestion))
    place = check(
        a.records, root, folder, resume=newhome.marker_path(folder).exists() or (Path(folder) / '.git').is_dir()
    )
    owners = [str(x) for x in cfg.get('owners') or []]
    who = owners[0] if len(owners) == 1 else ask('Your GitHub login (you are the owner who says this yes)').strip()
    if not who:
        raise FactoryError('Your yes is kept under your own name: say your GitHub login when asked.')
    owners = owners or [who]
    approvals.FIRST[str(root)] = {'approval_store': str(place), 'owners': owners}
    approvals.make_key(place)  # the owner's own key for this place, outside the project and every work area
    return place, who
