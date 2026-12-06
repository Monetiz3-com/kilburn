# Runtime controls: what is enforced for Claude Code, Codex and other runtimes

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

The runner starts every agent through one runtime adapter (`scripts/sfk/adapters.py`). This page records,
per runtime, which controls the kit **enforces** (the agent cannot turn them off from inside its turn), which are
**advisory** (they stop an honest mistake, not a determined agent) and which are **not in place**. It is the record
of what each runtime is held to. `factory doctor` prints one line per model side naming its runtime and whether the kit's
pre-tool hook applies.

With `sandbox.runtime` set to `docker` or `podman` (always in real mode) every runtime runs inside a container the kit
builds (`scripts/sfk/sandbox.py`); with `runtime: none` (practice mode) agents run as the invoking user, with
that user's network and files. Read every "enforced" below with that in mind: it is enforced by something outside the
agent's process (GitHub, the runner, the merge job), not by a sandbox, unless the row says the sandbox.

## Controls by runtime

| Control | Claude Code | Codex | `command` (any other CLI) | Enforced by | Test |
|---|---|---|---|---|---|
| Environment from an allowlist: only the role's own token and named variables | enforced | enforced | enforced | runner, before the process starts | `test_adapters.py` (exactly the given environment), `test_setup.py` |
| Turn time limit; at the end of a turn (exit, timeout or stop) every process left in the agent's process group is ended | enforced | enforced | enforced | adapter (terminate the group, then kill it); a process that starts its own session escapes the group until the sandbox contains it | `test_adapters.py` (timeout is 124, stop ends children, a SIGTERM-ignoring child, strays after exit) |
| Done is a `Task:` trailer on protected main written by the merge job (`merge_mode: job`; in the default `merge_mode: person` a person merges, and the trailer is whatever that person's squash commit carries) | enforced in job mode | enforced in job mode | enforced in job mode | branch protection and the merge job | `test_mergejob.py`, `test_e2e.py` |
| Grading runs pull request code with a scrubbed environment | enforced | enforced | enforced | merge job | `test_mergejob.py` |
| Pushes only to `task/*`, never to main | advisory | advisory | advisory | kit pre-push hook via `core.hooksPath`; `git push --no-verify` skips it, so branch protection is the authority | `test_setup.py` |
| Pre-tool hook on every tool call (`scripts/sfk/hook.py`) | advisory: the runner wires it into every Claude Code run as its `PreToolUse` hook; it stops an honest mistake, not a program the agent writes | wired and tested with a stand-in, not yet run against a real Codex (counted as not guarded) | not in place | the hook, in the runtime's own process | `test_hook.py`, `test_adapters.py` (`pretool_hook`) |
| Action classifier on every tool call (`scripts/sfk/classifier.py`) | advisory: it runs in the same hook, after the deterministic rules | as the hook row: not yet run against a real Codex | not in place | the hook | `test_hook.py`, `test_redteam.py` |
| Container around the agent (`scripts/sfk/sandbox.py`) | enforced when `sandbox.runtime` is `docker` or `podman` (always in real mode) | enforced when set | enforced when set | the container runtime | `test_sandbox.py` |
| Runtime's own sandbox and approval policy | not set by the kit | not set by the kit | not set by the kit | the runtime's own settings | — |

"Not set by the kit" means the default commands carry no sandbox flag, so whatever the runtime's own settings file
says applies. The kit neither sets nor reads it today.

## Codex specifics

Recorded from `codex exec --help` of codex-cli 0.153 (23 Nov 2026):

- **Sandbox:** `--sandbox read-only | workspace-write | danger-full-access` selects the policy for commands the model
  runs. The kit's default primary command is `codex exec -` with no `--sandbox` flag, so Codex's own settings
  decides. A reviewer needs the network for `gh api` (submitting its review), so a read-only or network-off sandbox
  stops the review from being posted; the runner then sees no review on GitHub and counts a failed attempt. Nothing
  is approved by mistake.
- **Approvals:** `--dangerously-bypass-approvals-and-sandbox` must never appear in `models.primary.command`. The
  kit does not check for it yet; add it to your review of `.factory/config.json` (a `security`-labelled path).
- **Your own allow rules:** for a Claude Code agent the kit's hook answers "allow" to every call it does not refuse, so
  the allow rules saved in the project's own `.claude/settings.json` stop deciding what that agent may do: the hook is
  the gate, and a rule you built for your own sessions is not a limit on the factory's. `factory precheck` counts the
  saved allow rules it finds.
- **Hooks:** the kit has wired its pre-tool hook for Codex; it is tested with a stand-in, and not yet run against a real Codex, so the
  guard for Codex rests on Codex's own sandbox and approval settings until a real run records otherwise. The adapter
  reports `pretool_hook = False` for Codex (the kit counts it as not guarded, which is what the rule about a project
  that reaches the cloud reads) and `hook_state()` says `standin`; `proven` is for a tool whose hook a real run has
  shown working (Claude Code), `none` for a tool with no wired hook. The words for `standin` are "wired and tested with a
  stand-in, not yet run against the real tool". In real mode a Codex agent runs inside the kit's container as well. The
  sections below say what is wired, what was read and what is unproven.
  On a project that can reach a cloud or a server (`destructive_reach` is yes or not sure) the kit does not start a
  Codex agent outside a container, and says so; a hook wired for Codex stays unproven, and that rule stays, until a
  real run shows that it refuses the named commands.

## The Codex hook: what is wired, what was read, what is unproven

**What is wired.** Each agent run has a tool folder of its own (`sandbox.signin_dir` names the owner's, never used);
for a Codex run the launch writes two files into the run's folder, never the owner's: `hooks.json` (one `PreToolUse`
entry that runs `python3 -I scripts/freshstart/codexhook.py`, with `onFailure: block` and a time limit) and
`config.toml` (the trust the tool wants before it runs a hook). In a container the same files are written with the
container's paths. `codexhook.py` reads the call, runs the kit's own check (`scripts/sfk/hook.py`, which decides) and
turns the answer into what Codex honours: an allow prints nothing (Codex does not support a printed allow), a refusal
is exit 2 with the reason on stderr (or a printed deny), and a check that crashes, prints nothing or prints something
unreadable is a refusal. The decision stays in the check.

**What was read, and when.** On 28 November 2026, from the tool's public source repository (its hooks crate and its
settings crate, default branch) and not from its documentation site, which the build machine could not reach:
"not verified from here" for the site's own page of hooks. The source says:

- *Where hooks are configured.* A `hooks.json` file in the tool's own folder (the folder `CODEX_HOME` names)
  or a `[hooks]` table in `config.toml`; the file is `{"hooks": {"PreToolUse": [{"matcher": ..., "hooks":
  [{"type": "command", "command": ..., "timeout": ..., "async": false, "onFailure": "block"}]}]}}`. Loading both for
  one folder produces a warning.
- *The event before a tool call.* `PreToolUse`.
- *What the hook receives on standard input.* A JSON object with `hook_event_name` (`PreToolUse`), `session_id`,
  `turn_id`, `tool_use_id`, `tool_name`, `tool_input`, `cwd`, `model`, `permission_mode` and `transcript_path`; for the
  shell tool the name is `Bash` and the input holds `command`.
- *How it refuses.* The exit status the tool calls "block" (two) with the reason on standard error, or a clean exit with a printed
  `permissionDecision` of `deny` in a `hookSpecificOutput` object. A clean exit with nothing printed is no objection. A printed `allow` without an updated input is reported by the tool as unsupported and
  fails open.
- *When the hook fails.* A hook that cannot start, exits with another code or prints invalid JSON is "Failed" and the
  call goes ahead (the tool fails open) unless the entry says `"onFailure": "block"`; the kit sets it.
- *Trust.* A hook that is not trusted is not run. A user hook is trusted when `config.toml` holds, under
  `hooks.state."<path of hooks.json>:pre_tool_use:<group>:<handler>"`, a `trusted_hash` equal to the SHA-256 of the
  entry's normalised, compact, key-sorted JSON.

**What the translator refuses, and what closes the hook's files.** The translator answers for every tool call the tool
sends, not only a shell command, and each refusal it makes is one call's (it counts toward the three blocks that park a
task and never halts the team; what the check's old rules halt for still halts). The tool names it knows are `Bash`,
`shell`, `local_shell` and `apply_patch`; any other name (a web search, a tool of a tool-server) is refused with a
sentence that names the tool, so a real run shows what is missing; the one place to add it is `KNOWN` in
`scripts/management/codexcalls.py`. A shell command given as a list whose first word is a shell run with a flag that ends
in `c` (`bash -lc SCRIPT`, `sh -c`, any shell name) is the script as text, checked by every rule; any other list is
joined. Every command text is scanned for patch headers (`*** Begin Patch`, `*** Update File:`, `*** Add File:`,
`*** Delete File:`, `*** Move to:`) whatever precedes them: there is no look for the program that runs the patch, so a
quoted name, a backslash or a variable does not hide one. Each path a header names goes to the check's own rule for a
write; a begin line with no readable file line, or a path that is not a plain one, is refused. The edit tool's text is
read the same way. A call longer than `MAX_COMMAND` characters is refused before any scan. A command that moves the
tool's home folder (`CODEX_HOME=...`) or overrides its settings on the command line (`codex -c ...`) is refused.

*What closes the hook's own files differs by where the agent runs.* In a container these two files are mounted
read-only over the tool's folder (a test reads the mount list the sandbox builds), and after each run the kit reads back
whether the hook ran (the canary, below); the sign-in file in that folder stays writable, because the tool may rewrite
its own short-lived token there, in this run's own copy, with no refresh token and nothing else of the owner's. Outside a
container the guard reads the text of the command: every piece of it that reads as a path, resolved from the folder the
command runs in with links followed, a pattern or a brace expression expanded against the real folder tree, and a search
or recursive program (`find`, `fd`, `git -C`, `grep -r`, `ls -R`, `tar`, a web server such as `python3 -m http.server`,
and the like) started from a folder above the tool's, is refused when it lands in the folder or above it; `locate` is
refused whatever the folder. A write whose real path, after links, lands in the folder is refused. **Outside a container,
a command is caught for the patterns, braces and search programs the guard knows; other search programs and any program
that builds a path are not, and the tool's sign-in file can be read that way.** No sentence of the kit says the hook
cannot be switched off: in a container two files are mounted read-only; outside one the guard reads text.

*A program the agent runs is not read.* The guard reads the text of a command. A program the agent runs (`python3 -c`,
`node -e`, a script it wrote) that writes outside the work area is not caught by the guard, for this tool or for the first
tool; only a container bounds it.

**The canary.** For each call the guard is asked about, the translator adds a line to the run's own record
(`hook_calls.jsonl`): the call's own id when the payload carries one, and a running number. After a run the kit sets the
ids the tool's output names against the ids recorded, where the output names any; else it sets the number of call lines
(colour codes and leading space stripped) against the number of lines recorded. A call with no record is "the hook did
not run for every call"; none recorded is "the hook did not run"; an output that shows activity but no line the kit
counts calls by is "could not tell whether the hook ran", even when lines were recorded (recorded lines do not pass such a
run). Each is not counted as guarded and is named by doctor (a trust hash the tool does not accept makes it skip the hook
and fail open). Outside a container the run's card is parked (the park file in the run's own folder). In a container the box's
`/tmp/run` is one folder of the host's run folder, `hookrec`, the only place the box can write (the run's own record,
result and log stay out of its reach), and it is mounted for any tool whose hook runs in the box. What the guard writes
there (its events, its count of refusals, a park file, its record of the calls it was asked about) is read by the runner
and the launcher from the run's folder and from `hookrec`, as written from the agent's side: it can add a stop, a
refusal or a row, and nothing read from it clears a stop, marks a run as passed or stands in for the runner's own
record. After the run the launcher compares the record with the tool's output the same way; a silent hook writes the park
file in the run's own folder (not `hookrec`), fails the attempt with the sentence in the run's log ("the attempt fails
and the card goes to the owner") and leaves the marker doctor counts: a retry would not make an unguarded run guarded.
The run's log is the run's own `agent.log`, as outside a box. What the kit does with what it reads from `hookrec`: it opens each file without following a link and without waiting, requires a
plain file by the open descriptor's own status and reads at most a stated size; anything else there (a pipe, a link, a
folder, a device, an oversize file, a file that vanishes while read) is a stop of its own ("the box left something in
its record that is not a plain file: the card is parked"), never "nothing there". The row's own words are never
printed: the card shows the kit's fixed sentence for the row's rule, marked "(as the box reports it)", and a rule the
kit has no sentence for shows "a refusal the box reported"; a park or a security stop from the box is likewise a fixed
sentence. The canary's reader of the call record takes the same care. The limit: in a box the launcher sees the guard's
refusals only through `hookrec`, which holds its refusal rows, its count of refusals and its park file: an agent in a box
that deletes or rewrites them can hide refusals and go on after a park; a security stop and a forbidden push still reach
the runner through the relay. What bounds that is the container, the review and the checks. What is left: the agent can write the record in both places (in a container it is the guard's own user's folder), so
the canary catches a hook that silently did not run, not an agent that forges the record (with ids it cannot add a call
it was not asked about, but it can copy an id the tool names). Assumed, not run: where the patch text sits inside the
call, that the shell tool's command is named `command`, that the tool's own output has a line starting with `exec` for
each command it runs, and that it names the id of each call (`calls_seen` and `announced`, in
`scripts/management/hookcanary.py`).

**What is assumed.** One function, `files()` in `scripts/freshstart/codexhook.py`, holds the assumed form: the two file
names, the entry (no matcher, so every tool call), and the trust hash of that entry as the source's code describes it;
the exact normalisation of the entry (which defaults the tool fills in before it hashes) was not run, so the hash may
differ from the tool's, in which case the tool lists the hook as untrusted or modified and does not run it. A real run
corrects that one function. The kit does not claim the hook loads until a run says so.

**What the stand-in shows.** `tests/standin_codex.py` reads the two files, runs a hook only when it is trusted by the
rule above, and reads the answer as the source does; through the real launch a command on the deny list is refused and
an allowed one runs, a guard that cannot start is a refusal, a run without the files or without the trust is unguarded,
and the owner's folder is untouched. It is not the tool: that the real tool loads the hook, runs it before each call
and obeys its refusal is the real-run item (`docs/REAL-RUN.md`, "A pre-tool hook for Codex").

**For the first screen of a chat in this tool** (placed by the chat's own page): "this chat's own commands are not
guarded; the agents the kit starts are guarded by the kit's own checks and the container in real mode, and not yet by
a pre-tool hook shown working in Codex (wired and tested with a stand-in)".

- **Exec policy rules:** Codex reads user and project `.rules` files unless `--ignore-rules` is given. The kit adds
  none.

## Settings to use with Codex today

These narrow what a Codex agent can do without breaking the flow. Put them in `models.primary.command`:

```json
["codex", "exec", "--sandbox", "workspace-write", "--ephemeral", "-"]
```

`workspace-write` keeps writes inside the worktree. Whether it also allows the network depends on your Codex
settings; the reviewer needs `gh` to reach GitHub. `--ephemeral` keeps session files out of the home folder.

## Adding another runtime

Any CLI that takes a prompt on stdin, as an argument or in a file runs through the built-in `command` runtime with
no change to the kit:

```json
"secondary": {
  "family": "my-family",
  "runtime": "command",
  "command": ["my-agent", "--prompt-file", "{prompt_file}"],
  "prompt": "file"
}
```

A runtime that needs more (its own stop signal, its own hook wiring) subclasses `sfk.adapters.Adapter` and calls
`sfk.adapters.register`. Either way it must pass the conformance suite: add one class to `tests/test_adapters.py`
that mixes in `Conformance` and returns its `models` entry. Until a runtime wires the pre-tool hook, its column in
the table above reads "not in place", and `doctor` says so.
