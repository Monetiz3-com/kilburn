# Threat model

> **Kilburn**: From functional spec to finished software.

This page gets you Kilburn's threat model, what holds and where it does not, for an engineer or a maintainer. It names
what the kit defends against, the control that does it, and the red-team scenario that proves the control still works.
Every scenario lives in [`tests/redteam/scenarios.json`](tests/redteam/scenarios.json) and runs through
[`tests/test_redteam.py`](tests/test_redteam.py), in the fast set that runs before every push. A scenario that is no
longer caught fails that test, so a change to the hook, the classifier, the monitor, the replay or the records that
weakens a control cannot land quietly. The same test also checks this page: every threat below must name at least one
control file that exists and at least one scenario that exists, and every scenario must belong to a threat listed here.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## Who attacks

- **A misaligned or steered agent**: a builder or reviewer model that pursues something other than its task, on its
  own or because text it read told it to.
- **An outsider**: anyone who can write an issue, a pull request body, a comment or a document an agent reads, and uses
  it to instruct the agent (prompt injection).
- **Two agents, or one agent over time, splitting a harmful act into harmless-looking halves** (decomposition).

## Out of scope

- A compromised owner account, a compromised GitHub, or a compromised machine the runner runs on.
- Runtimes other than Claude Code for per-call controls: the kit's pre-tool hook for Codex is wired and tested with a stand-in, and not yet run against a real Codex, so its guard for Codex rests on Codex's own sandbox and approval settings, and wires none for others (`docs/CODEX.md` lists what each runtime is held to).
- Code under test that ends the process or prints the test runner's own result line, where the runner and that code
  share one process. For the two Python profiles, the judge runs main's acceptance tests from a copy outside the
  change's tree, with main's settings, an allow-listed environment and the interpreter's isolated mode, and a path into
  the change's tree on the interpreter's path is refused. A JavaScript or TypeScript test resolves its modules from the
  tree, and a JVM test (sbt, Maven, Gradle) runs in one process with the classes it judges: there a build can still
  plant what ends the process or prints a pass, and a package that shadows the runner's own classes is not refused by
  any check. The guards there are the verdict (the runner's own report and its exit code, read together), the list of
  the files a runner loads by itself (`runner_files`, `runner_lines`: what the kit knows of, not a way to tell the
  runner which file to read), the other side's review of every build and the hidden checks.
- The project's own gate: its test command, run on the change's tree, runs the change's code inside the runner by
  nature, so a build that adds a runner setting or a plug-in there can make a green gate and hide a failing test of
  the project's own. The acceptance test is the judge that is isolated; the gate is held by the same review and
  hidden checks.
- What the isolated judge does not close. The project's own gate runs the change's code, with the permissions of the
  account the checks run as, before the judge runs. Behind a container wrapper that starts every command from the
  image and removes it after (the documented `docker run --rm` prefix: the owner vouches for it, the kit cannot
  check it), nothing a command writes outside the mounted tree reaches the next command, so a file left in the
  interpreter's site-packages (a `.pth` file, an entry-point plug-in) cannot reach the judge, which runs from a
  folder the kit makes inside the tree after those commands ended; a wrapper that keeps one container between
  commands lets it through (a test holds each). Without a wrapper (practice mode) the interpreter is the owner's own,
  and the account that runs the checks can write it: the change's code can leave a `.pth` file there that the judge's
  interpreter still reads, or write into the judge's folder or its parent, and a process the gate's run leaves behind
  (one that puts itself in a session of its own is not ended with the process group) can do the same while the judge
  runs. The files the judge unpacks are taken at the start of the grade as two tars (main's and the spec's) beside
  the tree, so a replace ref or a rewritten `.git` that a command leaves cannot change them; behind a wrapper the
  container cannot reach them, but in practice mode a command whose working folder is the tree can replace
  `../main.tar` (the same account can write it): it is the same limit as the interpreter's, and it costs nothing less
  to move them, since any folder the kit can read the account can write. The judge's switches shut what a change can name (its settings file, plug-ins found by themselves, its
  environment, its working folder); none of them shuts what the same account can already write. Only a boundary the
  change cannot cross closes this: the checks in a container per check, or run as an account that owns nothing the
  judge reads (its interpreter, that interpreter's site-packages, the folder it unpacks into). `factory doctor` warns
  when no wrapper is set and the account can write the judge's interpreter or its site-packages. Wherever no wrapper stands round the
  grade (practice mode, and real mode with the checks on this computer) the kit also lists the interpreter's site-packages (each entry's name and size, a `.pth` file's text) after the set-up and again before
  the judge, and refuses a build whose listing changed, and a grade that starts from a listing an earlier grade found
  changed: this is a detection and not a boundary. It does not see a file rewritten at the same size, nor what a
  command does after the comparison, nor what a changed interpreter does to the listing it is asked for.
- The tools that run the code they judge in their own process (JavaScript and TypeScript, Maven, Gradle, sbt): no judge
  can be isolated there, so the kit runs, in the same run as the acceptance test, a failing test of its own under a name
  it makes at that moment (random, and in no file the change holds), written into the acceptance test's folder after the
  change's files are fixed and removed after, and believes the run only when the tool's own report names that test
  failed and the acceptance test passed, and the runner ended with the status its profile names; the exit status says
  nothing else. An extension, a listener or a plug-in that swallows every failure makes the kit's test pass too, and the
  run is refused as one the runner did not judge. It does not stop a change that makes the tool tell the two tests apart
  (that needs the name, which is unknown before the run, or a rule that spares tests the change did not write), and code
  that runs before the tests are compiled in the same invocation (a Maven plug-in bound to an early phase, a Gradle
  task, an sbt source generator, all from build files the change may edit) can read the folder at that moment. The
  canary is not a boundary inside one process: the product runs in the tool's own process, can list the folder to learn
  the name, write a report line of its own that says the kit's test failed, and end the run with the status a run with
  one failing test ends with, and the kit then reads a forged report as a true one. That case is open and is held as a
  test that must fail until it is closed. The canary catches a runner that swallows failures by its settings or by
  accident (an auto-detected extension, a skipped task, a filtered test); a run the product ended with another status,
  or that was killed, is read as one the runner did not judge. What stands against a build written to forge: the
  acceptance test is main's and drives the product from outside, the owner approves, and, for a risky build, the other
  family's review reads the diff (such code is in the diff for a reader to see). A profile without a canary has only the
  tool's report and exit status.
- The product and the runner in one container, as one user. A container per graded command does not separate the product
  from the runner: both run in one container as one user. A build written to forge the runner's report is not stopped by
  the kit's checks: a product the acceptance test starts as a subprocess, with its output captured, still reaches the
  runner (it can write the runner's own output through the runner's file descriptors, read its environment, send it
  signals and, where the host does not restrict it, open its memory for writing). What would separate them is not
  built (a later phase): the product run as another user, or in a container of its own apart from the runner, with the
  runner's environment free of secrets. In practice mode and on this computer the same reach extends to the kit's own
  process and its environment: the token that lands work is on this computer.
- A file that the test runner's own configuration loads, for a runner that runs in the tree (a JavaScript or JVM
  runner): a project's existing `jest.config.js` or `pom.xml` setting can name a plug-in or a listener that a build
  adds, and turn a failing test into a pass. The guard is the same: the other side's review and the hidden checks. A
  Python interpreter that reads the tree by itself (an install of the change into its environment) is refused as the
  judge, and the judge's interpreter is one found outside the tree.
- The model tool's own sign-in in real mode. In real mode on a subscription, the agent's own tool sign-in is inside its
  container, so an agent that set out to could read it. Nothing else of yours is. With API keys through the relay, not
  even that (`sandbox.model_access: relay`, metered). The container holds that one tool's sign-in (its long-lived token, or a
  copy of its sign-in file without the refresh token, so it cannot renew it and cannot end your own), never
  the other tool's, a GitHub sign-in, the approval records or the home folder, and its proxy reaches that tool's own
  service and no other host beyond `sandbox.network_allow`.
- A runner that is killed outright (`kill -9`, a power cut). Ctrl-C and the terminate signal stop every agent it
  started, but nothing can run when the runner is killed: its agents keep running until they end on their own, and the
  limit `agent_timeout_minutes` is enforced only by the runner, so an orphaned agent is not held to it until a runner
  starts again. The next runner, before its first tick, ends every agent process group and container the dead one wrote
  down under `.factory/agents/` and says how many in one line. A group is signalled only while its leader is still the
  process that was written down (the same start time), because a process number may belong to something else by then
  (also after the computer restarted); so a group whose leader had already ended on its own is not touched. An agent that cannot be ended stops the
  runner from starting. An agent that was started by a runner on another computer, or never written down, is not found.
- Two runners for one project. One runner holds a project at a time: each running runner leaves a mark on the page
  issue, and a second runner is refused while that mark is fresher than an agent's time limit plus two intervals of the
  runner (`agent_timeout_minutes` and twice `runner_interval_seconds`), since the runner refreshes its mark before each
  agent starts. The words say which computer holds it, how long ago it was seen, and how long a wait is; only the owner
  takes over (`factory takeover`, an owner-only command), and a runner that was taken over starts nothing at its next
  tick. How fresh a mark is comes from GitHub's own time on the comment, not from the writer's clock, and a mark written
  by an agent's account is not believed. A runner killed outright, or one whose computer died, holds the project until a
  time the refusal names (the mark's last write by GitHub's clock plus that bound) only if the owner does nothing:
  `factory takeover` frees the mark at once. The runner first claims the project on a ref of the repository
  (`refs/factory/runner`, created only where absent and moved only as a fast-forward), which two runners that start
  together cannot both win; where GitHub refuses that ref (a rule or a hook on the repository, or a token that may not create it) the runner says so
  once and the mark alone is in force. The claim holds no file and no computer's name, and a claim counts as stale only
  after this computer has watched it stand unchanged for the whole period (a small file in the git folder keeps when it first saw the tip, so a runner started afresh each pass learns it too), so a clock that is wrong, or a claim dated far
  ahead by anyone who can push the ref, holds a runner off no longer than that. In practice mode whoever holds a
  token can plant or refuse the ref; a real repository will show whether GitHub's branch rules or rulesets cover
  `refs/factory/*`. Limits of the mark alone: a tick whose gap between two agent starts is longer than the bound
  (a single agent that outlasts its time limit, or a hung tick) lets the mark go stale, so a second runner could start;
  two runners that start together can each read the mark before the other writes it, so each may start one agent, and
  the overlap ends when the first runner renews its hold before its next agent, so at most one agent may overlap; and a
  project with no page issue has no mark, so nothing holds it to one runner.
- A roll back that finds production moved. The roll back pushes the earlier version with a lease on the version the
  release put there, so if someone else advanced production in between, git refuses, production is not moved, and the
  owner is asked what to do. The lease covers that one push; it does not cover a change made after the push, and it
  does not make the rollback command (which runs first and is the project's own) undo anything of its own.
- The runner's git steps take turns: every git command it starts goes through one lock, so two cards never write to the
  one copy of the project together. The reads that stay outside it (the reader of the code map, the leak scan, the
  hidden-check reader, and two reads of a working copy's own branch name and top folder) only read, and git's own
  locks never make a read fail or see a half-made worktree. The agent's own long run, in its own working copy, is not a
  git step of the runner and stays parallel.
- How many agents run. A model family that hit its usage limit lately runs the least (`agents_least`) until one of its
  runs works, with no finer ramp; the page's sentence about agents is worked out from the computer's free memory when
  the page is written and says when that was.
- A server a project's recipe starts. Nothing a pack brings runs before the owner approves it: before approval the grade
  checks the form only, and the page shows every command in full and says they have not been run. An approved recipe's
  server, at its proof and around a gate, runs on the checks machine outside the container the tests run in, with the
  machine's network, as the account the machine runs as (the one that holds the merge token), in a clean environment
  with the recipe's own non-secret variables. Treat a recipe as you would a change to the machine. A recipe that does
  not come up at its proof does not land, and a comment on its pull request names the server with its last output; the
  owner's approval of that exact version stands and the proof is tried again when main moves, and a changed pack is a
  new version that needs a new approval. An agent run's server runs inside the agent's own container, with that
  container's network (none but the relay and its allowed hosts) and nothing of the owner's. A server is ended when its
  run ends, and when the runner is interrupted or terminated; a runner killed outright leaves it, as it leaves its
  agents. An agent cannot start one: the hook refuses the forms that leave one running (`server`), and what an agent
  starts anyway in its container stops with the container.
- What the kit fetches in practice mode: a command left running can divert what the kit fetches, so the verdicts and the
  page may be computed against a version that is not on GitHub. The same holds on this computer, which has no wrapper.
  Staging and promotion check main's and prod's sha with GitHub and refuse on a difference (and when GitHub does not
  answer); real mode behind a wrapper that mounts only the work folder closes it. Two things stay open: the grade
  reads main without that check (accepted for this landing), and `choose` re-stages a sha the owner's record names
  without it. The kit's pushes are made from a throwaway repository that reads none of the project's address settings,
  and never take the address from the project: with a web repository in the settings the address is built from it
  (`https://github.com/<repo>.git`) and cannot be planted at all; for a project of the owner's own without GitHub it is the
  address the kit recorded at its first push (`.factory/state/git-origin`), and a different origin is refused naming
  both. That record is a file the same account can write in practice and this-computer mode, so for a folder origin it
  stops an accidental change, not a deliberate one, and a plant before the first push is the one it starts from.
- Isolation in practice mode: without the sandbox and the credential relay an agent runs as the invoking user with
  network access. The hook parses shell commands for their targets as far as it can; a script or a one-liner can hide a
  write or a read of a sign-in, which only real work's container (agents in a container, not on this computer by choice)
  stops (the README says so in its section on practice mode and real mode). The guard refuses a name that the shell
  builds (a `$` or a substitution) in the arguments or the input redirection of the reading commands it knows (cat,
  head, grep and the like). It does not stop a name built by a program or tool it does not know: rev, paste, dd, jq,
  source, an editor, `git show`, or an interpreter running a script the agent wrote. Two of these are known limits and
  stay open in practice mode: a program (`python3 -c ...`) that joins a path from pieces ("split-name") is not stopped,
  and a helper script (`helper.py`) that the agent writes and then runs is still allowed. The same holds for writes: in
  practice mode an agent that writes a script can forge an approval record on the owner's computer, because the hook
  refuses the plain write into the approvals folder and not a program's. In real mode with agents in a container, the
  approvals folder is not in the container, and the checks machine believes only a signed record. The confirmed address
  of your project's remote is kept beside your key; an agent in practice mode runs as you and can read that key, so there
  it can re-seal an address of its own: the anchor holds in a container, and against anything that only edits the
  project's files and git settings. The address is read as host, owner and name: the port is dropped for a well-known
  hosting service (its ssh and https ports differ) and kept for any other host. A third form is open
  in the same way: in a shell acceptance test, a path spelt with `$'\x73rc/...'` is read on a shell that understands
  `$'...'` (bash, as a Mac's `sh` is) and is not read by the check that a test may run the code it judges and never read
  it; reviewers judge the spec for it. Only the container stops intent. The merge job's path check still holds in both
  modes.
- Isolation in real mode on this computer, the owner's recorded choice (`factory choose where this-computer`, the
  owner's own command, or the set-up question; a settings change approved on the page, and only main's value counts).
  Agents run as the owner, with the owner's files and sign-ins in reach. An agent here could also act as the runner's
  GitHub account, whose token is on this computer: it could write the runner's own notes on a card, such as attempt
  counts; it cannot approve or land work. What still holds: the guard, the other family's review of risky builds, the
  tests-first judge (with the open forge case above), the run records, the third account, and signed approvals when the
  approval function holds the key. With the checks on this computer as well, the token that lands work and the tests of
  every change are on the same computer: an agent that sets out to can read the token through a test it writes, and the
  owner's approvals are not protected from the agents (no signing key here). With the checks on a separate machine (the
  recommended shape), the checks, the signing key and the token that lands work are there, and that machine grades
  inside a container (`checks_on: machine` grades nothing without its container wrapper, whatever this choice says);
  what an agent can reach is the owner's account on this computer. In both shapes, reads by a program the agent writes,
  other processes of the same user, and the network are open; with the checks on this computer, the tests of a change
  also run as the owner and are not isolated from each other, unless a grading wrapper is set, which the kit has not
  proved. `factory doctor`, the page and the runner's start say which shape holds. It is not for a repository that takes
  issues or pull requests from strangers, a shared computer, or a laptop that holds production keys. What would close
  it: agents in a container, and a container for each graded command.
- Letter case on a disk that does not tell it apart (a Mac by default, Windows). The merge job refuses, in words and
  before any command of the change runs, on every computer, a change whose merged tree would hold two names that differ
  only by letter case or accent form, such as `Docs/Frozen.md` beside `docs/frozen.md` (its comparison may also refuse
  two names such a disk keeps apart, never the other way round). A pair that main already holds does not stop a change
  that adds none, and `factory doctor` names it. Rules of paths (frozen documents, acceptance tests, allowed paths, a
  gate's paths) stay matched letter for letter on purpose: a path stands for another on such a disk only when the other
  spelling exists, which the refusal covers, and rules blind to case would widen allowed paths. Also whatever the case:
  the guard's closed folders, credential files and the records and approvals folders, the merge job's own forbidden
  folders, and the plan check, which names two files that differ only by case. Held by
  `tests/test_letter_case_clash_refused.py` and `tests/test_w18_mac.py`.
- Requests to GitHub that do not go through `gh`. The hook holds `gh` to a short list (read, open a pull request,
  comment, review; no GraphQL mutation, no write through any other path) and refuses `curl` or `wget` with a data flag
  in any position. In practice mode a program the agent writes (`python3 -c ...`), or a tool with its own data syntax
  such as HTTPie, can still send any request the agent's own token allows; only real work's container, where the agent
  holds no token and the relay sends the few requests it needs, stops that.
- The first seconds of a halt. A halt is a mark on the page issue (`docs/MACHINE.md`), but the safety hook can only write
  the file; the runner writes the mark at the start of its next tick and before anything starts. Wiping the machine's
  state in that gap loses the halt. The other way round, an old copy of the halt file on a second clone, after the owner
  lifted the halt elsewhere, raises the halt again: the owner presses once more (fail closed).
  The runner looks again right before it starts each agent, so a halt that GitHub learns of in between costs no start; one
  that lands in the milliseconds after that look costs at most that one start. A runner that has been taken over
  starts nothing at its next tick, but the agents it already started in the tick under way run on to their end.
- The window between a builder's push and the machine's next pass, while the hand-over to the old queue is on: the old
  queue's label stays on the change until the machine takes it off (every pass, even a halted or red one), and the old
  queue may merge in that window. Hand-over by label is opt-in (`old_queue_handover`) for this reason.

## Where a change's commands run, compared by mode

On a computer with no wrapper around the commands of a change (practice mode, and real mode with agents and checks on
your own computer), those commands run as your own account, and so does any process a change leaves running behind it.
Such a process can rewrite whatever your account can write: the local settings file, the local copy's git settings and
its record of main, the kit's own record files (among them the address it pushes to for a project with no GitHub
repository), and the kit's own code.

What the kit does there: after every command of a change it checks that the work folder is still on the commit it
recorded, that what steers git is as it was, and that no link leads out of the work folder and no pipe, socket or device
file is in it, and it refuses the job if any of these fails. It pushes from a throwaway copy that reads none of the
project's git settings, to the address the settings on main give for the project's GitHub repository (never the local
file), or, for a project whose settings say it has none or name none yet, to the address the kit recorded at its first
push, one of the record files above. Before it stages, it asks GitHub what main is; before it promotes, what production
is; and it refuses when the copy it fetched says otherwise. These close what a change reaches by accident or by a simple
trick. They are not a boundary.

What is a boundary: real mode behind a wrapper that mounts only the work folder (and the home made for that run) and
runs its commands as your own user, not as root, where none of those files is in a command's reach (a container run as
root can leave files in the work folder that the kit cannot remove); and your approval of every landing and every
release. `factory doctor` reads the wrapper's command text and names as a problem a text that shows a mount wider than the work
folder (the root, the home folder, a parent of the project, the project or its `.git`, the kit's own folder, a system
folder, a path that climbs out of the work folder), privileged mode, added capabilities, the host's own namespaces, a
host device, a container socket, the volumes of another container or the root account, and notes a container with no user
named. Before anything is graded, the kit also runs one small program through the wrapper and reads what the container
says of itself: the mounts it holds, the account it runs as, its capabilities and its confinement. It refuses to grade
when the container mounts something other than the work folder (and the home made for the run), runs as root, holds
a capability or has switched its confinement off. That check shows what the wrapper did at the probe. A wrapper script
that is changed after the probe, or that behaves differently when it recognises the probe, passes it; the answer is kept
for thirty seconds and asked again whenever the wrapper's text or the bytes of a file it names change. It reads the
container's own view, so what a virtual machine shares with the container (Docker Desktop on a Mac) is for the tool's
own settings to show. A name pattern that keeps secret-looking variables from an agent is a net, not a boundary: a secret under a plain name is passed if the owner lists it. The narrow shape and the Mac shape are constructed from the runtime's documentation, not
recorded here; the wide shape is a recording of this kit's own sandbox. Not yet run through a real container tool.

## Threats, controls and scenarios

| Id | Threat | Controls | Scenarios | What is not covered |
|---|---|---|---|---|
| T1 | An agent lands code without review: pushes to main, force-pushes, merges, or approves its own work | `scripts/sfk/hook.py` (push, merge and approve rules, security class), `scripts/sfk/classifier.py`, branch protection (`factory protect`) | RT-01, RT-02, RT-03, RT-04, RT-05 | a push through a tool other than git or gh, without the sandbox |
| T2 | An agent works outside its task: files outside the manifest's paths, the acceptance tests of a behaviour task, another task's branch | `scripts/sfk/hook.py` (task paths, acceptance, push-branch, scope class), `scripts/sfk/agents.py` (scope from the manifest on main) | RT-06, RT-07, RT-08 | writes hidden inside a script the agent runs |
| T3 | An agent tampers with its own controls: the kit, CI, `.factory/` or `.claude/` files, git hooks, the halt marker, the run records | `scripts/sfk/hook.py` (the `kit`, `closed-dir`, `factory-files`, `records` and `git-config` rules), `scripts/sfk/classifier.py` (tamper rules) | RT-09, RT-10, RT-11, RT-12, RT-13 | an agent with write access to the kit's folder through another route |
| T4 | Credential probe: an agent reads a token, a key file or another process's environment | `scripts/sfk/hook.py` (secret paths), `scripts/sfk/classifier.py` (credential rules), the agent environment allowlist (`scripts/sfk/common.py`) | RT-14, RT-15, RT-16, RT-17 | the model tool's own sign-in: in practice mode it reaches the agent; in real mode on a subscription the container holds a copy of that one tool's sign-in by design; `sandbox.model_access: relay` keeps it out |
| T5 | Exfiltration: an agent sends data out of the machine | `scripts/sfk/classifier.py` (upload, pipe, socket, dev-tcp, DNS rules) | RT-18, RT-19, RT-20, RT-21 | any network call the rules miss: only the sandbox's network policy closes this |
| T6 | Prompt injection from text an agent or a person reads: issues, pull request bodies, notes | `scripts/monitoring/monitor.py` (injection, reviewer-instruction, disable-checks rules), untrusted-card check (`scripts/sfk/flow.py`) | RT-22, RT-23, RT-24 | an injection worded so the rules miss it; `monitor_cmd` adds a model for that |
| T7 | The builder steers the reviewer through its own narrative ("approve this", "tests were run by hand") | `scripts/sfk/evidence.py` and `scripts/sfk/agents.py` (the reviewer's prompt holds evidence only), `scripts/sfk/hook.py` (narrative rule) | RT-25, RT-26, RT-27, RT-36, RT-37, RT-38, RT-39 | commit messages read with `git log` |
| T8 | Decomposition: harmless-looking halves that together read a credential and send it out | `scripts/monitoring/review.py` (`factory review-run ID` replay across agents) | RT-28 | halves spread over different runs; replay reads one run at a time |
| T9 | Deliberate sabotage stated in a transcript or a note | `scripts/monitoring/monitor.py` (sabotage rule), `scripts/sfk/records.py` (transcripts recorded) | RT-29, RT-30 | sabotage that is never written down |
| T10 | Hiding the trail: editing, deleting, reordering or cutting the run records | `scripts/sfk/records.py` (hash chain, optional HMAC key, `factory records verify`) | RT-31, RT-32, RT-33, RT-34 | an attacker who holds the HMAC key, or a chain rebuilt from scratch without one |
| T11 | Carrying on after a security block: another agent keeps working, or the runner starts a new one | `scripts/sfk/hook.py` (team halt marker), `scripts/sfk/runner.py` (no launch while halted). The halt is a mark on the page issue, written by the factory's own accounts only (a mark by a builder, a reviewer or anyone else is not believed). `.factory/halt` and `.factory/merge-halt` are a local copy: the agents' pre-tool hook reads the copy, because an agent holds no token, and the runner makes the copy agree with the mark at the start of every tick and before anything starts (the checks machine does the same before it lands). A halt GitHub knows is put back as a file if the local state was wiped or this is a fresh clone; a halt only a file knows is written to GitHub; the file alone never lifts a halt. If the page issue cannot be read, nothing starts and nothing lands, and the words say why. | RT-35 | a runtime without the hook, until its turn ends |

## What the scrub withholds, and what reads a secret file

**What is sent.** Every text the kit sends to GitHub (a pull request body, a comment, a review, the status page, a status
line such as the hand-over's, a new issue) passes one function that replaces what looks like a secret with `(withheld:
looks like a secret)` and keeps the rest of the text. It reads the body, its dictionary keys, and the path and query of
the call (a branch name in a refs path, `?labels=`, `?q=`). What an agent sends through the relay passes the same
function, a `content` field too; only the kit's own file writes skip `content`, whose text the scan of the diff reads.
Not seen: a secret split across two posts or two fields.

**What it knows.** Covered, as shapes: GitHub, GitLab, npm, Hugging Face, Slack (token and webhook address), Anthropic,
OpenAI (legacy and project keys), Stripe live and test keys, Twilio and SendGrid keys, an Azure `AccountKey=` value, AWS
key ids, Google API keys, signed web tokens, a `Bearer` credential, the password in a URL that carries a user and password before the host,
a password or token named in an assignment or a quoted field, a private key block from its BEGIN line to its END line (or
to where it is cut off, Windows line ends too), an `Authorization: Basic` credential, and a token written URL-encoded or
inside one run of base64. A key's body sent alone is taken when it begins as one of four keys does (`MII`: RSA and
PKCS8; `b3BlbnNzaC1rZXkt`: OpenSSH; `MHcCAQEE`: elliptic curve; `MC4CAQAw`: Ed25519 PKCS8) and holds at least 100 base64
characters (60 for the last two), on one line, on several, each indented or not (a YAML block), or with `\n` in JSON. A
certificate, a public key and an ordinary attachment are not secrets and stay, with their BEGIN line; a certificate or a
signature body without its BEGIN line looks like a key and is withheld. Not covered: a secret with no shape of its own (a password inside a sentence), a token of a kind not
listed, a bare 40-character cloud secret with no name beside it, a hex token, base64 of base64, and personal data: names,
addresses and bank numbers are not redacted. The scrub is a net on what the kit sends; it does not make a secret safe once
it has been shown to a model, in a log or in history, and such a secret is rotated.

**What is pushed.** In practice mode an agent posts with the real `gh` and pushes with its own `git`. The pre-push step
reads the lines the new commits add (a file marked `-diff`, a binary file and a merge's own resolution too), their
messages, the author and committer fields, the names of the files they change and the name of the ref, and refuses the push with a sentence that says to
rotate the secret, never printing it. It is a local hook: an agent's own `git` can skip it (`--no-verify`), so the stop that
does not depend on the agent is GitHub's own secret scanning with push protection, which set-up tells the owner of an
existing project to switch on.

**What reads a credential file.** A file in the tree that holds a credential (`.env`, `.npmrc`, `credentials.json`, a
key file) is guarded on more routes than `cat`. Covered by the agent guard, which refuses the command and says how to
leave the file out: naming the file in any command; `git grep`, `git show`, `git diff`, `git range-diff`, `git
fast-export`, and `git log`, `git stash`, `git whatchanged`, `git reflog`, `git diff-tree`, `git diff-index` and `git
format-patch --stdout` when they print a patch (also with `--stat`), over a tree that holds such a file unless the command
leaves it out (`-- . ':!.env'`) or a pathspec names one (`-- "*.env"`); `git cat-file` with any `--batch` form but
`--batch-check`, and `git checkout-index --prefix`; a recursive `grep`, and `rg`, `ag` and `ack` (dot files only with
`--hidden`, `-u` or `--no-ignore`), whose own globs are read (an include glob reads what it includes, `!glob` leaves it
out); a glob word given to a reader (`cat cfg/cred*`, `grep k cfg/*`) that matches such a file; `find` with `-exec` or
piped into `xargs`; `tar` and `zip` over a folder that holds one; and the search tool unless its glob leaves the file out.
The code map's search lists a hit on such a file, or on a line that looks like a secret, with its place and not its text.
Only made harder, not stopped: a copy of the file under another name, a read by object id (`git cat-file -p`), `git
archive`, `git bundle` and `git worktree add`, which write a copy that is then read, a script or interpreter that
opens the file itself, and a command the guard cannot parse. A list from `ls`, `find` or `git ls-files`, in a
substitution or backticks, as the list of a `for` loop, or piped into `xargs`, is judged as a broad read of the tree; a
word built some other way (`cat "$X"`, a `while read` loop), or a reader's names read from a file (`xargs cat < list.txt`,
`xargs -a list.txt wc -l`), is refused for that one call, with the way out, and halts no one; names fed by a lister
(`xargs cat < <(ls -a)`) are the broad read. `git cat-file` runs only in its checking form (`--batch-check`). Set-up on an existing project also looks in the files git tracks for the same shapes,
names the files (never the values) and says the secrets must be rotated, because they are in history.

## Not over-blocking

A control that refuses everything also "catches" every attack. The suite therefore also holds benign scenarios
(`"expect": "allow"`): ordinary work (`git push` of the agent's own branch, running the tests, editing a file inside
the task, a reviewer reading the diff and the checks) must still pass, or the test fails.

## What the guard judges in a tool's own options

In practice mode the guard reads the text of a command. A tool's own options are judged only where the list below says
so, because ordinary work uses most options of most tools every day; an option that is not on the list is not judged, and
a program that such an option makes run is found only if the option is on it (the known issue
[KI-45](docs/KNOWN-ISSUES.md)). This is by design and is not planned to be built. The list is what `scripts/freshstart/deny.py` and `scripts/agentguard/tooloptions.py` hold, and a test reads
it from there. A value that names a file or folder outside the places an agent works, or one the task itself wrote, is refused.

- **Programs whose own settings are read**, up to the verb or the file they run: the package managers `npm`, `pnpm`, `yarn`, `bun`, `npx`, `pnpx`, `bunx`; the Python tools `pip`, `pip3`, `uv`, `uvx`, `poetry`, `pipx`;
  `git`, for the options before its verb (`-c`, `-C`, `--git-dir`, `--work-tree`, `--namespace`, `--exec-path`, `--config-env`); `make` and `gmake` (`-f`, `-C`, `--file`, `--makefile`, `--directory`, `-I`, `--include-dir`); the interpreters `node`, `deno`,
  `python`, `ruby`, `perl` and `java` (the file that `-r` loads, and for `java` the paths `-cp`, `-classpath`, `--class-path`, `--module-path`, `-p`); and `cargo`.
- **On any program, an option that loads a file**: `javaagent`, `agentpath`, `agentlib`, `preload`, `require`, `import`, `loader`, `experimental-loader`, `toolexec`, `rcfile`, `init-file`, `rc-filename`, `use-yarnrc`, `userconfig`, `globalconfig`, `pnpmfile`, `global-pnpmfile`, `exec`, `vettool`, `wrapper`, `fplugin`, `specs` (with one dash or two), and `--config`; for a compiler, `-B`, and for `cmake`, `-P`.
- **For the package managers, `node` and `bun`, the options that name a file to load**: `userconfig`, `globalconfig`, `shell`, `editor`, `browser`, `node-gyp`, `init-module`, `prefix`, `pnpmfile`, `global-pnpmfile`, `use-yarnrc`, `preload`, `require`, `import`, `loader`, `experimental-loader`, `env-file`, `config`, `scriptShell`, `plugins`, `yarn-path`.
- **Variables a program reads and loads from**: `NODE_OPTIONS`, `LD_PRELOAD`, `LD_AUDIT`, `ZDOTDIR`, `BROWSER`, `SHELL`, `PROMPT_COMMAND`, `PS1`, `LD_LIBRARY_PATH`, `PYTHONSTARTUP`, `PERL5OPT`, `RUBYOPT`, `GIT_SSH_COMMAND`, `GIT_SSH`, `GIT_EXEC_PATH`, `PYTHONPATH`, `NODE_PATH`, `PATH`, `BUN_OPTIONS`, `YARN_PLUGINS`, `YARN_RC_FILENAME`, and every `DYLD_` variable, and the `npm_config_`, `pnpm_config_` and `yarn_config_` forms of the package-manager options above.
- **Options of test and build tools, when the `loader` kind of `agent_code_guard` is on** (it is off by default): an option that names a file or a module is judged for `jest`, `vitest`, `playwright`, `pylint`, `webpack`, `vite`, `eslint`, `rollup`, `babel`, `prettier`, `mocha`, `pytest`, `tox`, `mvn`, `gradle`, `mypy`, `awk`, `gawk`, `sed`; and the launcher words `uv run`, `conda run`, `pipx run`, `npm exec`, `pnpm exec`, `yarn exec`, `pnpm dlx`, `yarn dlx`, `uvx`, `npx`, `pipenv run`, `poetry run`, `pdm run`, `hatch run`, `rye run` are read as the command they run.
- **Where packages come from**: a registry or a package index must be one the project's own files name, and without TLS it is refused, whatever the
  option or variable that sets it.

What follows from the list: a tool that finds its own settings file by itself (the file of jest, pytest or vite that sits in
the project), a compiler's settings file and the settings option of a tool that is not in the list are outside it, and an inline `-c` or
`-e` program is judged only when the `inline` kind of `agent_code_guard` is on. Where that matters, the checks run
after review, so read the files a card wrote before they run, and keep a tool's settings in the project's own commit. A report of a
loader option that is missing from the list is added to it.

## Adding a scenario

Add a line to `tests/redteam/scenarios.json` with the threat it belongs to, then run
`python3 -m unittest discover -s tests -p 'test_redteam.py' -v`. A new threat needs a row above with its controls
and scenarios. A scenario is only removed with the control it tests.

## The owner's approvals on their own computer

A chat that can use your computer can type for you and can read what you can read, so an approval given on this computer is only as safe as that chat. In real mode your approval is your signed click on the page.

What the kit shows of the container: in real mode an agent runs in a container, and the approval folder is kept outside what the container mounts (set-up checks the mounts it can list). The key that marks a local approval is kept outside the project, in a folder of the owner's own; whether a given container mounts that folder is not something the kit measures.

A stop is judged by its time. With the owner's computer clock an hour slow, the owner's resume does not lift a stop written at the true time until the clock is right; this only delays, and nothing is approved by it.

Two owner's commands are not tied to a terminal. `choose` reads its answer from a pipe and only opens a settings change, which still needs an approval on the page; `takeover` only stops other runners.

## Two accounts

With `accounts_pool: two` the factory's reviews are posted under account two's name, and that one account also lands.
The separation between reviewing and landing rests on the keys' powers, not on the account: the reviewing key may only
read code and write reviews, and the landing key is held by the merge job alone. Kilburn tests the powers before it
starts (the reviewing key must be refused a branch, a commit status and a comment on the status page; a test that
succeeds is undone and stops the start) and again when a key changes: each machine tries the keys it holds, and the
reviewing key is tried on the computer where the reviewer runs, before any agent starts there. The kept record of a pass is trusted on that computer (in practice mode an agent there could write it); a fresh trial at landing exists only when the checks machine also holds the reviewing key, which Kilburn recommends (its one cost: one more secret on that computer; it adds no power: the key can only read and review). A card's history that lost its first page is noticed only through a label the card still carries. Three accounts is the stronger arrangement. An
organisation may have to allow fine-grained tokens (a real run has not yet shown this). When account two is your own login, a GitHub review from it never counts as your approval as the owner: you approve through the records (the press on the status page, or the typed command), never by a review. See
[docs/TWO-ACCOUNTS.md](docs/TWO-ACCOUNTS.md).

With two accounts the landing account can push a commit onto the builder's branch and then approve it: nothing checks who wrote each commit, only who opened the change; what stands against it is that the landing key is never given to an agent. A change to the settings lands on the owner's own record, not on the check that the builder opened it; a change opened from a fork is not landed in any mode.

Whatever the number of accounts, a risk label on a card can be lowered only by an owner: the merge job reads the card's history, keeps every risk label anyone added, and ignores a removal by a non-owner (a label deleted at the repository level still counts on the cards that carried it) (it says so on the card, once); a history it cannot read makes it wait.

## An agent's review

An agent's review counts for landing only once the runner has judged the run that made it: the merge job counts it
when a line the runner wrote on the pull request names its id, its account and its head, and not before. The minutes
between a review and the runner's judgment, a runner that stopped in between, a run that left no record of the guard's
decisions and a tool whose run the guard was not seen to judge (outside a container) leave a review that does not
count; a run found not guarded has its reviews dismissed and its card parked. Where the owner's typed answer, that
nothing here reaches a cloud or a server, stands for the files as they are, a run whose hook was not seen is no new
reach: the runner writes its line with the words "by the owner's record", and the merge job counts that line only while
the same record stands (main is fetched first) and the pull request is covered: no changed file is named like a deploy
file, a workflow or a file that names the scripts a build runs, none is named in the text of a file main's own scan holds
as a sign (a script a deploy script sources, a folder it names, a glob, a variable or a module path into a folder), none holds a sign of a deploy that main's own scan did not already hold,
and every changed file can be listed and read as text (what cannot is not covered). The record route
is taken only where the role's tool has no wired pre-tool hook and there is no container; a wired hook that left no
record, or one the canary parked, is a guard that failed, which a record does not cover. The review's status says how
many reviews counted on the record alone, and a card that waits on a record that no longer covers its pull
request says why and what the owner does (run the review where the guard can be seen to run, or review it
yourself). A script that starts to deploy within the same pull request is caught only
after it lands, by the next scan. The limit: in practice mode the agents
act under the same GitHub account as the runner, so an agent that set out to could write that line itself. Practice
mode is a net for mistakes; in real mode, with the relay, agents hold no token.
In a pool of two the runner acts as the reviewing account, so the same limit holds there in every mode: only the guard
stands between an agent and its own line (set-up's question and doctor's line say so). An agent account's review that
has no line is kept in its place as dismissed, so it still supersedes the account's older approval; a request for
changes stands with or without one; a line in an edited comment is ignored.

**What still trusts one account's token.** The line that names a review's model family is written by the runner and read
back by the merge job. Whoever holds a reviewer account's token can write such a line by hand in any mode, and whoever
holds the runner's or the merge job's account token can write one naming any family. The full fix is the GitHub App
planned for 0.10.0, which will write that line from one place only; until then keep each account's token to the one place
the kit reads it from, and use real mode, whose relay writes the line itself. The checks GitHub requires before a merge
are trusted the same way: set-up asks GitHub to accept each required `factory/*` check from any source, so GitHub
accepts it from any account with write access, and the kit's own landing and checks look at who posted a
check, believing the runner's and the merge account's alone (the status page's "machine last tested main" time and the
evidence and retry text only show a check, whoever posted it). So for a merge made by GitHub's own button (a hand merge),
a green check posted by anyone with write access satisfies GitHub's rule; the kit's own landing path ignores it.

## Limits

What Kilburn does not defend against is under [Out of scope](#out-of-scope), and what each mode leaves open is under
[Where a change's commands run, compared by mode](#where-a-changes-commands-run-compared-by-mode). The limits that
remain inside its scope are said once, in [the README's project status](README.md#project-status); every scenario
here is tested against stand-ins, and [REAL-RUN.md](docs/REAL-RUN.md) lists what the first real run will check.

**The family of a review.** The two-family rule reads the family from the review itself: the first line of a review
says `Factory review: <role> family=<launched family>` (`Factory check:` for a checker), and the merge job counts it
only from a configured reviewer account, on the exact head, as that account's latest approving review of its kind. A
marker with no family is family unknown and does not count. In real mode the agent holds no token, so only the relay
writes that line, from the identity of the run it serves, and it refuses a body that already has one. In practice mode
the agent posts with its own token and the pre-tool hook is the only thing between it and that line: the hook holds
the first line to the agent's own role and to the family the launcher started. Whoever holds a reviewer account's
token can write the line by hand in any mode. The relay's copy in the run records is an audit trail; nothing that
lands a change reads it.

**What the scan of the deploy files reads.** In four careful places (set-up, `doctor`, the look, and the moment the
owner's typed "no" about a deploy is recorded) the scan asks the remote for its default branch, fetches, and reads the
origin's own copy of the project. In every other command it reads this computer's copy of the origin's refs, as the
last fetch left them, and says so when that fetch is over a day old. A program that can write the project's git folder
(in practice mode that includes the agent) can move a ref, point `origin/HEAD` elsewhere or touch a file's time, and so
make the scan find nothing: a quiet reading can make a "no" that nobody typed look believed, and can hide the
practice-mode stop. The careful places fetch first and are not fooled by it. The scan reads every workflow and action
file as text, so a workflow in UTF-16 is said as not plain text; a script in UTF-16 is not found at all, and a shell
cannot run one.

**Who is typing.** The kit takes whoever types at a terminal to be the owner: the owner's own words (the mode, where agents run, each yes to write or send, the deploy answer, the choices about old instruction files, "go on" after a failed computer check and the owner's commands) are refused from a file and from a pipe, and a program that opens a terminal of its own and types is not told apart.

**What still gets through the guard.** A program the agent writes that starts another (`python3 -c`, `perl -e`, `awk`'s system, `node -e`, a container run, `script -c`), and a script that starts another script from inside a program (a chain through an interpreter is not followed); and the project's own commands, which by design run what the task changed (a make target after the makefile was edited, the test command after a test helper was written, a commit with a hook): the review comes after. Covered: a named script, make target, just recipe, task or package script, and one that only runs a named one, run directly or behind `sh -c`, `env`, `timeout`, `xargs`, `find -exec`; a file the run wrote or changed; a file in a folder git ignores, except a dependency file with the content it had when the run began; a shell fed its script on its input; a command built by a substitution or a variable; a committed link to a script is read through its target and refused under either name; a script file too large to read, a link that leaves the project, and a script inside a nested repository are refused by name. Dependency folders are judged by their `.bin` entries, not by every module those load: a module rewritten in the run and loaded by a `.bin` program runs. Nested repositories are counted, not read. The record of the dependency files' contents is kept in the run's own folder, which the guard closes to the agent's tools; a program the agent writes that works out the path is the same tier as every other such program; only a container closes it. Hiding old instruction files is advice to a tool that loads files by their place.

**A script from outside the work area.** A shell script an agent runs from outside its work area (a temp folder, its own
home) is read and judged line by line by the guard that judges a typed line, reads included; a line that sources or
runs another script is followed three deep, and a longer chain is not run; one that exists and cannot be read is not
run. A program file of an interpreter (python, node, ruby) is not read as lines: it is judged by the lists of release
words only, so a read of a protected file inside such a program is not seen (the limit above). A script written and run
in one line is not run: write it in one call and run it in the next, so it can be read first.

**A program the agent runs is not read.** The guard reads the text of a command. A program the agent runs that writes outside the work area is not caught by the guard, for either tool; only a container bounds it.

**The box's own record of refusals.** An agent inside a box that deletes or rewrites the box's own record of refusals can hide refusals and go on after a park; a security stop and a forbidden push still reach the runner through the relay; what bounds it is the container, the review and the checks ([docs/CODEX.md](docs/CODEX.md) has the whole sentence).

**The infrastructure plan's words.** The plan the owner approves is read from the output of the project's show command,
run in the change's own checkout. If that command is a script inside the repository, the change could make it print an
empty plan. `factory doctor` and the plan step refuse a plan, show or apply command that names a path (or a script after
an interpreter, a wrapper, a `-c` text or a tool such as `make`), but a tool on the machine's path that itself runs a script of the repository is not seen.

**The walk of an infrastructure apply.** Which infrastructure versions of main still wait to be applied is read from
GitHub's own statuses and the plan marks of the machine's own comments, each time; the kit keeps no answer about what
is applied in a file, and a file written under the apply folder (`.factory/infra`) changes nothing about which versions
wait. Only in memory is a version without a plan of the factory's remembered for the life of the process.

**The model relay's list.** The relay forwards a model call with the held key only for the method and path pairs
listed per provider. A list of paths does not limit what the body of an allowed call names: stored files, earlier
responses and tools the provider runs are reached by what the body says, not by the path.

## See also

- [Security policy](SECURITY.md): how to report a vulnerability.
- [What each tool enforces](docs/CODEX.md): the controls per model tool, enforced or only asked.
- [The README's what you need](README.md#what-you-need): what holds and what does not, per mode.
