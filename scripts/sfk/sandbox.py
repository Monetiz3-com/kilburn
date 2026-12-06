"""Sandbox adapter and the reference container runner.

An adapter turns one agent run (its command, environment and relay session) into the command that runs it
contained. Two adapters ship:

- `none`: the agent runs as the invoking user with the network (isolation: none); this is the default.
- `docker` / `podman`: the reference container runner. Each run gets a fresh copy of its worktree (a "box") and a
  container with: an unprivileged user (never uid 0); no network at all (`--network none`) except the relay socket,
  through which model calls and an HTTPS proxy limited to `sandbox.network_allow` pass; every capability dropped,
  no new privileges and the runtime's default seccomp profile; a read-only root file system; CPU, memory, process
  and disk limits from `agent_budget`. Mounted are only the box, the relay socket and the one relay
  client file: never the project root, a sibling worktree, the store, the runner's relay repository or the kit.

Kernel hardening (no module loading, lockdown) belongs to the host and its runtime: run the containers under a
rootless runtime or a VM-backed one (gVisor, Kata, a cloud sandbox) when agents may be hostile. `doctor` prints
the isolation level the config gives."""

import json
import os
import re
import shutil
import stat
import sys
import threading
import uuid
from pathlib import Path

from freshstart import codexhook, gitlink, hiding
from hostos import account, refusal, textio

from . import adapters, leftovers, relay, servers
from .common import FactoryError, clean_env, git, room_for, run, side_of
from .words import say

RUNTIMES = ('none', 'docker', 'podman')  # the container tools the kit knows
WHERES = ('container', 'this-computer')  # where real work runs its agents (the owner's recorded choice)
ACCESS = ('signin', 'relay')  # the ways a model tool reaches its service from a container
DEFAULTS = {
    'runtime': 'none',  # one of RUNTIMES
    'image': '',  # an image with python3, git and the model CLIs; the operator builds it
    'where': 'container',  # one of WHERES; only main's value counts (common.load_config), set by the owner's own choice
    'user': 'auto',  # 'auto': the runner's uid:gid, or 65534:65534 when the runner is root; else 'uid:gid'
    'network_allow': [],  # hosts the HTTPS proxy may reach besides the model providers ('*.example.com' allowed)
    'network_ports': [443],
    # `signin`: each agent's container holds a copy of its own model tool's subscription sign-in and the tool talks to
    # its own service through the proxy; `relay`: the relay makes the model calls with an API key (metered), so no
    # sign-in is in the container
    'model_access': 'signin',
    'pids': 512,
    'tmp_mb': 512,
    'min_free_mb': 1024,  # stop the container when the boxes' disk has less free
}
LIMITS = {'memory_mb': 2048, 'cpus': 1.0, 'disk_mb': 4096}  # the same keys and defaults as agent_budget
CLIENT_IN = '/opt/factory/relay_client.py'
SOCK_IN = '/run/factory/relay.sock'
SIGNIN_IN = '/signin'  # the agent's own tool's sign-in, a folder of this run's own copy
WORK_IN = '/work'
HIDDEN_IN = (
    '/opt/factory/hidden.txt'  # the files the owner hid, one to a line, read only: the guard in the box reads it
)
NAMES_IN = '/opt/factory/verb-names.txt'  # the names found to hold a deploy verb: the guard in the box reads it
PROMPT_IN = '/tmp/prompt.txt'  # a prompt file of the run, for a tool that reads its prompt from one
KIT_IN = '/kit'  # the kit's scripts, read only: the guard's hook runs from here inside the box
SCRIPTS = str(Path(__file__).resolve().parent.parent)
HOST_ONLY = (
    'PATH',
    'HOME',
    'TMPDIR',
    'SHELL',
    'PWD',
    'USER',
    'LOGNAME',
    'GIT_DIR',
    'GIT_COMMON_DIR',
    'GIT_WORK_TREE',
)  # the host's, meaningless inside


def settings(cfg):
    raw = cfg.get('sandbox') if isinstance(cfg.get('sandbox'), dict) else {}
    out = dict(DEFAULTS, **{k: v for k, v in raw.items() if k in DEFAULTS})
    b = cfg.get('agent_budget') if isinstance(cfg.get('agent_budget'), dict) else {}
    for k, v in LIMITS.items():
        x = b.get(k, v)
        out[k] = x if isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 else v
    return out


def runtime(cfg):
    return settings(cfg)['runtime'] or 'none'  # the settings check (common.kind_problems) refuses any other name


def on_this_computer(cfg):
    """True under the owner's recorded choice: real work whose agents run on this computer, as the owner, with the
    owner's own reach. A project that names a container runtime keeps using it."""
    return cfg.get('mode') == 'real' and settings(cfg)['where'] == 'this-computer' and runtime(cfg) == 'none'


def real_work_problem(cfg):
    """Why real work may not start an agent here, in three plain sentences, or ''. In real work every agent runs in
    the sandbox (a container), and a tool the kit cannot wrap does not run."""
    if cfg.get('mode') != 'real' or on_this_computer(cfg):
        return ''
    s = settings(cfg)
    if s['runtime'] not in ('docker', 'podman') or not s['image']:
        return say(
            'This project is marked as real work, but its agents are not set to run in a sandbox',
            "Nothing would keep an agent from your sign-in, your approvals or the other agents' work",
            'Set up the sandbox (a container runtime and an image: sandbox), run factory choose where this-computer '
            "to accept agents here with your account's reach, or mark the project as practice",
        )
    for side, model in sorted((cfg.get('models') or {}).items()):
        if isinstance(model, dict) and model.get('wrapped') is False:
            return say(
                "The %s model tool cannot run inside the kit's sandbox" % side,
                'Run without isolation, it could reach anything you can reach',
                'Use a model tool the kit can wrap, or mark the project as practice',
            )
    return ''


def require(cfg, contained):
    """The one guard before any agent starts (Adapter.start, relay.launcher): in real work only contained and sound."""
    if why := refusal.agents_refused():  # first: before the early return for practice mode and this computer
        raise FactoryError(why)
    if cfg.get('mode') != 'real' or on_this_computer(cfg):
        return
    why = real_work_problem(cfg)
    if not why and not contained:
        why = say(
            'This project is marked as real work, and this agent would start outside the sandbox',
            "Nothing would keep it from your sign-in, your approvals or the other agents' work",
            'Start agents through the runner with the sandbox on, or mark the project as practice',
        )
    if why:
        raise FactoryError('no agent starts: ' + why)


def require_command(cfg, cmd):
    """The same guard for a monitor or classifier command that is one of the project's model tools."""
    names = {os.path.basename(m['command'][0]) for m in (cfg.get('models') or {}).values() if m.get('command')}
    if isinstance(cmd, list) and names & {os.path.basename(t) for c in cmd for t in str(c).split()}:  # also `sh -c`
        require(cfg, False)


def user_spec(s, uid=None, gid=None):
    if s['user'] != 'auto':
        u = str(s['user'])
        parts = u.split(':')
        if len(parts) != 2 or not all(x.isdigit() for x in parts):
            raise FactoryError(
                'sandbox.user must be numeric uid:gid (a name could map to root in the image), not %r' % u
            )
        if int(parts[0]) == 0:
            raise FactoryError('sandbox.user must not be root')
        return '%d:%d' % (int(parts[0]), int(parts[1]))
    uid = account.uid() if uid is None else uid
    gid = account.gid() if gid is None else gid
    return '65534:65534' if uid == 0 else '%d:%d' % (uid, gid)


def container_argv(cfg, name, box, sock, env, cmd, mounts=(), pass_env=(), entry=''):
    """The reference runner's command line. Everything the agent can reach is named here: the box, the relay socket,
    the relay client, `mounts` (the agent's own tool's sign-in, when the model tool uses its subscription) and the
    variables `pass_env` names, taken from the runner's environment when the container starts. `entry` is a shell script
    run first in the container (its servers, started by the kit; see servers.inside_script)."""
    s = settings(cfg)
    rt = runtime(cfg)
    mem = int(s['memory_mb'])
    argv = [rt, 'run', '--rm', '-i', '--name', name, '--user', user_spec(s)]
    if rt == 'podman' and s['user'] == 'auto':
        argv += ['--userns', 'keep-id']
    argv += [
        '--network', 'none',
        '--cap-drop', 'ALL',
        '--security-opt', 'no-new-privileges',
        '--read-only',
        '--tmpfs', '/tmp:rw,exec,nosuid,size=%dm' % int(s['tmp_mb']),
        '--pids-limit', str(int(s['pids'])),
        '--memory', '%dm' % mem,
        '--memory-swap', '%dm' % mem,
        '--cpus', str(s['cpus']),
        '-v', '%s:%s' % (box, WORK_IN),
        '-v', '%s:%s' % (sock, SOCK_IN),
        '-v', '%s:%s:ro' % (relay.CLIENT, CLIENT_IN),
        '-w', WORK_IN,
    ]  # fmt: skip
    for src, dst in mounts:
        argv += ['-v', '%s:%s' % (src, dst)]
    for k in pass_env:
        argv += ['-e', k]
    for k, v in sorted(env.items()):
        argv += ['-e', '%s=%s' % (k, v)]
    if not s['image']:
        raise FactoryError('sandbox.image is not set: name an image with python3, git and the model CLIs')
    start = ['sh', '-c', entry, 'sh'] if entry else []
    return argv + [s['image']] + start + ['python3', '-I', CLIENT_IN, 'run', '--'] + list(cmd)


def inner_env(cfg, env, ident):
    """The agent's environment inside the container: the relay's (no token, no key) less the host's paths, plus a
    home on the tmpfs, the socket and proxy, and a git identity of the account it acts as (the relay's, which
    follows commit_emails)."""
    own = {t.signin_dir_env for t in adapters.RUNTIMES.values() if t.signin_dir_env}  # host paths: never a container's
    out = {k: v for k, v in env.items() if k not in HOST_ONLY and k not in own and k != 'FACTORY_RELAY'}
    out.update(relay.commit_identity(cfg, ident.key))
    out.update(
        HOME='/tmp/home',
        TMPDIR='/tmp',
        PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
        FACTORY_RELAY=SOCK_IN,
        FACTORY_RELAY_PROXY='1',
    )
    # the box is the runner's clone, so another uid owns it: trust exactly /work, through the environment the
    # runner sets (git reads safe.directory only from protected configuration, never from the repository)
    n = int(out.get('GIT_CONFIG_COUNT') or 0)
    out.update({'GIT_CONFIG_COUNT': str(n + 1), 'GIT_CONFIG_KEY_%d' % n: 'safe.directory'})
    out['GIT_CONFIG_VALUE_%d' % n] = WORK_IN
    return out


def access(cfg):
    return settings(cfg)['model_access']


def tool_of(cfg, role):
    """The adapter class of the model tool a role runs on: what it knows of its own sign-in and hosts."""
    return type(adapters.for_model(cfg['models'][side_of(cfg, role)]))


SIGNIN_DIRS = 'signin_dirs'  # the setting's name, held here until its row (default {}) is in the settings table


def signin_dir(cfg, side):
    """The folder the owner named for this side's sign-in (`signin_dirs`, a folder for each side), or '': the agent's
    copy and the probe of the model tool read the same one."""
    return str((cfg.get(SIGNIN_DIRS) or {}).get(side) or '')


def signin_copy(root, name, tool, copy=True, folder=''):
    """A folder of this run's own holding a copy of the one tool's sign-in file, without its refresh token (and the
    stand-in state file a tool needs beside it, with nothing of the owner's). Outside the box, so an agent cannot
    commit it, and under a folder only the runner's user may enter."""
    base = Path(root) / '.factory' / 'signin'
    base.mkdir(parents=True, exist_ok=True)
    os.chmod(str(base), 0o700)
    d = base / name
    d.mkdir()
    src = tool.signin_source(folder)
    if copy and src is not None and src.is_file():
        try:
            kept = without_refresh(json.loads(src.read_text(encoding='utf-8')))
            textio.write_text((d / tool.signin_file), json.dumps(kept))
            if not kept:
                raise FactoryError(
                    'the sign-in of the %s tool holds only a stored API key, which is never copied into a run: sign '
                    "in with the tool's own login, then start again" % tool.name
                )
        except ValueError:
            pass  # not a sign-in this kit can read: nothing is copied, and doctor says the tool is not signed in
    for k, v in tool.signin_stub.items():
        textio.write_text((d / k), v)
    for p in [d] + list(d.iterdir()):
        os.chmod(str(p), 0o777 if p.is_dir() else 0o666)  # another uid may own the container's user
    return d


def own_signin(cfg, role, run_dir):
    """Under the owner's recorded choice: how the agent's own model tool signs in, as variables for its environment. A
    copy of its sign-in of this run's own (the sandbox's way: no refresh token) or its long-lived token, never the
    owner's folders."""
    tool = tool_of(cfg, role)
    if tool.signin_token_env and os.environ.get(tool.signin_token_env):
        return {tool.signin_token_env: os.environ[tool.signin_token_env]}
    folder = signin_dir(cfg, side_of(cfg, role))
    return {tool.signin_dir_env: str(signin_copy(run_dir, 'signin', tool, folder=folder))} if tool.signin_file else {}


def without_refresh(value):
    """The sign-in as a copy may hold it: every refresh token taken out. A tool that cannot renew its sign-in cannot
    spend the owner's refresh token (renewing may replace it, which ends the owner's own copy), and many agents may
    read the one file at once; the owner's own use of the tool keeps the file fresh."""
    if isinstance(value, dict):  # a stored API key never expires: it is not copied at all
        return {
            k: without_refresh(v)
            for k, v in value.items()
            if ('refresh' not in k.lower() or 'last' in k.lower()) and not re.search(r'api[_-]?key', k, re.I)
        }
    return [without_refresh(v) for v in value] if isinstance(value, list) else value


def du_mb(path):
    total = 0
    for dp, _dn, files in os.walk(str(path)):
        for f in files:
            try:
                total += os.lstat(os.path.join(dp, f)).st_size
            except OSError:
                pass
    return total // (1024 * 1024)


def free_mb(path):
    return shutil.disk_usage(str(path)).free // (1024 * 1024)


class Watch:
    """Stops the container when its box grows past the disk budget (bind mounts have no size limit of their own), or
    when the box's filesystem falls below `min_free_mb` free: a file the agent unlinked but keeps open is not in the
    box's listing, yet it still uses the host's disk. For a hard per-box limit, put `.factory/boxes` on a filesystem
    with quotas."""

    def __init__(self, rt, name, box, limit_mb, every=5.0, min_free_mb=0):
        self.rt, self.name, self.box, self.limit, self.every = rt, name, box, limit_mb, every
        self.min_free = min_free_mb
        self.low = None
        self.over = None
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def _loop(self):
        while not self._stop.wait(self.every):
            used = du_mb(self.box)
            free = free_mb(self.box) if self.min_free else None
            if used > self.limit or (free is not None and free < self.min_free):
                self.over = used
                self.low = free if free is not None and free < self.min_free else None
                run([self.rt, 'kill', self.name], timeout=60)
                return

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self._stop.set()
        self.thread.join(self.every + 1)


def make_box(root, cwd, name, s):
    """A fresh copy of the agent's worktree, outside every other path the runner uses, owned so the container user
    can write it. The relay pushes from it; the runner's worktree is never mounted."""
    box = Path(root) / '.factory' / 'boxes' / name
    if box.exists():
        shutil.rmtree(str(box))
    box.parent.mkdir(parents=True, exist_ok=True)
    room_for(cwd, box.parent, "the container's box (the files and all the history)", clone=True)  # before git begins
    git(Path(cwd), 'clone', '-q', '--no-hardlinks', '--no-local', str(cwd), str(box))
    if user_spec(s).split(':')[0] != str(account.uid()):
        for dp, dn, fn in os.walk(str(box)):  # another uid writes it: open the box itself, not its parents
            for p in [dp] + [os.path.join(dp, x) for x in dn + fn]:
                st = os.lstat(p)
                if stat.S_ISLNK(st.st_mode):
                    continue  # a committed link may point anywhere on the host: never follow it
                extra = 0o777 if stat.S_ISDIR(st.st_mode) else 0o666 | (0o111 if st.st_mode & 0o100 else 0)
                os.chmod(p, stat.S_IMODE(st.st_mode) | extra)
    return box


def wrapper(cfg, root):
    """The `wrap` hook for relay.launcher, or None when the config asks for no sandbox."""
    if runtime(cfg) == 'none':
        return None
    s = settings(cfg)
    rt = runtime(cfg)

    def wrap(argv, env, session, cwd, note, prompt_file=None):
        name = 'factory-%s-%s' % (session.ident.agent, uuid.uuid4().hex[:8])
        box = make_box(root, cwd, name, s)
        session.workdir = str(box)  # the relay pushes what the agent committed in its box
        cmd = [
            c.replace(SCRIPTS, KIT_IN + '/scripts').replace(sys.executable, 'python3')
            for c in argv[argv.index('--') + 1 :]
        ]
        cmd = [c.replace('python3 %s' % relay.CLIENT, 'python3 %s' % CLIENT_IN) for c in cmd]
        mounts = []
        if prompt_file:  # a tool that reads its prompt from a file: the run's own copy, read only
            mounts.append((str(prompt_file), PROMPT_IN + ':ro'))
            cmd = [c.replace(str(prompt_file), PROMPT_IN) for c in cmd]
            seen, there = (
                'python3 %s' % relay.CLIENT,
                'python3 %s' % CLIENT_IN,
            )  # the note names the client as in the box
            Path(prompt_file).write_text(
                Path(prompt_file).read_text(encoding='utf-8').replace(seen, there), encoding='utf-8'
            )
        inner = inner_env(cfg, env, session.ident)
        inner.update(FACTORY_WORKTREE=WORK_IN, FACTORY_RUN_DIR='/tmp/run', FACTORY_KIT=KIT_IN, FACTORY_HALT_FILE='')
        inner['FACTORY_GITLINK'] = gitlink.DIR_RECORD  # the box's clone has a git folder of its own
        inner['FACTORY_HALT_VIA_RELAY'] = '1'  # the hook's, in the box
        host_env = clean_env(['DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_CONFIG', 'CONTAINER_HOST', 'XDG_RUNTIME_DIR'])
        pass_env, folder, rec = [], None, []
        if hidden := env.get('FACTORY_HIDDEN'):  # what the owner hid is out of the box's clone too, by the same rule
            hiding.into(box, hiding.listed(hidden), git)
            mounts.append((hidden, HIDDEN_IN + ':ro'))
            inner['FACTORY_HIDDEN'] = HIDDEN_IN
        if access(cfg) == 'signin':  # the agent's own tool's sign-in and nothing else of the owner's
            tool = tool_of(cfg, session.ident.role)
            token = tool.signin_token_env
            use_token = bool(token and os.environ.get(token))  # the long-lived token is the first route: no copy
            if tool.signin_file:
                folder = signin_copy(root, name, tool, not use_token, signin_dir(cfg, side_of(cfg, session.ident.role)))
                mounts.append((folder, SIGNIN_IN))
                if tool.hook_via == 'folder':  # the hook runs from the kit's read-only mount, in the tool's own folder
                    codexhook.write(folder, 'python3', KIT_IN + '/scripts/freshstart/codexhook.py', SIGNIN_IN)
                    mounts += [(folder / n, '%s/%s:ro' % (SIGNIN_IN, n)) for n in ('hooks.json', 'config.toml')]
                inner[tool.signin_dir_env] = SIGNIN_IN
            if use_token:
                pass_env.append(token)
                host_env[token] = os.environ[token]
            session.hosts = tool.signin_hosts  # the proxy lets this agent reach its own tool's service, no other
        names = servers.agent_names(cfg, session.ident.role)  # the agent's servers run inside its own container
        entry = servers.inside_script(servers.parse(servers.files(root, cfg))[0], names) if names else ''
        hooked = tool_of(cfg, session.ident.role)
        if hooked.hook_via:  # the guard's records (events, refusals, a park file) land in the run's own folder
            mounts.extend(rec := codexhook.mount(env))
        mounts.append((SCRIPTS, KIT_IN + '/scripts:ro'))  # the guard's code, read only: its hook runs from here
        if deploy := env.get('FACTORY_DEPLOY_NAMES_FILE'):  # read only, as the hidden list
            mounts.append((deploy, NAMES_IN + ':ro'))
            inner['FACTORY_DEPLOY_NAMES_FILE'] = NAMES_IN
        full = container_argv(cfg, name, box, session.path, inner, cmd, mounts, pass_env, entry)
        adapters.ON_STOP[name] = lambda: run([rt, 'kill', name], env=host_env, timeout=60)  # a stopped runner
        leftovers.record('container', name, runtime=rt)  # and a runner that dies leaves it for the next to end
        watch = Watch(rt, name, box, s['disk_mb'], min_free_mb=int(s['min_free_mb'])).start()
        note = note.replace('python3 %s' % relay.CLIENT, 'python3 %s' % CLIENT_IN)

        def done(_result):
            adapters.ON_STOP.pop(name, None)
            leftovers.forget('container', name)
            watch.stop()
            run([rt, 'rm', '-f', name], env=host_env, timeout=60)  # a timed-out client leaves its container
            if folder:
                shutil.rmtree(str(folder), ignore_errors=True)
            shutil.rmtree(str(box), ignore_errors=True)
            if (
                rec and hooked.hook_via == 'folder' and (why := codexhook.after(rec, _result))
            ):  # the canary: calls made, no decision of the guard
                return why
            if watch.low is not None:
                return 'sandbox: stopped, %d MB left on the disk (min_free_mb %d)\n' % (watch.low, s['min_free_mb'])
            if watch.over is not None:
                return 'sandbox: stopped, the box used %d MB of %d MB disk\n' % (watch.over, s['disk_mb'])
            return ''

        return full, host_env, note, done

    return wrap


def tool_problem(cfg):
    """(why, answer): why the container tool cannot start a container now ('' when it answers), and what it answered."""
    rt = runtime(cfg)
    if not shutil.which(rt):
        return 'is not installed', None
    r = run([rt, 'version', '--format', '{{.Server.Version}}'] if rt == 'docker' else [rt, 'version'], timeout=30)
    if r.returncode != 0:
        return 'does not answer: %s' % (r.stderr or r.stdout).strip()[:200], r
    return '', r


IMAGE_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._/:@+-]*')  # what a container program takes as an image: no dash first


def image_problem(rt, image):
    """Why the image the settings name is not here ('' when it is): it is built by the owner, never by the kit."""
    if not isinstance(image, str) or not IMAGE_NAME.fullmatch(image):
        seen = ''.join(c if c.isprintable() else '?' for c in str(image))[:60]
        return (
            'the image name %r is not a name %s takes (letters, digits and . _ / : @ + -, not starting with a dash)'
            % (
                seen,
                rt,
            )
        )
    r = run([rt, 'image', 'inspect', image], timeout=30)
    if r.returncode == 124:
        return '%s did not answer in time when asked whether the image %s is on this computer: try again' % (rt, image)
    if r.returncode == 0:
        return ''
    return (
        'the image %s is not on this computer: build it, an image with python3, git and the model tools in it (for '
        'example `%s build -t %s .`), then run this again' % (image, rt, image)
    )


def level(cfg):
    """(problem, line) for doctor: the isolation level this config gives."""
    try:
        rt = runtime(cfg)
    except FactoryError as e:
        return True, str(e)
    if rt == 'none':
        return False, 'info    Agents run as you, with your network and files' + (
            '' if on_this_computer(cfg) else '; real work runs them in a container'
        )
    s = settings(cfg)
    gone, r = tool_problem(cfg)
    if gone:
        return True, 'isolation: %s %s' % (rt, gone)
    if not s['image']:
        return True, 'isolation: sandbox.image is not set'
    try:
        user = user_spec(s)
    except FactoryError as e:
        return True, 'isolation: %s' % e
    if why := image_problem(rt, s['image']):
        return True, 'isolation: %s' % why
    allow = ', '.join(s['network_allow']) or 'none'
    return False, (
        'ok      isolation: container (%s %s, image %s, user %s, network: the relay only (model calls; HTTPS to %s), '
        'memory %d MB, cpus %s, disk %d MB, pids %d; kernel hardening is the runtime\'s)'
        % (rt, r.stdout.strip().splitlines()[0] if r.stdout.strip() else '', s['image'], user, allow,
           s['memory_mb'], s['cpus'], s['disk_mb'], s['pids'])
    )  # fmt: skip
