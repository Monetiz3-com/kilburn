"""The build: list the commit's files from git, keep only what is new to the cache, read that (in several processes
when there is a lot), then write the map for the commit: the project page, one file per area, an index and the text.
Two builds of one commit write the same bytes: no time, no absolute path, sorted output."""

import json
import multiprocessing
import os
import shutil
import tempfile
import time

from readers.analyse import analyse, dumps
from readers.langs import ALWAYS_SKIPPED, SKIPPED_UNLESS_MANIFEST, classify, is_manifest

from sfk import adapters, common

from . import assemble, gitio, history, store, tools

MAX_BYTES = 1000000  # a file over this is counted by its size and never opened
MAX_NOTEBOOK = 8000000  # a notebook carries its saved outputs (pictures): it may be larger before it is left unopened
CHUNK, PARALLEL_FROM = 400, 800


def key(lang, blob):
    return '%s:%s:%s:%s' % (store.READER, store.PYTHON, lang, blob)


def listing(root, commit):
    """[(path, blob, size, lang, kind, skip)] for every entry, sorted by path; skip is a reason or ''."""
    raw = [(p, b, s, m, k) for m, k, b, s, p in gitio.tree(root, commit)]
    manifest_dirs = {os.path.dirname(p) for p, *_ in raw if is_manifest(p)}
    out = []
    for path, blob, size, mode, kind in sorted(raw):
        lang, ckind = classify(path)
        parts = path.split('/')[:-1]
        skip = ''
        if any(x in ALWAYS_SKIPPED for x in parts) or any(
            x in SKIPPED_UNLESS_MANIFEST and 'src' not in parts[:n] and '/'.join(parts[: n + 1]) not in manifest_dirs
            for n, x in enumerate(parts)  # a `build` folder under `src` is a package, not an output folder
        ):
            skip = 'vendored'
        elif kind == 'commit':  # a submodule: another project, named in this one by the commit it is at
            skip = 'submodule'
        elif mode == '120000':
            skip = 'link'
        elif ckind == 'binary':
            skip = 'binary'
        elif size > (MAX_NOTEBOOK if lang == 'Jupyter notebook' else MAX_BYTES):
            skip = 'oversize'
        out.append((path, blob, size, lang, ckind, skip))
    generated = common.generated_or_copied(
        {e[0]: e[1] for e in out if not e[5]}
    )  # a generated folder or ending: not read
    return [e[:5] + ('generated',) if generated.get(e[0]) == 'generated' else e for e in out]


def _work(job):
    """Read one chunk of files with one git process: [(cache key, record as text)]."""
    root, items = job
    out = []
    with gitio.Blobs(root) as blobs:
        for k, blob, lang, kind in items:
            data = blobs.read(blob)
            out.append(
                (k, dumps(analyse(lang, kind, data) if data is not None else {'bytes': 0, 'skip': 'unreadable'}))
            )
    return out


def read_new(root, cache, todo):
    """Read and keep the files the cache does not have: `todo` is [(key, blob, lang, kind)] without repeats."""
    jobs = [(str(root), todo[i : i + CHUNK]) for i in range(0, len(todo), CHUNK)]
    if len(todo) < PARALLEL_FROM or 'fork' not in multiprocessing.get_all_start_methods():
        for job in jobs:
            cache.put(_work(job))
        return
    with multiprocessing.get_context('fork').Pool(min(os.cpu_count() or 1, 8), adapters.plain_signals) as pool:
        for pairs in pool.imap_unordered(_work, jobs):
            cache.put(pairs)


def build(root, rev=None):
    t0 = time.time()
    commit = gitio.commit_of(root, rev)
    where = store.folder(root)
    entries = listing(root, commit)
    cache = store.Cache(where)
    try:
        keys = [key(lang, blob) if not skip else None for _, blob, _, lang, _, skip in entries]
        todo, seen = [], set()
        for (_, blob, _, lang, kind, _), k in zip(entries, keys):
            if k and k not in seen:
                seen.add(k)
                if cache.get(k) is None:
                    todo.append((k, blob, lang, kind))
        fresh = {t[0] for t in todo}
        read_files = sum(1 for k in keys if k in fresh)
        counted = sum(1 for k in keys if k)
        read_new(root, cache, todo)
        cache.trim(seen, store.READER + ':')
        helper = tools.find(root)
        skipped_tool = ''
        if helper:
            wanted = [
                (e[1], e[0])
                for e, k in zip(entries, keys)
                if k and e[4] == 'code' and e[3] != 'Python' and '"skip"' not in (cache.get(k) or '')
            ]
            skipped_tool = tools.run(root, cache, helper, wanted)
        hist = history.collect(root, cache, commit, {e[0] for e in entries if e[5] != 'vendored'})
        name = commit[:12]
        store.prune_stale(where)  # a killed build's folder is not left behind for ever
        tmp = tempfile.mkdtemp(prefix='.tmp-', dir=where)
        live = store.hold(tmp)
        try:
            assemble.write(
                tmp, commit, entries, keys, cache.get, root, {'ctags': helper, 'skipped': skipped_tool}, hist
            )
            final = os.path.join(where, name)
            shutil.rmtree(final, ignore_errors=True)
            os.replace(tmp, final)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        finally:
            live.close()
            os.path.exists(tmp + '.lock') and os.remove(tmp + '.lock')
    finally:
        cache.close()
    store.prune_builds(where, name)
    return {
        'commit': commit,
        'folder': final,
        'files': len(entries),
        'read': read_files,
        'reused': counted - read_files,
        'history': hist['meta'],
        'seconds': round(time.time() - t0, 2),
    }


def _size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def kept(root, commit):
    """Is a map kept for this commit that this reader, under this Python, would have made?"""
    where = os.path.join(store.folder(root), commit[:12])
    try:
        with open(os.path.join(where, 'map.json'), encoding='utf-8') as f:
            m = json.load(f)
    except (OSError, ValueError):
        return False
    sizes = m.get('sizes') or {}  # what each file was when written: none lost and none cut short since
    whole = len(sizes) == 5 and all(_size(os.path.join(where, n)) == v for n, v in sizes.items())
    return whole and m.get('commit') == commit and m.get('reader') == store.READER and m.get('python') == store.PYTHON


def ensure(root, rev=None):
    commit = gitio.commit_of(root, rev)
    if not kept(root, commit):
        build(root, rev)
    return commit
