"""An optional helper the project's machine already has: `ctags` (Universal Ctags), used only when it is found and
named in the map (`limits.tools`). It never decides anything and the build never needs it. It gets COPIES of file
contents in a folder of its own, with no configuration file (`--options=NONE`), never the project's own folder, and
runs under a time ceiling: past it the tool is skipped and the map says so. Its answers are kept in the same cache,
keyed by its version, so a rebuild does not run it again for a file that did not change."""

import json
import os
import shutil
import subprocess
import tempfile

from . import gitio, store

CEILING = 120  # seconds the tool may take in one build
MAX_FILES = 50000
HIDDEN = ('private', 'protected')


def which(root):
    """The first `ctags` on the path that is not inside the project: a project's own folder on the path (an activated
    environment, a tools folder) must never get to run, so a program under the project is passed over."""
    here = {os.path.realpath(str(root)), store.checkout(root)}
    for folder in os.environ.get('PATH', '').split(os.pathsep):
        exe = os.path.join(folder or '.', 'ctags')
        real = os.path.realpath(exe)
        if os.path.isfile(real) and os.access(real, os.X_OK) and not any(real.startswith(h + os.sep) for h in here):
            return exe
    return None


def find(root):
    """The version line of Universal Ctags on the path, or None (any other `ctags` is not used)."""
    exe = which(root)
    if not exe:
        return None
    try:
        r = subprocess.run([exe, '--version'], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    line = r.stdout.splitlines()[0] if r.returncode == 0 and r.stdout else ''
    return line[:60] if line.startswith('Universal Ctags') else None


def key(version, blob):
    return 'ctags:%s:%s' % (version, blob)


def run(root, cache, version, wanted):
    """Run the tool once over the files in `wanted` ([(blob, path)]) that the cache has no answer for. Returns
    '' when it ran (or had nothing to do) and a short reason when it was skipped."""
    todo = [(b, p) for b, p in wanted if cache.get(key(version, b)) is None][:MAX_FILES]
    if not todo:
        return ''
    work = tempfile.mkdtemp(prefix='sfk-ctags-')
    try:
        names = {}
        with gitio.Blobs(root) as blobs:
            for n, (blob, path) in enumerate(todo):
                name = '%06d%s' % (n, os.path.splitext(path)[1])  # the extension tells the tool the language
                with open(os.path.join(work, name), 'wb') as f:
                    f.write(blobs.read(blob) or b'')
                names[name] = blob
        with open(os.path.join(work, 'list.txt'), 'w') as f:
            f.write('\n'.join(names) + '\n')
        try:
            r = subprocess.run(
                [
                    which(root),
                    '--options=NONE',
                    '--output-format=json',
                    '--fields=+n',
                    '-f',
                    '-',
                    '-L',
                    'list.txt',
                ],
                cwd=work,
                capture_output=True,
                text=True,
                errors='replace',
                timeout=CEILING,
                stdin=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired):
            return 'took too long or could not start'
        found = {}
        for line in r.stdout.splitlines():
            try:
                tag = json.loads(line)
            except ValueError:
                continue
            name = tag.get('name', '')
            if tag.get('_type') == 'tag' and tag.get('path') in names and name and not name.startswith('_'):
                if tag.get('access') not in HIDDEN and len(found.setdefault(tag['path'], [])) < 400:
                    found[tag['path']].append(
                        {'name': name, 'kind': tag.get('kind', 'name'), 'line': tag.get('line', 1)}
                    )
        cache.put(
            [(key(version, blob), json.dumps(found.get(n, []), separators=(',', ':'))) for n, blob in names.items()]
        )
        return ''
    finally:
        shutil.rmtree(work, ignore_errors=True)
