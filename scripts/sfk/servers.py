"""Servers by name: the servers a project's tests or agents need are started, checked, used and stopped by
the kit from a recipe the team wrote, never by an agent that knows how.

A recipe is one file on main, `.factory/packs/<pack>/servers/<name>.json`, read only from main and only through the
pack's own reader: `start` (the command; it may stay in the foreground or hand over to a daemon), `ready` (a command
that ends with exit 0 once the server is up), `stop` (a command), `limit_seconds` (how long it may take to become
ready, and the longest a run may keep it), `needs` (the names of servers that start first), `env` (extra variables,
never a secret) and `for` (a plain sentence: what needs it). Every command is shown to the owner in full when the pack
is approved. A server is started in a process group of its own, tracked like an agent (`adapters.spawn`), and ended
in every case: when its user is done, when its start fails, and when the runner is interrupted or terminated
(`adapters.ON_STOP`). A runner killed outright leaves what it started, as it leaves its agents (THREAT_MODEL)."""

import json
import re
import shlex
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from setupguard.guard import prove_words

from . import adapters, leaks, relay
from .common import FactoryError, clean_env, git, room_for, run, shell_argv

NAME_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,63}$')
KEYS = ('start', 'ready', 'stop', 'limit_seconds', 'needs', 'env', 'for')
DEFAULT_LIMIT = 120
ENTRY_FAILED = (
    'factory: server '  # what a container's entry script prints, with the name, when a server fails (exit 125)
)
READY_EVERY = 1.0
FILE_RE = re.compile(r'^\.factory/packs/[^/]+/servers/([^/]+)\.json$')
MAX_FILES, MAX_BYTES, SHOWN = 60, 20000, 4
AGENT_ROLES = ('builder', 'recut', 'spec_writer')  # the roles that run tests: the ones `agent_servers` serves


class NotStarted(FactoryError):
    """A server did not start: its name, the exit code (124 when it was not ready in time) and its last output."""

    def __init__(self, name, code, detail):
        self.name, self.code, self.detail = name, code, detail
        super().__init__('server %s did not start (exit %d%s)' % (name, code, ': ' + detail if detail else ''))


def files(root, cfg):
    """{path: text} of the servers' recipe files on main, bounded. The one place that reads them: the pack's reader
    replaces its body."""
    ref = 'refs/remotes/origin/' + cfg['main']
    listed = git(root, 'ls-tree', '-r', '--name-only', ref, '--', '.factory/packs', check=False).stdout.split('\n')
    out = {}
    for path in [p for p in listed if FILE_RE.match(p)][:MAX_FILES]:
        shown = git(root, 'show', '%s:%s' % (ref, path), check=False)
        if shown.returncode == 0 and len(shown.stdout) <= MAX_BYTES:
            out[path] = shown.stdout
    return out


def files_in(folder):
    """The same recipe files read from a folder (a pack that is not on main yet: its proof, before it lands)."""
    folder = Path(folder)
    out = {}
    for p in sorted(folder.glob('.factory/packs/*/servers/*.json'))[:MAX_FILES]:
        if p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_BYTES:
            out[str(p.relative_to(folder))] = p.read_text(errors='replace', encoding='utf-8')
    return out


def parse(texts):
    """({name: recipe}, [plain-words problems]) from {path: text}."""
    found, bad = {}, []
    for path, text in sorted(texts.items()):
        m = FILE_RE.match(path)
        name = m.group(1) if m else path
        try:
            r = json.loads(text)
        except ValueError:
            bad.append('server %s: the file is not JSON' % name)
            continue
        if not isinstance(r, dict):
            bad.append('server %s: the file must be one JSON object' % name)
        elif not NAME_RE.match(name):
            bad.append('server %s: a name is lower case letters, digits and dashes, at most 64' % name[:40])
        else:
            found[name] = r
    return found, bad


def starts(root, cfg):
    """The one-line start commands of the project's servers: the hook refuses an agent that runs one."""
    found, _ = parse(files(root, cfg))
    return [r['start'] for r in found.values() if isinstance(r.get('start'), str) and '\n' not in r['start']]


def check_servers(texts):
    """Plain-words problems with a pack's server files, [] when they are sound: each has a start and a ready check,
    knows only the keys above, names servers that exist, holds no secret-looking value, and has no cycle."""
    found, bad = parse(texts)
    for name, r in sorted(found.items()):
        for k in sorted(set(r) - set(KEYS)):
            bad.append('server %s: %r is not a key a server knows (%s)' % (name, str(k)[:30], ', '.join(KEYS)))
        for k in ('start', 'ready'):
            if not isinstance(r.get(k), str) or not r[k].strip():
                bad.append('server %s: it needs a %s command (one text)' % (name, k))
        for k in ('stop', 'for'):
            if k in r and not isinstance(r[k], str):
                bad.append('server %s: %s is one text' % (name, k))
        lim = r.get('limit_seconds', DEFAULT_LIMIT)
        if isinstance(lim, bool) or not isinstance(lim, (int, float)) or lim <= 0:
            bad.append('server %s: limit_seconds is a number of seconds above zero' % name)
        needs = r.get('needs', [])
        if not isinstance(needs, list) or not all(isinstance(n, str) for n in needs):
            bad.append('server %s: needs is a list of server names' % name)
        else:
            bad += ['server %s needs %s, which no pack names' % (name, n) for n in needs if n not in found]
        env = r.get('env', {})
        if not isinstance(env, dict) or not all(isinstance(v, str) for v in env.values()):
            bad.append('server %s: env is names with text values' % name)
        elif any(leaks.scan_text(v, [], 'builtin') for v in env.values()):
            bad.append(
                'server %s: an env value looks like a secret; servers get none (a secret stays in its store)' % name
            )
    try:
        order(found, list(found))
    except FactoryError as e:
        bad.append(str(e))
    return bad


def order(found, names):
    """The names with everything they need, each after what it needs. Unknown names and cycles are refused."""
    done, seen = [], set()

    def visit(name, path):
        if name not in found:
            raise FactoryError('no server is named %s' % str(name)[:40])
        if name in path:
            raise FactoryError('servers need each other in a circle: %s' % ' -> '.join(path + [name]))
        if name in seen:
            return
        for n in found[name].get('needs') or []:
            visit(n, path + [name])
        seen.add(name)
        done.append(name)

    for n in names:
        visit(n, [])
    return done


def tail(log):
    """The last lines a server printed, as safe text: printable, short, withheld whole when it looks like a secret."""
    log.flush()
    log.seek(0)
    text = re.sub(r'[^\n -~]', '?', log.read().decode('utf-8', errors='replace')[-2000:])
    lines = [x.strip() for x in text.splitlines() if x.strip()][-SHOWN:]
    return '[withheld]' if leaks.scan_text('\n'.join(lines), [], 'builtin') else ' | '.join(lines)[:300]


def start_one(name, r, work, secret=()):
    """Start one server in `work`, wait until it is ready; returns the function that ends it. On failure it is ended
    and NotStarted says why."""
    env = dict(clean_env(), **{str(k): str(v) for k, v in (r.get('env') or {}).items() if k not in secret})
    limit = float(r.get('limit_seconds') or DEFAULT_LIMIT)
    log = tempfile.NamedTemporaryFile('w+b', prefix='sfk-server-')  # private, and gone when closed
    try:
        proc = adapters.spawn(
            shell_argv(r['start']),
            cwd=str(work),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            agent=False,  # a test server is written down like an agent but is none
        )
    except BaseException:  # a start that cannot even begin leaves no open log behind
        log.close()
        raise
    key = 'server:%s:%d' % (name, proc.pid)

    ended = []

    def stop():
        adapters.ON_STOP.pop(key, None)
        if ended:  # the interrupt ended it and the block's own end comes after
            return
        ended.append(1)
        try:
            if r.get('stop'):
                run(shell_argv(r['stop']), cwd=str(work), env=env, timeout=limit)
        finally:
            adapters.stop_proc(proc, 2.0)
            log.close()

    adapters.ON_STOP[key] = stop
    deadline = time.monotonic() + limit
    code = None
    while code is None:
        gone = proc.poll()
        if gone not in (None, 0):
            code = gone
        elif run(shell_argv(r['ready']), cwd=str(work), env=env, timeout=min(30.0, limit)).returncode == 0:
            return stop
        elif time.monotonic() > deadline:
            code = 124
        else:
            time.sleep(READY_EVERY)
    detail = tail(log)
    stop()
    raise NotStarted(name, code, detail)


@contextmanager
def up(root, cfg, sha, names, at=None, read=None):
    """The named servers (and what they need) are running inside the block and ended after it, in the reverse order,
    whatever happened. They start from a clean checkout of `sha` (main), never from the change under grade: a start
    command the change edits is not run. `at` (a folder) is for set-up's proof of a pack that is not on main yet: the
    servers run in it and the recipes are read from it, or from the folder `read`."""
    if not names:
        yield
        return
    texts = files_in(read or at) if at else files(root, cfg)
    found, _ = parse(texts)
    todo = order(found, names)
    broken = [  # a garbled recipe of a server this run starts, in plain words (an unrelated one is not its business)
        b
        for b in check_servers(texts)
        if not b.startswith('server ') or any(b.startswith('server %s' % n) for n in todo)
    ]
    if broken:
        raise FactoryError('the servers files cannot be used: ' + '; '.join(broken[:3]))
    base = Path(tempfile.mkdtemp(prefix='servers-'))
    work = Path(at) if at else base / 'w'
    if not at:
        room_for(root, tempfile.gettempdir(), 'the servers of a change', sha)
        git(root, 'worktree', 'add', '--detach', '-q', str(work), sha)
    stops = []
    try:
        for n in todo:
            try:
                stops.append(start_one(n, found[n], work, relay.secret_names(cfg)))
            except NotStarted as e:  # the file that holds the recipe, for whoever has to change it
                e.path = next((p for p in texts if (FILE_RE.match(p) or [0, 0])[1] == n), '')
                raise
        yield
    finally:
        for stop in reversed(stops):
            stop()
        if not at:
            git(root, 'worktree', 'remove', '--force', str(work), check=False)
        shutil.rmtree(base, ignore_errors=True)


def entry_failed(log, errors):
    """True when the run ended because a server of its container's entry script did not start: the script's own line
    in the tool's errors and exit 125 in the log (never an agent's words alone)."""
    return ENTRY_FAILED in errors and Path(log).read_text(errors='replace', encoding='utf-8').splitlines()[1:2] == [
        'exit 125'
    ]


def agent_names(cfg, role):
    """The servers an agent run of this role is given (`agent_servers`): none for a role that runs no tests."""
    return list(cfg.get('agent_servers') or []) if role in AGENT_ROLES else []


def inside_script(found, names):
    """A shell script for the start of an agent's container (real mode: the container has no network but its own, so
    its servers run inside it): it starts the named servers in order, waits for each to be ready or ends with 125 and
    a plain line, then runs its own arguments (the agent). The container's end is the servers' end; their `stop`
    commands are not run. Each server's output goes to a folder the script makes for itself (`mktemp -d` with a template
    under `$TMPDIR`: a Mac's own reads none), never a fixed name another run or user could share or plant."""
    lines = ['d=$(mktemp -d "${TMPDIR:-/tmp}/sfk-servers.XXXXXX") || exit 125'] if names else []
    for n in order(found, names):
        r = found[n]
        log = '"$d/%s.log"' % n
        env = ' '.join('%s=%s' % (k, shlex.quote(str(v))) for k, v in sorted((r.get('env') or {}).items()))
        lines.append('( %s%s ) >%s 2>&1 &' % ('export %s; ' % env if env else '', r['start'], log))
        lines.append(
            'i=0; until ( %s%s ) >/dev/null 2>&1; do i=$((i+1)); '
            'if [ $i -gt %d ]; then echo "factory: server %s did not start" >&2; '
            'tail -n %d %s >&2; rm -rf "$d"; exit 125; fi; sleep 1; done'
            % (
                'export %s; ' % env if env else '',
                r['ready'],
                int(r.get('limit_seconds') or DEFAULT_LIMIT),
                n,
                SHOWN,
                log,
            )
        )
    return '\n'.join(lines + ['exec "$@"'])


def prove(root, cfg, sha, names, at=None):
    """Set-up's proof: each named server is started, checked and stopped once. [] when all did; else the plain
    sentences of what happened, what it means and what to do, for the first that did not."""
    from .words import say

    try:
        with up(root, cfg, sha, names, at):
            return []
    except NotStarted as e:
        return prove_words(e)
    except FactoryError as e:
        return [say(str(e), 'So its servers cannot be started', 'Fix the pack, then run set-up again')]
