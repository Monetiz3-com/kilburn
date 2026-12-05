"""The harness of the whole first day: the kit's REAL command line, run as a child process in a temporary project.

What is real: `python3 scripts/factory.py ...` (through `firstday_launcher.py`, which only swaps the GitHub client),
real
git, a real project folder, a private HOME and temp folder, a real pseudo-terminal for the commands that are the owner's
at a terminal (the harness types the owner's answers when a prompt appears) or no terminal for the commands a chat runs.

What is replaced, and nothing else: GitHub (the tests' in-memory `RepoGitHub` over a local bare origin, kept between
commands in a state file); the model tools `claude` and `codex` (the tests' stand-in); `gh` (never signed in); `npm`;
the network (every proxy variable points at a listener of the harness: a connection that arrives fails the walk).
The project's `origin` is a GitHub address that git maps to the bare folder (`url.<folder>.insteadOf` in the private
HOME's git configuration), so the kit sees an address of GitHub's own form and git needs no network.

After every command the harness holds the line, the exit code, the output and the project's `git status` in a
transcript that a failing walk prints, and checks the properties that hold for EVERY command (`check_properties`)."""

import contextlib
import json
import os
import pty
import re
import select
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path; only the harness's own process, never the child's)

HERE = Path(__file__).resolve().parent
KIT = HERE.parent
FACTORY = KIT / 'scripts' / 'factory.py'
LAUNCHER = HERE / 'firstday_launcher.py'
ADDRESS = 'https://github.com/acme/widgets.git'  # what `origin` says; git maps it to the bare folder
BOUND = 120  # seconds a command may take on a small shape
SILENT = 30  # seconds a command may print nothing (a line of progress at least this often)
LINE_LIMIT = 2000  # characters of one output line
# the walk's git name is no word a plan holds: the kit treats a computer's git user name as a private name
ID = {
    'GIT_AUTHOR_NAME': 'Zyx Qwv',
    'GIT_AUTHOR_EMAIL': 'day@users.noreply.github.com',
    'GIT_COMMITTER_NAME': 'Zyx Qwv',
    'GIT_COMMITTER_EMAIL': 'day@users.noreply.github.com',
}


PRIVATE = {}  # HOME and the rest of the private environment, for the harness's own git calls


def git(root, *args, check=True, env=None):
    done = subprocess.run(
        ['git', '-C', str(root), *args],
        capture_output=True,
        text=True,
        env=dict(os.environ, **ID, **PRIVATE, **(env or {})),
    )
    if check and done.returncode:
        raise RuntimeError('git %s: %s' % (' '.join(args), done.stderr.strip()))
    return done.stdout


class Listener:
    """A server on this computer that every proxy variable points at: a command that tries to reach the network
    connects here, and the attempt is kept (what it asked for, when the first bytes say so)."""

    def __init__(self, kind='the proxy'):
        self.kind = kind
        self.attempts = []
        self.sock = socket.socket()
        self.sock.bind(('127.0.0.1', 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            with contextlib.closing(conn):
                conn.settimeout(0.3)
                try:
                    first = conn.recv(300).decode(errors='replace').split('\r\n')[0]
                except OSError:
                    first = ''
                self.attempts.append(first or '(a connection with no request)')

    @property
    def url(self):
        return 'http://127.0.0.1:%d' % self.port


_listener = []


def listener(reach=False):
    """The proxy of every command (a connection to it is a command that reached for the network), and, apart, the
    port that answers the kit's one question whether github.com answers."""
    if not _listener:
        _listener.extend([Listener(), Listener('the reach check')])
    return _listener[1 if reach else 0]


def tree(root, skip=('.git',)):
    """{relative path: (size, modified time, mode)} of every file and link under `root` (not under a skipped name)."""
    out = {}
    for here, folders, files in os.walk(str(root)):
        folders[:] = [f for f in folders if f not in skip]
        for name in files + [f for f in folders if os.path.islink(os.path.join(here, f))]:
            path = os.path.join(here, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            out[os.path.relpath(path, str(root))] = (st.st_size, st.st_mtime_ns, st.st_mode)
    return out


def size_of(root):
    return sum(v[0] for v in tree(root, skip=()).values())


def changes(before, after):
    """What differs between two `tree` snapshots: (added, removed, changed) names."""
    return (
        sorted(set(after) - set(before)),
        sorted(set(before) - set(after)),
        sorted(k for k in before if k in after and before[k][:1] + before[k][2:] != after[k][:1] + after[k][2:]),
    )


class Result:
    def __init__(self, line, code, out, seconds, status, added, removed, changed):
        self.line, self.code, self.out, self.seconds, self.status = line, code, out, seconds, status
        self.added, self.removed, self.changed = added, removed, changed

    def __str__(self):
        return self.out


class Failed(AssertionError):
    """A walk step failed: the message names the step and the page's sentence, and the transcript follows it."""


class Day:
    """One first day on one project: `Day(files)` makes the project, `run(...)` is one command through the real command
    line, `transcript()` is everything that happened."""

    def __init__(self, files, executable=(), name='widgets', kept=(), cloud=''):
        self.base = Path(tempfile.mkdtemp(prefix='firstday-')).resolve()
        self.cloud = cloud  # the name of a cloud tool (a stand-in) on the path; none: no cloud tool of this machine is
        self.home, self.tmp, self.bin = self.base / 'home', self.base / 'tmp', self.base / 'bin'
        self.area = self.base / 'area'  # where a new home may be made (`--folder`)
        self.github = self.base / 'github'  # GitHub's side: https://github.com/OWNER/NAME.git is OWNER/NAME.git in here
        self.origin = self.github / 'acme' / 'widgets.git'
        self.ghside = self.base / 'ghside'
        self.state = self.base / 'state.pickle'
        self.project = self.base / 'project'
        self.log = []
        self.net_log = self.base / 'network.log'
        self.told_to_keep = set(kept)  # files the owner was told to keep: they must exist at the end
        self.typed_keys = set()
        self.typed_in = []
        self.extra_env = {}
        for folder in (self.home, self.tmp, self.bin, self.area, self.origin.parent):
            folder.mkdir(parents=True, exist_ok=True)
        self.real_home = _paths.REAL_HOME
        PRIVATE.update(HOME=str(self.home), GIT_CONFIG_NOSYSTEM='1', XDG_CONFIG_HOME=str(self.home / '.config'))
        self.before_home = self.home_listing()
        self.stand_ins()
        self.sign_ins()
        (self.home / '.gitconfig').write_text(
            '[user]\n\tname = Zyx Qwv\n\temail = day@users.noreply.github.com\n[init]\n\tdefaultBranch = main\n'
            '[url "%s/"]\n\tinsteadOf = https://github.com/\n' % self.github
        )
        git(self.base, 'init', '-q', '--bare', str(self.origin))
        self.make_project(files, executable)
        git(self.base, 'clone', '-q', str(self.origin), str(self.ghside))
        self.kit_before = self.kit_status()

    def store_tokens(self):
        """The owner has stored each account's token where the settings name it (set-up's last list says how): the
        double
        reads `token-LOGIN` as an account that acts as LOGIN."""
        self.extra_env.update(
            FACTORY_BUILDER_TOKEN='token-bot-build',
            FACTORY_REVIEWER_TOKEN='token-bot-review',
            FACTORY_MERGE_TOKEN='token-bot-merge',
            FACTORY_RUNNER_TOKEN='token-the-owner',
        )

    def kit_git(self, *args):
        return subprocess.run(['git', '-C', str(KIT), *args], capture_output=True, text=True).stdout

    # ---- the project and the computer
    def make_project(self, files, executable):
        self.project.mkdir()
        git(self.project, 'init', '-q', '-b', 'main')
        for name, text in files.items():
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if text is None:
                continue
            if isinstance(text, bytes):
                path.write_bytes(text)
            else:
                path.write_text(text if isinstance(text, str) else json.dumps(text, indent=2) + '\n')
            if name in executable:
                path.chmod(path.stat().st_mode | stat.S_IXUSR)
        git(self.project, 'remote', 'add', 'origin', ADDRESS)
        if files:
            git(self.project, 'add', '-A')
            git(self.project, 'commit', '-q', '-m', 'the project as it was')
            git(self.project, 'push', '-q', 'origin', 'main')
            git(self.project, 'fetch', '-q', 'origin')

    def stand_ins(self):
        """The model tools, `gh`, `docker` (compose only) and `npm` on every command's path: the tests' stand-ins."""
        py = sys.executable
        tool = HERE / 'standin_model_tool.py'
        for name in ('claude', 'codex'):
            self.script(
                name,
                '#!/bin/sh\ncase " $* " in *" --model "*) exec "%s" "%s" "$@";; esac\nexec "%s" "%s" --model ok "$@"\n'
                % (py, tool, py, tool),
            )
        real_git = shutil.which('git')
        self.script(  # git's network is GitHub's side here: an address of github.com is a bare folder (no kit change)
            'git',
            '#!/bin/sh\nsub=""; skip=0\nfor a in "$@"; do\n  if [ $skip = 1 ]; then skip=0; continue; fi\n'
            '  case "$a" in -c|-C) skip=1;; -*) ;; *) sub="$a"; break;; esac\ndone\n'
            'case "$sub" in fetch|push|clone|ls-remote|pull)\n'
            '  exec "%s" -c "url.%s/.insteadOf=https://github.com/" "$@";;\nesac\n'
            'exec "%s" "$@"\n' % (real_git, self.github, real_git),
        )
        # `gh`: the owner's sign-in answers the few calls a command makes of it; an agent's two writes go to the double
        double = self.socket_path()  # said here: an agent's environment is its own
        self.script(
            'gh', '#!/bin/sh\nFIRSTDAY_DOUBLE="%s" exec "%s" "%s" "$@"\n' % (double, py, HERE / 'firstday_gh.py')
        )
        # `docker`: a project's compose file names the servers its tests need, and set-up starts them before it proves
        # the tests; a walk is not about a container tool, so it answers `compose up` and `compose down` and nothing
        # else (a real one pulled an image on Linux and was not there on a Mac, and the walk's result followed it)
        self.script(
            'docker',
            '#!/bin/sh\ncase "$1 $2" in\n  "compose up"|"compose down") exit 0;;\nesac\n'
            'echo "docker: no daemon in a walk" >&2\nexit 1\n',
        )
        self.script(
            'npm',
            '#!/usr/bin/env python3\nimport json, subprocess, sys\n'
            'if sys.argv[1:] in (["install"], ["ci"]):\n    sys.exit(print("up to date, audited 1 package in 1s"))\n'
            'if [a for a in sys.argv[1:] if not a.startswith("-")] != ["test"]:\n'
            '    sys.exit("npm: only `npm test` and `npm install` exist in a walk")\n'
            'script = json.load(open("package.json")).get("scripts", {}).get("test")\n'
            'sys.exit(subprocess.call(script, shell=True) if script else 1)\n',
        )

    def sign_ins(self):
        """The two model tools are signed in on this computer, as for an owner who has them: the files each keeps its
        sign-in in exist in the private home (with nothing in them that is a key)."""
        for name in ('.claude/.credentials.json', '.codex/auth.json'):
            path = self.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"signed_in": "a stand-in for the owner\'s sign-in"}\n')
            path.chmod(0o600)

        self.script(  # pnpm: install and build do nothing, `test` and `run` run the project's own script
            'pnpm',
            '#!/usr/bin/env python3\nimport json, subprocess, sys\na = sys.argv[1:]\n'
            'if a[:1] in (["install"], ["i"]) or a[:2] == ["-r", "build"]:\n    sys.exit(print("Done in 1s"))\n'
            'if a[:1] == ["test"] or a[:1] == ["run"]:\n'
            '    name = "test" if a[0] == "test" else a[1]\n'
            '    script = json.load(open("package.json")).get("scripts", {}).get(name)\n'
            '    sys.exit(subprocess.call(script, shell=True) if script else 1)\n'
            'sys.exit("pnpm: only install, test and run exist in a walk")\n',
        )
        self.script('vitest', '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, HERE / 'firstday_vitest.py'))

    def local_bin(self):
        """This machine's /usr/local/bin without the cloud tools the kit looks for (whether the project may reach a
        cloud depends on them being on the path: a walk is the same on every machine). A walk with `cloud='aws'` has a
        stand-in of that name, that does nothing."""
        where = self.without_cloud_tools(Path('/usr/local/bin'), 'localbin')
        if self.cloud and not (where / self.cloud).exists():
            (where / self.cloud).write_text('#!/bin/sh\nexit 0\n')
            (where / self.cloud).chmod(0o755)
        return where

    @staticmethod
    def cloud_tools():
        """The kit's own list of cloud tools, read from its file (the tests' `_paths` empties it in this process)."""
        import re

        text = (HERE.parent / 'scripts' / 'freshstart' / 'hookless.py').read_text()
        return set(re.search(r"^TOOLS = '([^']*)'", text, re.M).group(1).split()) | {'bq'}

    def without_cloud_tools(self, folder, name):
        """`folder` as a folder of links to everything in it but the cloud tools. On a hosted runner (GitHub's Ubuntu
        images) gcloud, gsutil, az and kubectl are in /usr/bin, not /usr/local/bin, so each folder of the path is
        filtered, not only /usr/local/bin."""
        where = self.base / name
        if not where.exists():
            where.mkdir()
            gone = self.cloud_tools()
            try:
                entries = list(Path(folder).iterdir())
            except OSError:
                entries = []
            for f in entries:
                if f.name not in gone:
                    (where / f.name).symlink_to(f)
        return where

    def system_folder(self, folder, name):
        """`folder` as it is when no cloud tool is in it (most machines); otherwise a filtered copy of it."""
        folder = Path(folder)
        if not any((folder / t).exists() for t in self.cloud_tools()):
            return str(folder)
        return str(self.without_cloud_tools(folder, name))

    def socket_path(self):
        """Where the double's socket is: a short folder of its own (a unix socket's path may not pass about 100
        characters, and the temp folder of an upload's fast set is deep)."""
        if not getattr(self, '_socket_dir', None):
            self._socket_dir = Path(tempfile.mkdtemp(prefix='fd', dir='/tmp'))
        return self._socket_dir / 's'

    def scripted_agent(self, codex_guard=False):
        """The model tools are a scripted agent (`firstday_agent.py`): it reads the prompt, finds its role and does
        what the
        prompt asks with `git` and `gh`, for the one card of the tiny plan; any other prompt is answered `ok.` The
        `codex` stand-in shows no guard (it prints no line of its calls and runs no hook) unless `codex_guard`: then
        it runs the hook of its own folder for each command and says what it runs, as the tool does."""
        for name in ('claude', 'codex'):
            self.script(
                name,
                '#!/bin/sh\nFIRSTDAY_TOOL="%s" FIRSTDAY_UNGUARDED="%s" FIRSTDAY_LOG="%s" FIRSTDAY_UNKNOWN="%s" '
                'exec "%s" "%s" "$@"\n'
                % (
                    name,
                    '0' if (codex_guard or name == 'claude') else '1',
                    self.base / 'agent.log',
                    self.base / 'unknown.txt',
                    sys.executable,
                    HERE / 'firstday_agent.py',
                ),
            )

    def script(self, name, text):
        path = self.bin / name
        path.write_text(text)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def environment(self):
        proxy = listener().url if socket_ok() else 'http://127.0.0.1:9'
        env = {
            'PATH': os.pathsep.join(
                [str(self.bin), str(self.local_bin())]
                + [self.system_folder(Path(sys.executable).parent, 'pythonbin')]
                * (Path(sys.executable).parent != Path('/usr/local/bin'))
                + [self.system_folder('/usr/bin', 'usrbin'), self.system_folder('/bin', 'bin_')]
            ),
            'HOME': str(self.home),
            'TMPDIR': str(self.tmp),
            'LANG': 'C.UTF-8',
            'TERM': 'xterm',
            'COLUMNS': '100',
            'PYTHONDONTWRITEBYTECODE': '1',
            'GIT_CONFIG_NOSYSTEM': '1',
            'NO_COLOR': '1',
            'PYTHONPATH': str(HERE / 'firstday_net'),  # the kit's own process refuses a host but this computer
            'FIRSTDAY_NET_LOG': str(self.net_log),
            'FIRSTDAY_MEMORY_MB': str(64 * 1024),  # the machine's free memory as stated (firstday_net)
            'FIRSTDAY_SOCKET': str(self.socket_path()),
            'FIRSTDAY_REACH_PORT': str(listener(reach=True).port) if socket_ok() else '',
        }
        for name in ('http_proxy', 'https_proxy', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY'):
            env[name] = proxy
        env['no_proxy'] = env['NO_PROXY'] = '127.0.0.1,localhost'
        env.update(self.extra_env)
        return env

    def home_listing(self):
        """The places in the real home where the kit's skills and the tools' settings go (what is named like the
        kit's own
        is watched: other things there are written by the computer's own tools at any time): a walk writes none."""
        out = {}
        home = Path(self.real_home)
        names = ('.claude/skills/factory*', '.codex/skills/factory*', '.agents/skills/factory*', '.codex/hooks.json')
        names += ('.codex/config.toml', '.claude/settings.json', '.claude/CLAUDE.md', '.config/kilburn', '.gitconfig')
        for pattern in names:
            for path in sorted(home.glob(pattern)):
                out[str(path.relative_to(home))] = tree(path, skip=()) if path.is_dir() else (path.stat().st_mtime_ns,)
        return out

    def kit_status(self):
        # the kit's own code and pages, not its tests or change notes: other tests that run at the same time in this
        # checkout (the fast set runs on every core) write there, and a command of the walk never does
        return self.kit_git(
            'status', '--porcelain', '--', 'scripts', 'skills', 'docs', 'templates', 'packs', 'profiles'
        )

    # ---- one command
    def run(self, *args, tty=False, typed=(), answers=None, readonly=False, limit=BOUND, cwd=None, label=''):
        """One command through the real command line. `tty`: a pseudo-terminal that types `typed`;
        not a terminal: no stdin at all. `answers`: the answers file's content (written outside the project, as a
        chat writes it) and the command gets `--answers FILE` appended. `readonly`: the page calls this command
        read-only, so nothing may change. Returns a Result."""
        args = list(args)
        if answers is not None:
            self.answers_file = (
                self.project.parent / 'kilburn-answers' / (self.project.name + '.json')
            )  # the place a chat uses
            self.answers_file.parent.mkdir(exist_ok=True)
            self.answers_file.write_text(json.dumps(answers))
            args += ['--answers', str(self.answers_file)]
        here = Path(cwd or self.project)
        before, before_tmp = tree(here), size_of(self.tmp)
        before_all = {p: tree(p, skip=('.git',)) for p in (self.home,)}
        command = [sys.executable, str(LAUNCHER), str(self.state), str(self.ghside), str(self.origin)] + args
        shown = 'python3 scripts/factory.py ' + ' '.join(args)
        started = time.time()
        gaps = []
        if tty:
            self.typed_in = []
            code, out = self.at_a_terminal(command, here, list(typed), limit, gaps)
        else:
            code, out = self.without_a_terminal(command, here, limit, gaps)
        seconds = time.time() - started
        after = tree(here)
        status = git(here, 'status', '--short', '--branch', check=False) if (here / '.git').exists() else ''
        added, removed, changed = changes(before, after)
        result = Result(shown, code, out, seconds, status, added, removed, changed)
        result.label = label
        result.tty = tty
        result.had_answers = answers is not None
        result.tmp_grew = size_of(self.tmp) - before_tmp
        result.gaps = gaps
        result.home_changed = changes(before_all[self.home], tree(self.home, skip=('.git',)))
        result.keys_held = (
            len(answers or {})
            + (len(self.typed_in) if tty else 0)
            + sum(a in ('--must-stay', '--new-home') for a in args)
        )
        self.log.append(result)
        self.check_properties(result, readonly, limit)
        return result

    def without_a_terminal(self, command, cwd, limit, gaps):
        """Run with no terminal (no stdin at all), as a chat's command runs; the output is read as it comes, so that the
        time between two pieces of it is known (a command that is silent for long shows no progress)."""
        proc = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=self.environment(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        out, started, last = b'', time.time(), time.time()
        while True:
            ready, _, _ = select.select([proc.stdout], [], [], 0.5)
            if ready:
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                gaps.append(time.time() - last)
                last, out = time.time(), out + chunk
            elif proc.poll() is not None:
                break
            if time.time() - started > limit:
                out += b'\n[the harness stopped it: over %ds]' % limit
                proc.kill()
                break
        gaps.append(time.time() - last)
        proc.stdout.close()
        proc.wait()
        return proc.returncode, out.decode(errors='replace')

    def at_a_terminal(self, command, cwd, typed, limit, gaps):
        """Run in a pseudo-terminal, as the owner does; when the command waits at a prompt, type the next answer whose
        pattern the prompt holds. A prompt nothing matches fails the step (never a silent Enter): the walk says what the
        command waited for."""
        env = self.environment()
        master, slave = pty.openpty()
        proc = subprocess.Popen(
            command,
            cwd=str(cwd),
            env=env,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
            close_fds=True,
        )
        os.close(slave)
        fd, out, mark, started, last = master, b'', 0, time.time(), time.time()
        pending = list(typed)
        try:
            while True:
                ready, _, _ = select.select([fd], [], [], 0.4)
                if ready:
                    try:
                        chunk = os.read(fd, 4096)
                    except OSError:
                        break
                    if not chunk:
                        break
                    gaps.append(time.time() - last)
                    last, out = time.time(), out + chunk
                    continue
                if proc.poll() is not None:
                    break
                tail = out[mark:].decode(errors='replace')
                # quiet, and the last line has no end: the command waits at a prompt (one that is busy ends its lines)
                if time.time() - last > 0.8 and tail.strip() and not tail.endswith(('\n', '\r')):
                    match = next((t for t in pending if re.search(t[0], tail, re.S)), None)
                    found = re.search(match[0], tail, re.S) if match else None
                    if match is None:
                        out += b'\n[the harness: the command waits at a prompt no typed answer matches]\n'
                        proc.kill()
                        break
                    if len(match) == 2:  # one with a third part is typed at every prompt it matches
                        pending.remove(match)
                    reply = match[1](found) if callable(match[1]) else match[1]  # a function says it from the prompt
                    os.write(fd, (reply + '\n').encode())
                    self.typed_in.append(reply)
                    mark, last = len(out), time.time()
                if time.time() - started > limit:
                    out += b'\n[the harness stopped it: over %ds]' % limit
                    proc.kill()
                    break
        finally:
            with contextlib.suppress(OSError):
                os.close(fd)
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        code = proc.returncode
        text = out.decode(errors='replace').replace('\r\n', '\n')
        return code, text

    # ---- the properties of every command
    FUTURE = re.compile(
        r'\b(would|will be|will|if you|if it|only if|nothing was kept|as it was|is gone|not exist)\b', re.I
    )

    def check_properties(self, r, readonly, limit):
        """What must hold of EVERY command of every walk, said once here and asserted for each one. Each problem is kept
        with a tag (`r.problems`: [(tag, sentence)]); a test per tag reads them (`problems`), so a fault that is known
        and
        reported is marked as an expected failure for its tag and the others still hold."""
        problems = []
        if 'Traceback (most recent call last)' in r.out:
            problems.append(('traceback', 'a traceback was printed'))
        long_lines = [len(line) for line in r.out.split('\n') if len(line) > LINE_LIMIT]
        if long_lines:
            problems.append(('long line', 'an output line of %d characters (over %d)' % (long_lines[0], LINE_LIMIT)))
        if r.seconds > limit:
            problems.append(('slow', 'it took %.0f seconds (the bound is %d)' % (r.seconds, limit)))
        if readonly and (r.added or r.removed or r.changed or r.tmp_grew > 0 or any(r.home_changed)):
            problems.append(
                (
                    'read-only wrote',
                    'the page calls it read-only, and it wrote: added %s, removed %s, changed %s, '
                    'the temp folder grew %d bytes, the private home changed %s'
                    % (r.added[:6], r.removed[:6], r.changed[:6], r.tmp_grew, [x[:6] for x in r.home_changed]),
                )
            )
        if r.gaps and max(r.gaps) > SILENT:
            problems.append(('silent', 'no line of progress for %.0f seconds (at most %d)' % (max(r.gaps), SILENT)))
        if self.home_listing() != self.before_home:
            problems.append(('wrote outside', "it wrote in the computer's real home folder, outside the private one"))
        if self.kit_status() != self.kit_before:
            problems.append(('wrote outside', "it changed the kit's own checkout"))
        reached = list(listener().attempts) if socket_ok() else []
        if self.net_log.is_file():
            reached += self.net_log.read_text().split('\n')[:-1]
            self.net_log.unlink()
        if reached:
            problems.append(('network', 'it tried the network: %s' % reached[:3]))
            listener().attempts.clear()
        held = r.keys_held
        said = len(re.findall(r'\(your answer\)', r.out))
        if said > held:
            problems.append(
                (
                    'your answer',
                    '"your answer" is printed %d time(s), and the answers file and the typed input held %d'
                    % (said, held),
                )
            )
        for path in self.sentences_naming_missing_files(r):
            problems.append(('missing file', 'a sentence names %s, which does not exist at that moment' % path))
        r.problems = problems

    PATH = re.compile(r'(?<![\w/.-])((?:/tmp/firstday-[\w.-]+/[\w./@+~-]*[\w/])|(?:\.factory/[\w./-]*\w))')

    def sentences_naming_missing_files(self, r):
        """The paths the output names (absolute ones inside this walk's folder, and the kit's own `.factory/` paths)
        that do not exist when the command ends. A line that says what would be written, or what was taken away, is
        not a claim that the file is there."""
        out, future = [], False
        for line in r.out.split('\n'):
            if re.search(r'would write|would do|would change|I would|would be', line, re.I):
                future = True
            elif not line.strip():
                future = False
            if future or self.FUTURE.search(line) or line.lstrip().startswith(('wrote ', 'info ')):
                continue
            for path in self.PATH.findall(line):
                found = Path(path) if path.startswith('/') else self.project / path
                if not found.exists() and not found.is_symlink() and path not in out:
                    out.append(path)
        return out

    def problems(self, tag, skip_lines=()):
        """[(command line, sentence)] of every command so far that broke the property `tag`."""
        return [(r.line, text) for r in self.log for t, text in r.problems if t == tag and r.line not in skip_lines]

    def transcript(self):
        """Every command so far: its line, exit code, seconds, output and the project's git status after it."""
        parts = []
        for r in self.log:
            body = r.out
            if len(body) > 7000:
                body = body[:3500] + '\n[... %d characters left out ...]\n' % (len(body) - 7000) + body[-3500:]
            parts.append(
                '$ %s%s\n[exit %s, %.1fs, %s]\n%s\n[git status after]\n%s'
                % (
                    r.line,
                    ' (at a terminal)' if r.tty else '',
                    r.code,
                    r.seconds,
                    'with an answers file' if r.had_answers else 'no answers file',
                    body.rstrip(),
                    r.status.rstrip(),
                )
            )
        return '\n----\n'.join(parts)

    def fail(self, step, page_says, why):
        raise Failed('%s\n  the page says: "%s"\n  but: %s\n\n%s' % (step, page_says, why, self.transcript()))

    def expect(self, step, page_says, condition, why=''):
        if not condition:
            self.fail(step, page_says, why)

    # ---- GitHub's side, and the owner's own moves there
    def on_github(self, op, *args):
        """An operation on the double that is no command of the kit (the launcher's `@op`): what the owner does on
        GitHub
        or what GitHub holds. Returns what it printed, read as JSON."""
        done = subprocess.run(
            [
                sys.executable,
                str(LAUNCHER),
                str(self.state),
                str(self.ghside),
                str(self.origin),
                '@' + op,
                *map(str, args),
            ],
            env=self.environment(),
            capture_output=True,
            text=True,
        )
        if done.returncode:
            raise RuntimeError('the double: %s %s: %s' % (op, args, done.stderr.strip()[-400:]))
        return json.loads(done.stdout) if done.stdout.strip() else None

    def shell(self, command, cwd=None):
        """A command of the project's own (its tests, its build), run in the walk's environment: (exit code, output)."""
        done = subprocess.run(
            command, shell=True, cwd=str(cwd or self.project), env=self.environment(), capture_output=True, text=True
        )
        return done.returncode, done.stdout + done.stderr

    def open_pr_as(self, login, branch, path, text, title, body=''):
        """A pull request somebody else opened on GitHub: `login` pushed `branch` (main with the file `path` made or
        changed) and opened it. Returns its number."""
        self.on_github('create_branch', branch, self.on_github('branch_sha', 'main'))
        self.on_github('put_file', branch, path, text, title)
        return self.on_github('agent_pr', login, branch, 'main', title, body or title)['number']

    def merge(self, number):
        """The owner presses GitHub's merge button on pull request `number`, then pulls main into the project."""
        self.on_github('owner_merges', number)
        return self.pull()

    def pull(self):
        return git(self.project, 'pull', '-q', 'origin', 'main', check=False)

    def close(self):
        shutil.rmtree(str(self.base), ignore_errors=True)
        if getattr(self, '_socket_dir', None):
            shutil.rmtree(str(self._socket_dir), ignore_errors=True)


_sockets = []


def socket_ok():
    if not _sockets:
        try:
            with contextlib.closing(socket.socket()) as s:
                s.bind(('127.0.0.1', 0))
            _sockets.append(True)
        except OSError:
            _sockets.append(False)
    return _sockets[0]
