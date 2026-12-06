"""The facts of the kit's own run of the tests in a fresh copy of the graded tree. The copy is made from git's objects
(never from what the project's commands left in the tree), and every file the runner or the interpreter loads by itself
from the tree (`conftest.py`, `sitecustomize.py`, `usercustomize.py`) is main's copy of it, or none where main has none:
a change cannot bring a hook that rewrites a verdict. What the change did to such a file is a fact too. The run goes
through the grade's own command runner, so its wrapper, time limit and environment are the grade's. What this returns is
facts; whether they refuse a change is decided in the core."""

import shutil
import tarfile
import tempfile
from pathlib import Path

from hostos import textio

from sfk.common import git

from . import commands, report

LOADED = ('conftest.py', 'sitecustomize.py', 'usercustomize.py')  # loaded by itself from the tree
KINDS = {'pytest': 'junit', 'unittest': 'json'}  # a runner, and the report it writes


def said(work, *args):
    """What the kit's own git (`sfk.common.git`: no replace refs, no hook) says for `args` in `work`, or ''."""
    done = git(work, *args, check=False)
    return done.stdout if done.returncode == 0 else ''


def main_settings(work, main_sha):
    """{name: text} of the settings files at the root of main that could hold a runner's options."""
    got = {n: said(work, 'show', '%s:%s' % (main_sha, n)) for n, _ in commands.FILES}
    return {n: text for n, text in got.items() if text}


def changed_loaded(work, main_sha):
    """The files the runner loads by itself that the change adds, edits or removes."""
    names = said(work, 'diff', '--name-only', main_sha, 'HEAD').split('\n')
    return sorted(x for x in names if Path(x).name in LOADED)


def fresh(work, main_sha, into):
    """The committed tree of `work` unpacked into `into`, with the files the runner loads by itself taken from main."""
    tar_file = Path(tempfile.mkdtemp(prefix='.rerun-tar-', dir=str(Path(into).parent))) / 'tree.tar'
    try:
        git(work, 'archive', '--format=tar', '-o', str(tar_file), 'HEAD')
        with tarfile.open(tar_file) as tar:
            tar.extractall(into, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))
    finally:
        shutil.rmtree(tar_file.parent, ignore_errors=True)
    for p in [p for p in Path(into).rglob('*') if p.name in LOADED and p.is_file()]:
        p.unlink()
    for rel in said(work, 'ls-tree', '-r', '--name-only', main_sha).split('\n'):
        if rel and Path(rel).name in LOADED:
            (Path(into) / rel).parent.mkdir(parents=True, exist_ok=True)
            textio.write_text((Path(into) / rel), said(work, 'show', '%s:%s' % (main_sha, rel)))


def facts(run, cfg, work, main_sha, files, kind, log, parent, plugins=(), omit=(), python='python3'):
    """{'changed': files the change edited that the runner loads, 'code': the run's exit, 'cases': {id: state}} for the
    run of `files` (paths relative to the tree; a folder is the whole suite under it) by runner `kind`, in a copy made
    under `parent`. `run` is the grade's command runner (`run_cmd`)."""
    tmp = Path(tempfile.mkdtemp(prefix='.rerun-', dir=str(parent)))
    try:
        copy, rep = tmp / 'copy', str(tmp / 'report')
        copy.mkdir()
        fresh(work, main_sha, copy)
        for rel in omit:  # what the first run left out (the acceptance tests) is left out of this one too
            (copy / rel).unlink(missing_ok=True)
        if kind == 'pytest':
            argv, env = commands.pytest(python, files, rep, copy, main_settings(work, main_sha), plugins)
        else:
            argv, env = commands.unittest(python, files, rep, copy)
        code = run(commands.line(argv, env), copy, cfg, log)
        cases = report.read(rep, KINDS[kind])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {'changed': changed_loaded(work, main_sha), 'code': code, 'cases': cases}
