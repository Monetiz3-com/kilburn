# 0.9.2, track W: the kit on native Windows (KI-39) (design only)

This is a plan, as of 2 December 2026, for track W of release 0.9.2 (a design): the owner chose to support Windows
directly, and not only through WSL. Status: designed, nothing built. No product code goes in with this page; the tests
that show what can be shown on Linux are in `tests/test_w092_windows_native.py`, each fault marked `expectedFailure`
with its id (the gate stays green, and a test turns into an "unexpected success" the day its fault is fixed: whoever
fixes it removes the mark), each with a control that passes now. It is kept as written; what is true now is in the
[PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md). The other model family reviews this design before anyone builds.

Nobody can run Windows where this was written. Everything below that says what Windows does is from the documented
behaviour of Python 3.9 to 3.13 on Windows and of Git for Windows, and is marked **to prove** where only a Windows run
can settle it. The first Windows run of CI is the real census; this one is of the code.

## 1. The census (step 1: what the kit assumes about POSIX)

Counted by a script over every non-comment line of `scripts/` (the core is `scripts/sfk/*.py` and `scripts/factory.py`),
then read by hand for the classes that matter. A line counts once for each area it matches; a count is of lines, not of
faults.

| area | lines | in the core | in the packages |
| --- | --- | --- | --- |
| `fcntl` (file locks) | 16 | 8 | reporting 4, codemap 3, readers 1 |
| signals, process groups, new sessions (`signal.*`, `SIGHUP`, `killpg`, `start_new_session`, `os.kill`) | 23 | 15 | freshstart 3, onboarding 2, codemap 1, setupguard 1, commandline 1 |
| safe opens (`O_NOFOLLOW`, `O_DIRECTORY`, `O_NONBLOCK`, `dir_fd`) | 11 | 4 | chatstart 7 |
| owner and mode (`getuid`, `geteuid`, `chmod`, `umask`, `st_uid`, `X_OK`) | 23 | 11 | chatstart 5, freshstart 4, reporting 1, codemap 1, readers 1 |
| links (`os.link`, symlinks, `readlink`, `lstat`, `realpath`) | 122 | 31 | freshstart 59, chatstart 10, setupguard 7, codemap 6, management 4, reporting 3 |
| the shell (`sh -c`, `/bin/sh`, `bash`, `shell=True`) | 37 | 7 | freshstart 24, and one each in six other packages |
| `python3` as a program name | 13 | 11 | readers 1, freshstart 1 |
| POSIX path literals (`/tmp`, `/dev/null`, `/usr`, `/etc`, `/bin`, `/var`, `/proc`) | 49 | 15 | freshstart 25, infra 6, three others one each |
| `HOME`, `XDG_*`, `~` | 62 | 25 | freshstart 24, chatstart 7, infra 3, reporting 2, management 1 |
| unix sockets | 7 | 6 | reporting 1 |
| `fork`, `multiprocessing` | 4 | 0 | codemap 3, readers 1 |
| terminal (`isatty`, `/dev/tty`, `termios`) | 10 | 2 | freshstart 4, chatstart 2, readers 1, adoption 1 |
| text read or written with the computer's own encoding and line ending (`read_text`, `write_text` with no `encoding`) | 312 | 95 | freshstart 65, onboarding 32, chatstart 28, management 14, kitkeeping 9, readers 8, planning 8, setupguard 8, and fifteen others |
| `open()` in text mode with no `encoding` | 34 | 15 | chatstart 8, codemap 4 |

What the table does not say, found by reading:

- **The kit does not load.** `import fcntl` is at the top of `sfk/runner.py`, `sfk/hook.py` and `codemap/store.py` with no
  fallback; `sfk/common.py` and `reporting/haltside.py` guard theirs. On Windows the first command dies with an
  ImportError (shown by `test_the_kit_loads_without_fcntl`).
- **An agent's life is a process group.** `sfk/adapters.py` starts every agent with `start_new_session=True`, stops it with
  `os.killpg(SIGTERM, then SIGKILL)` and handles `SIGINT`, `SIGTERM` and `SIGHUP`; `freshstart/timing.py` bounds a read with
  `SIGALRM` and `setitimer`; `sfk/common.run` promises that "the whole group ends however the call is left". None of
  `killpg`, `SIGKILL`, `SIGHUP`, `SIGALRM` or `setitimer` exists on Windows.
- **The guard's file reads are opened with `O_NOFOLLOW`, `O_DIRECTORY` and `dir_fd`** (`sfk/hook.py`, `chatstart/precheck.py`,
  `chatstart/handoff.py`): the reading of a file is a single operation that cannot follow a link that took its place.
  Windows has none of the three flags.
- **Every project command goes through `sh -c`, by the bare name `sh`** (`common.shell_argv`, the grade, a release step, a
  test server, set-up's proof, `hidden`, `install`, `hookprobe`), and the guard that stands in front of every agent tool
  call is itself a shell one-liner, `/bin/sh -c 'o=$("$@"); ...'` (`sfk/agents.py`, `GUARD`).
- **The git hooks the runner installs are `#!/bin/sh`** (`scripts/hooks/pre-push`); the other two start with
  `#!/usr/bin/env python3`.
- **File modes carry a security claim**: `0o700` for the runner's private folder, `0o600` for the owner's names, `0o444` for
  an approval record and the approvals store's `os.link` that "fails if the name exists" (a record is never replaced).
  Windows honours the read-only flag of `0o444` and `os.link` (on NTFS), and ignores the rest.
- **The owner's typed words** need a terminal (`common.owner_asks`, 3 core uses of `isatty`). In the default terminal of Git
  for Windows (mintty) a Python that is not a Cygwin one sees pipes and `isatty()` is false (**to prove**).
- **Text** is read and written 346 times with the computer's encoding and line ending (Windows: the ANSI code page, and
  `\n` written as `\r\n`). The kit writes records whose hashes it compares, and settings it stamps.

What is not POSIX-specific, though it looks it: the 253 lines that split or test a string with `'/'` (73 in the core) are
nearly all on **git paths**, which are `/`-separated on every system. They stay. The rule of the design is that a path from
the computer is turned into that form once, at the edge, and a path from git is never turned.

### The tests' own assumptions

749 test files. By file: 117 write or run a shell script or `sh -c` (15%), 102 build a fake program as a script
(`fake_bin`), 97 set modes, 83 name a `/tmp`, `/dev/null` or `/usr` path, 59 make symlinks, 38 depend on being root or not
(`real_owner_checks`), 26 use signals, process groups or `fork`, 22 bind a unix socket (`bind_unix`), 5 use `fcntl`.
About a third of the files touch at least one; about two thirds touch none. The CI file runs `ubuntu-latest`,
`ubuntu-22.04` (the oldest Python) and `macos-latest`, started by hand (`workflow_dispatch`) like every workflow here.

## 2. What the guard does on Windows (the decision first)

The guard judges what it is given: `hook.check` reads the tool's name, and judges `Bash` (the words of a POSIX shell),
the edit tools, the read tools, `Glob` and `Grep`. **Every other tool name falls through to `ALLOW`** (the last line of
`check`; shown on Linux today by `test_a_shell_tool_that_is_not_bash_is_not_allowed`). On Windows, Claude Code's `Bash`
tool runs through Git for Windows, and a PowerShell tool may be present as well; Codex's shell on Windows is PowerShell by
default (**to prove, in each tool's documentation and by a live probe before anything is built on it**). A call of
`Remove-Item -Recurse -Force` on a folder of the user's profile would be allowed. And the guard's path rules do not know a drive, a UNC name or a
backslash: a path on a drive, such as one in the Windows folder, is, to it, a relative file name in the worktree, and `.factory\state\x` is a plain name
and not the guarded folder (shown by two more tests).

**The decision.** The guard does not judge PowerShell or `cmd`, and this design does not write a reader of them: their
quoting, aliases, `Invoke-Expression`, encoded commands and `&` call forms are a larger task than the rules for POSIX
words, and a reader that is nearly right is the thing the kit must never offer. Therefore:

1. **On native Windows, in 0.9.2, the kit starts no agent, in practice mode or any other.** The sentence, said by
   every command that would have started one: "The kit starts no agent on Windows itself yet: its guard cannot judge
   PowerShell or cmd, and an agent that nothing guards is not what this kit is for. Everything that only reads, and
   set-up, work here; to run agents, run the kit inside WSL." It comes from `hostos.refusal.agents_refused()`, which
   asks the one seam, `hostos.host.is_windows()`, and answers '' on every other host. The seam is the only place that
   tests the host, so every test forces it there (`windows()` in the test file patches that one function).
2. **Where the refusal sits, function by function** (the review found there is no `adapters.born`; `born` is a local
   name inside `adapters.spawn`):
   - `sandbox.require(cfg, contained)` (`sandbox.py:120`): its **first statement** is
     `if why := agents_refused(): raise FactoryError(why)`, **before** its early return at 122 for practice mode and for
     "this computer", which is exactly where a native Windows run would go. It is called by `Adapter.start`
     (`adapters.py:298`), and so by `Adapter.run` (360) and by `agents.launch` (`agents.py:548-579`, through `rt.run`); and
     by `relay.launcher` (`relay.py:716-741`, `sandbox.require` at 719), which the analysis run also uses
     (`analysis/model.py:49`).
   - `sandbox.require_command(cfg, cmd)` (135) raises the same refusal first: the model-backed monitor
     (`monitoring/monitor.py:121`) and the classifier (`monitoring/review.py:96`) start through it.
   - `adapters.spawn(cmd, record=True)` (52): **belt and braces**, its first statement refuses when `record` is true. Note
     that `servers.start_one` (`servers.py:168`) also calls `spawn` with the default `record=True`: on Windows a test
     server is refused by the same sentence. That is right for slice A (the gate that starts servers needs an agent's
     work to grade) and is stated in the page; the build may give `spawn` an explicit `agent=` argument instead.
   - The probes that are not agents ask first and send nothing: `freshstart/account.py:148-153` (`signed_in`) says
     "not tested here: the kit starts no agent on Windows" and returns, on the pattern of its existing real-mode lines
     148-150; `modelchoice/probe.py:91` does the same and writes no file. So set-up and doctor work on Windows.
   - `factory run` and `factory machine` say the sentence **first**, before the settings check ("No set-up has finished
     here") and before they start (`commandline/dispatch.py:134`, beside `runner.ci_refused()`): a command that can only
     refuse says so first and does not sit in a loop doing nothing. Tested with `run --once` and `machine --once`.
   - A **census test** (`EveryModelToolCallSiteIsReviewed`) passes now and fails the day a new place starts a model
     tool or a recorded process (`rt.run`, `rt.start`, `spawn`, `run_tracked` with `record=True`) outside the six files
     the review names; whoever adds one adds its refusal and names it in the test.
   Test, through the seam, for each of those starts: the sentence is raised, `subprocess.Popen` is patched to fail the
   test if anything starts, and `adapters.LIVE` is unchanged.
3. **On every system, a tool whose name is a shell and is not `Bash` is blocked**, by a name **pattern**, not a
   substring: `(^|__)(powershell|pwsh|cmd|shell|terminal|exec|run_command)$`, compared case-folded. Controls that stay
   allowed on Linux (tested): `KillShell`, `BashOutput`, `Task`, `TodoWrite`, `Skill`, `WebFetch`, and a normal
   `mcp__github__list_issues`. **`WebFetch` is not changed in 0.9.2** (security after function); it goes in
   KNOWN-ISSUES as **KI-81**: "a tool the guard does not list, such as WebFetch, is not judged; shell-like tool names, by
   this pattern, are blocked from 0.9.2". About 8 lines in `hook.check`, a small change of its own that can land first.
4. **On a Windows host only**, a tool path with a backslash, a drive (`X:`) or a UNC prefix is blocked as "outside the
   worktree" and never reinterpreted ("refuse, do not translate"). On Linux a backslash is an ordinary letter, and a
   file literally named `a\b.txt` is unchanged (a control, tested); the rule goes through the seam and is tested there.
   About 6 lines in `check_write` and `check_read`.
5. **Later, not 0.9.2 (slice B):** agents on Windows only when the tool is started with its PowerShell tool disabled by
   its own flag, the kit's hook answers a live probe that proves it (the pattern of `freshstart/hookprobe.py`), and `Bash`
   is Git Bash; a PowerShell call is blocked by name, always.

What can run natively without an agent: install, set-up (it writes files, settings and the hooks, and starts no agent),
`doctor`, `status`, `fresh --look`, `comeback`, `scan`, `map`, `publish-check`, the page. That is slice A.

## 3. The design, area by area

One place for what differs: a new package **`scripts/hostos/`** (not `platform`, which is a standard module). The core and
the packages call into it; nothing else tests `sys.platform` or imports `fcntl`, `msvcrt`, `signal` for process control or
`ctypes`. It is outside the core because it states a fact about the computer and decides nothing; what refuses stays core.
A package needs a ceiling decision (rule 5 of CONTRIBUTING; the maintainers write it, not the builder).

| module | what it holds | estimate |
| --- | --- | --- |
| `hostos/locks.py` | `lock(file, wait)` and `unlock`: `fcntl.flock` on POSIX, `msvcrt.locking` (one byte at a fixed offset) on Windows; no top-level `import fcntl` anywhere else | 35 |
| `hostos/procs.py` | `start(cmd, ...)`, `stop(handle, grace)`, `alive(pid)`, `on_stop(handler)` | 90 |
| `hostos/safeopen.py` | `read_regular(path, under)`: POSIX keeps `O_NOFOLLOW`/`dir_fd`; Windows opens, then checks the reparse flag and that `os.fstat` of the open file is the file `os.lstat` named | 50 |
| `hostos/shell.py` | `argv(cmd)`: where the shell is; on Windows Git for Windows' `sh.exe`, found from `git --exec-path`; one sentence if it is not there | 45 |
| `hostos/textio.py` | `read_text(path)` and `write_text(path, text)`: UTF-8, `\n` always, through `open(..., newline='\n')` | 30 |
| `hostos/paths.py` | `to_git(path)`; the refusal of a drive, a UNC name, a backslash, a reserved device name (`CON`, `NUL`, `COM1`), `::$DATA`, a short `~1` name, a trailing dot or space | 40 |
| `hostos/refusal.py` | the sentence of 2.1 and `agents_refused()` | 40 |

**Loading.** `locks.lock` replaces the five `fcntl` uses in the core and three in codemap and reporting. The lock of
`runner.py` ("one runner at a time") and of `hook.py` and `common.py` (the git lock) become calls. Behaviour on Windows:
`msvcrt.locking` is mandatory, not advisory, and a locked file cannot be replaced or deleted by another process; the
lock files are read by nobody else, so this is a difference and not a fault (**to prove**).

**Processes (the largest piece).** `start` is `Popen` with `start_new_session=True` on POSIX (as now), and on Windows
`creationflags=CREATE_NEW_PROCESS_GROUP` plus assignment to a **Job Object** created with
`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, through `ctypes` (standard library): the whole tree ends when the job closes, so
"the project's test process never outlives the kit" holds when the kit is killed, not only when it stops cleanly.
`stop` is `CTRL_BREAK_EVENT` then `TerminateJobObject` after the grace. `alive(pid)` is `OpenProcess` plus
`GetExitCodeProcess` (a `kill -0` is not available). `on_stop` installs `SIGINT` and `SIGBREAK`; there is no `SIGHUP` on
Windows (closing the console is `CTRL_CLOSE_EVENT`, handled with `SetConsoleCtrlHandler`). `freshstart/timing.py` does not
use `SIGALRM` there: it checks a deadline between its git reads (the bound it keeps is the same). The runner's
"leftovers" check uses `ps -o lstart=` (macOS) and `os.kill(pid, 0)`: `procs.alive` and the Job Object replace both.

**Files.** Modes: `os.chmod` changes only the read-only flag on Windows. The kit says plainly, in the page, that the
folders it makes private (`0o700`, `0o600`) rely on the account's own folder permissions on Windows, and does not claim
more; `hostos` offers `private_dir(path)` that on Windows checks that the folder lies under the user's profile. The
approvals store keeps its rule that a record is never replaced: `os.link` works on NTFS and fails when the name exists;
on a file system that does not support hard links the store refuses to start (a plain sentence). `os.replace` fails when
the target is open elsewhere (an antivirus scan, an indexer): the atomic write retries, 5 times over about a second, and
then fails closed. Long paths: the kit's own git runs with `core.longpaths=true`, and the sentence of the guide asks for
`LongPathsEnabled` (a worktree under `.factory/work/N/` with `node_modules` crosses 260 characters). The kit creates no
symlink itself (to prove by a search: 122 lines are about links, nearly all of them reading or refusing one).

**Shell.** `shell_argv` returns `hostos.shell.argv(cmd)`: the same `-c` word and the same quoting through `shlex.join`
(Git for Windows' `sh.exe` is a POSIX shell, so a project's `&&` and pipes mean what they mean on Linux), by an absolute
path found once (`git --exec-path` gives `<Git>/mingw64/libexec/git-core`; `<Git>/usr/bin/sh.exe` is two folders up).
`test_the_shell_is_a_path_that_exists_whatever_the_search_path` holds the first half on Linux. A project whose checks are
written for `cmd` or PowerShell wraps them in a script; `npm` runs its own scripts through `cmd` and needs nothing.
**The guard's launcher stops being a shell**: `hook_settings` writes `"<sys.executable>" -I "<guarded.py>"`, and
`guarded.py` (a new 25-line file beside `pretool`) holds the "any error is exit 2" rule that `GUARD` holds in shell today;
one code path on every system, and no `$(...)` for a Windows tool's shell to misread. `scripts/hooks/pre-push` stays `sh`
(Git for Windows runs hooks with its own `sh`) and a `.gitattributes` line pins `scripts/hooks/*` to LF: a `\r` after
`#!/bin/sh` is a program not found. `python3` as a name (11 core uses) becomes `sys.executable`.

**Text and line endings.** The 312 + 34 calls move to `hostos.textio` or gain `encoding='utf-8'` and, where the file is
written, `newline='\n'` (`Path.write_text` has no `newline` before Python 3.10, and 3.9 is the oldest supported, so a
write goes through `open`). A one-time codemod (a `kitkeeping` tool, not part of the kit's run) does the edit; it is
mechanical and nearly line-for-line, so the line count of the core does not move much. `test_the_core_names_the_encoding_of_every_text_it_reads_and_writes`
is the gate (95 today; the number must reach 0 in the core and stay there). Hashes: what the kit writes is bytes with
`\n`, the same on every system; what it reads from a project goes through git (`git show` gives the stored blob) or is read
in text mode (universal newlines), so a checkout with `core.autocrlf=true` does not change a digest (**to prove, by a CI
test that sets up a project with CRLF files and compares the digests with the Linux ones**). Case-insensitive file
systems: the kit already folds case for macOS (`casefold` in 19 core lines); Windows adds drive-letter case and `~1` names,
refused in `paths`.

**Paths.** `hostos.paths.to_git(Path)` is `as_posix()` for a relative path, once, where a path from the computer enters a
rule (the guard's `check_read` and `check_write`, the scan of a project's files by `git ls-files` needs none). The 25
`/tmp`, `/private/tmp`, `/var/tmp` literals (freshstart 25, core 15) go through `tempfile.gettempdir()`; the 62 `HOME`,
`XDG_*`, `~` uses go through one `home()`: `Path.home()` (`USERPROFILE` on Windows), the settings folder
`approvals.py:329` (`~/.config/kilburn`) becomes `%APPDATA%\kilburn` there. The runner already sets `HOME` for what it
starts; on Windows it sets `USERPROFILE` too.

**Containers.** `sandbox` runs `docker` or `podman` with `--user <uid>:<gid>`; `os.getuid` does not exist. On Windows the
runtime `none` only is offered in 0.9.2 and a configured container runtime is refused with a sentence; agents do not run
there, so the container is not needed.

**The terminal.** `owner_asks` needs a person at a terminal. In mintty `isatty()` is false for a Python that is not
Cygwin's (**to prove**); the kit then says, in one sentence, "type this in Windows Terminal, PowerShell or cmd, not in
Git Bash", and still refuses to take the owner's words from a pipe. A file or a chat never gives them.

## 4. CI: how it is proved, and how long it takes

A `windows` job in `.github/workflows/ci.yml`, started by hand like the others (`workflow_dispatch`), on `windows-latest`,
Python 3.9.6 and 3.13, with Git for Windows (already on the image; the job prints `git --exec-path` and the path of
`sh.exe`). It runs `python tests/windows.py`, which runs the files named in `tests/windows_files.txt` (a list a builder
adds a file to when the file is portable: no test is skipped by name inside a file for Windows reasons without a marker
`@posix_only` that says why, so a skip is visible and counted). The files at the start: the guard tables with
`PureWindowsPath`, `shell_argv`, `textio`, `locks`, `procs` (a tree of three `python -c` sleepers is killed when the job
object closes), `safeopen`, install and set-up in a temporary project, `fresh --look`, `doctor`, `scan`, `map`.

Time (an estimate until the first run; **to prove**): the Linux fast set is 7,000 tests in about 15 to 25 minutes on four
cores. Git and process starts on a Windows runner cost 2 to 4 times as much. The slice-A list is about 60 to 100 files and
should take 8 to 15 minutes, plus 1 to 2 for setup; extending it to everything portable (about 450 files, two thirds of
the whole) is 45 to 90 minutes per Python version, and is slice C. The job gets a 40-minute time limit while it is the
slice-A list. It is not part of `tests/push.py` (no Windows machine runs it): it is a manual gate before a release, like
the rest of `ci.yml`, and the builder of each piece names the job's run that proved it in the change note.

## 5. Acceptance tests

On Linux, now (`tests/test_w092_windows_native.py`, marked `KI-39`): the kit loads without `fcntl`; the guard blocks a
shell tool that is not `Bash`; the guard blocks a Windows absolute path, a UNC path and a backslash path into a guarded
folder; the shell is a path that exists whatever the search path; no POSIX-only call outside `hostos`; the core names the
encoding of every text it reads and writes. Controls that pass now: the kit loads here; a `git push origin main` and a
path outside the worktree are blocked; `shell_argv` wraps a command and quotes a list; a Windows path turned at the edge
(`PureWindowsPath(...).as_posix()`) is read by the rules that read git paths; a backslash in a git path is not a separator
there; the scans of the census find what the census says.

On Windows, in CI (to write with the pieces, listed here so the pieces are built to them): a lock held by one process
refuses a second; the job object ends a tree of three when the parent is killed; a text written is bytes with `\n` and
read back whole with a non-ASCII letter; `shell.argv` finds Git's `sh.exe` with `sh` off the search path and says one
sentence when it is not there; a hook command runs through `guarded.py` and a crash in the rule is exit 2; `fresh --look`
on a project cloned with `core.autocrlf=true` gives the same digests as on Linux; practice mode starts no agent and says
the sentence of 2.1; install writes the skills where the tool looks (`%USERPROFILE%`); an approval record is never
replaced (`os.link` twice).

## 6. The search for the same fault elsewhere (the sibling search)

- *An unknown tool name is allowed* (`hook.check` ends in `ALLOW`): the same on Linux for any tool the guard does not
  list (`WebFetch`, a notebook tool, a tool named for another shell). Query: the names Claude Code and Codex offer, against
  `EDIT_TOOLS`, `READ_TOOLS` and `Bash`. Found: every other name is allowed. Fix in 2.3 for the shell-like ones; a table of
  the rest, named and judged one by one, is a separate task (it is not Windows).
- *macOS-only calls*, the same class as Windows-only: `ps -o lstart=` (`sfk/leftovers.py:32`), the `/private/tmp` list
  (`freshstart/gitshared.py`), `reporting/gitfolder.py`'s `SYSTEM` folders. Each is behind `hostos` after the change.
- *A sentinel path that is not a path*: `Path('/nowhere')` in the deploy scan (`freshstart/signscan.py`, `deploysigns.py`);
  on Windows `Path('/nowhere').resolve()` is a path on the current drive, harmless, noted.
- *The settings and records place*: `approvals.py:329` and `freshstart/githooks.py:44`, `older.py:255` read `XDG_CONFIG_HOME`
  or `~/.config`; git for Windows reads `~/.gitconfig` and `%XDG_CONFIG_HOME%`; the kit's own reading of the user's git
  config (to find `core.hooksPath`) needs the Windows places too.
- *Python's own default encoding in the kit's tools*: `scripts/kitkeeping`, `scripts/maintainers` and the tests read and
  write text the same way (kitkeeping 9, maintainers 4): they are not part of a project's run, but a maintainer on Windows
  runs them; the codemod covers them.
- *Tests that stand in for POSIX* (`fake_bin` writes `#!/bin/sh`): on Windows the helper writes a `name` for Git's `sh` and
  a `name.cmd` that calls it; the 102 files that use it then run (**to prove**).

## 7. What stays not covered

macOS and Linux behave as before; Windows containers, and `docker` on Windows; agents on Windows (slice B); PowerShell and
`cmd` as shells for a project's own commands (they are wrapped by the owner's scripts); network drives, OneDrive-synced
folders (files that are placeholders), and antivirus that holds a file open (the atomic write retries and then fails
closed, no more); file systems with no hard links; Python older than 3.9; a Windows without Git for Windows (the kit
says so and stops; it does not install it).

## 8. Size, files and the phases

Lines (estimates; the core ceiling is 30,000, the core holds 25,288): a new package `hostos` of about 330 lines; core edits
of about +105 net (the eight places of 3, the guard's 14 lines of 2.3 and 2.4, the refusal calls of 2.2), most of the other edits
being a call that replaces a call; package edits about +60 net; `guarded.py` 25; the codemod 60 in `kitkeeping`; the
tests about +900 (a Windows list and runner, the shell fixture helper, the Windows-only tests of 5). The change is
**about 550 lines of product** and **about 900 of tests**, and touches about 45 files by hand, of which 12 are the core,
and about 96 more through the codemod of the text calls (see 10: run last, never carried as text).

Files that other tracks of 0.9.2 also touch (named for the merge): `sfk/runner.py` (tracks A, B and C: mine is its
`import fcntl` and the lock call), `sfk/agents.py` (track C: mine is `hook_settings` and the refusal at the start of an
agent), `sfk/mergejob.py` (A, B, C: mine is only `shell_argv`'s call), `sfk/common.py` and `sfk/adapters.py` (no other
track). `sfk/hook.py`, `freshstart/*` and `chatstart/*` are touched only by this track in 0.9.2 except as the other
builders' fixes land there today.

**Can it be solid inside 0.9.2?** Not all of it. The parts are three slices:

- **Slice A, can ship in 0.9.2 if the first Windows CI runs go well**: the kit loads, installs and sets up natively; the
  read-only commands run; agents refuse with the sentence and the page says so; the guard's name pattern of 2.3 on every system and the
  Windows-host path rule of 2.4; text is UTF-8 with `\n`; a Windows CI job runs the portable list. About three build rounds,
  and then as many rounds as the first CI runs find: nobody here has a Windows machine, so expect each CI cycle to find
  faults we could not see.
- **Slice B, not in 0.9.2**: agents on Windows, with the tool's own flag removing its PowerShell tool and a live probe of
  the guard. It needs facts about the two tools that only a Windows machine and their documents can give, and a safety
  review of the file guard without `O_NOFOLLOW`.
- **Slice C, later**: every portable test in the Windows run; the codemod finished across the tests.

## 9. The three biggest risks

1. **Nothing here can run Windows.** Every claim about what Windows does is from documentation; the first CI run is the
   real census and will find faults the design could not. The job exists to find them, and a build is not done until the
   job has run green on a named run.
2. **The safety claim.** Without `O_NOFOLLOW`, with PowerShell and `cmd` unjudged, with junctions, `~1` names, alternate
   data streams, reserved names and case-insensitive drives, the guard's file and command rules cannot be proved to
   hold on Windows, and "the kit runs on Windows" can be read as "agents are guarded on Windows". The design answers by
   starting no agent there, saying so in every command that would, and holding it with a test; the risk is the day
   someone lifts the refusal for convenience.
3. **Process trees and file semantics.** A job object that does not close, a locked file that cannot be replaced, an
   antivirus scan that holds a record open, a path past 260 characters, a console that is not a terminal (mintty): each is
   a flake or a lost write in the files the kit trusts most (the approvals, the halt marker, the settings stamp), and they
   show only under load.

## 10. The review's decisions, and the order of work

The review of this design (at `ef609058`) found three points on the claim that no agent ever runs unguarded on Windows
(the tests of each start path through the seam, the real place of the refusal, the probes that are not agents) and
changed the scope of two guard findings; all five are applied in 2.1 to 2.4 and in `tests/test_w092_windows_native.py`.
Kept from it:

- **Order** of the build, each upload reviewed: (1) the shell-like tool name pattern of 2.3 and KI-81, a small change of
  its own, that can land first and alone; (2) the `hostos` scaffold, with the seam `hostos.host.is_windows()` and the
  refusal of 2.2, with the tests of `NoAgentStartsOnWindows` turned from marked to passing; (3) the load (`locks`,
  `procs`), the shell (`shell`, `guarded.py`), `safeopen`, `textio` and `paths`; (4) the Windows-host path rule of 2.4;
  (5) the Windows CI job and the page that says what runs where; (6) **the codemod, last**: it is regenerated at merge
  time from the tree as it then is, and is never carried as text across other tracks' changes (it touches about 96
  files). The reviewer's letters: **D** is the set-up and large-projects track (`freshstart`, `onboarding`, `chatstart`) and **H**
  is the guard-hardening track (`hook.py` `check_write`, `CLOSED_DIRS`, `agents.safety_env`): their uploads to those files
  land first, then the guard fixes of (1) and (4), then the codemod, last.
- **`guarded.py` is tested**: a crash in the rule is exit 2, the `FACTORY_*` variables reach it, a `sys.executable` with
  a space is quoted in the hook's command, and it finds `sfk` by its own path under `-I` (no `PYTHONPATH`).
- **A release needs a named green Windows run**: `docs/PUBLISHING.md` says so, and the change note of each piece names
  the run that proved it.
- **The mintty sentence comes from `hostos`** (not from the command that needed a terminal), and a test holds it: where
  `isatty()` is false for the owner's terminal on a Windows host, the sentence names Windows Terminal, PowerShell and
  cmd, and the owner's words are still never taken from a pipe.
