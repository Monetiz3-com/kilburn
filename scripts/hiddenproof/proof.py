"""The proof that the hidden checks catch something: once per wave the machine plants one known fault on a scratch copy
of main and runs the open and hidden checks on it with the core's own grade; a wave whose checks all pass on the
fault is reported on the page. It only reports: what a check is, where it may live and whether its text is in the
repository are `sfk/hidden.py`, in the core. Messages name a wave and a fault, never a check's text."""

import json
from pathlib import Path

from hostos import textio

from sfk import gateprofile, queue, tasks, words
from sfk import hidden as core
from sfk.common import git, run, tree_read, tree_write

PLANTED = 'planted.json'  # on the machine, in .factory: {wave: {caught, fault}}; a wave is proven once
# a fixed list of simple faults: (what it does, text, replacement). The first one that fits a product file is planted
FAULTS = (
    ('a comparison flipped', ' == ', ' != '),
    ('a result inverted', 'return True', 'return False'),
    ('a result inverted', 'return true', 'return false'),
    ('a boundary moved', ' < ', ' <= '),
    ('a sum turned into a difference', ' + ', ' - '),
)
NOT_PRODUCT = ('tests/', 'test/', 'docs/', '.factory/', '.github/')
NOTHING = 'nothing in wave %s can carry a fault'  # no code to fault at all: said once, and recorded
NO_FILE = 'the planted-fault proof could not be made for wave %s: no file to plant'  # said, and tried on the next pass


def product(names):
    """The files among `names` a fault may go in: not a test, not under NOT_PRODUCT, with a suffix."""
    return sorted(
        f for f in names if not f.startswith(NOT_PRODUCT) and not Path(f).name.startswith('test') and Path(f).suffix
    )


def plant(work):
    """Plant the first fault of FAULTS that fits a product file under `work`. Returns what it did, '' when none fits."""
    files = product(run(['git', '-C', str(work), 'ls-files']).stdout.splitlines())
    for what, old, new in FAULTS:
        for name in files:
            try:
                text = tree_read(work, name)
            except (OSError, UnicodeDecodeError):
                continue
            if old in text:
                tree_write(work, name, text.replace(old, new, 1))
                return what
    return ''


def _record(root):
    try:
        data = json.loads((Path(root) / '.factory' / PLANTED).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _waves(root, cfg):
    base = cfg['wave_dir'].rstrip('/') + '/'
    listed = run(['git', '-C', str(root), 'ls-tree', '-r', '--name-only', core.main_ref(cfg), '--', base])
    names = listed.stdout.splitlines() if listed.returncode == 0 else []
    return sorted(Path(n).stem for n in names if queue.is_wave_file(n))  # the one definition of a wave file


def prove_waves(root, cfg, main_sha, out=print):
    """For each wave file on main not yet proven: plant one fault on a scratch copy of main and run the open and
    hidden checks on it, after the copy as it is has passed them (else the proof did not run). Only a real failure
    catches it: hidden checks that did not run (a missing folder, a check that
    could not start) catch nothing, and the record says so. Call it with a green main."""
    from sfk import mergejob

    record = _record(root)
    before = dict(record)
    if not [t for t in tasks.landed(root, main_sha) if not t.endswith(tasks.RESERVED)]:
        return record  # no task has landed (a spec or a plan is not product work): nothing to try a fault on
    for wave in [w for w in _waves(root, cfg) if w not in record or record[w].get('retry')]:
        log, caught, fault, why, broken = [], False, '', '', ''
        names = product(git(root, 'ls-tree', '-r', '--name-only', main_sha).stdout.splitlines())  # one listing
        hit = git(root, 'grep', '-l', '-F', *[a for f in FAULTS for a in ('-e', f[1])], main_sha, check=False).stdout
        if [n for n in names if '%s:%s' % (main_sha, n) in hit.splitlines()]:  # else nothing to plant a fault in
            manifests, landed = tasks.manifests_at(root, main_sha), tasks.landed(root, main_sha)
            main = {'id': 'main', 'kind': 'main', 'target': 'main', 'accept': ''}
            with mergejob.graded_tree(root, main_sha, main_sha, cfg) as work:  # the copy as it is must pass
                broken = mergejob.grade(work, main_sha, main, manifests, landed, cfg, [])
            if not broken:
                with mergejob.graded_tree(root, main_sha, main_sha, cfg) as work:  # a fresh copy, no leftovers
                    fault = plant(work)
                    if fault:
                        caught = bool(mergejob.grade(work, main_sha, main, manifests, landed, cfg, log))
                        for tid in sorted(landed) if not caught else []:
                            rules = {'id': tid, 'kind': 'behaviour', 'target': tid}
                            try:
                                got = mergejob.hidden_failures(work, rules, cfg)
                            except gateprofile.NotRun as e:
                                got = 'hidden checks not run: %s' % e
                            caught = got.startswith('hidden check failed')
                            why = why or (got if got and not caught else '')
                            if caught:
                                break
        record[wave] = {'caught': caught, 'fault': fault, 'why': '' if caught else why, 'broken': broken}
        record[wave].update(nothing=not names, retry=bool(names) and not (fault or broken))
        said = (
            'caught'
            if caught
            else 'MISSED (the tests passed with the fault in)'
            if fault
            else (NO_FILE if names else NOTHING) % wave
        )
        out('hidden checks: wave %s, planted fault %s: %s' % (wave, fault or '-', said))
    if record != before:  # nothing is written on a pass that proved nothing
        path = Path(root) / '.factory' / PLANTED
        path.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(path, json.dumps(record, sort_keys=True))
    return record


def notes(root):
    """The page's note for each proven wave whose gate did not catch its planted fault, whose hidden checks did not
    run, or in which no file could take a planted fault (that is no proof, and nothing passes on it)."""
    out = []
    for wave, r in sorted(_record(root).items()):
        if r.get('caught'):
            continue
        if r.get('broken'):
            out.append(
                'the proof did not run (wave %s): the gate fails on a copy of main as it is: %s' % (wave, r['broken'])
            )
        elif not r.get('fault'):
            out.append((NOTHING if r.get('nothing') else NO_FILE) % wave)
        elif r.get('why'):
            out.append('the hidden checks did not run (wave %s: %s)' % (wave, r['why']))
        else:
            out.append(
                words.say(
                    'the gate did not catch a planted fault (wave %s: %s): the tests passed with a fault put in'
                    % (wave, r['fault']),
                    'So they may miss a real fault too, and nothing shows they protect this project',
                    'Add tests that fail when that code is broken, or accept the gate as not proven: run '
                    '`factory setup` again and answer yes to the question about tests not shown to catch a fault',
                )
            )
    return out
