The kit's pre-tool hook is now wired for Codex runs: the launch writes the hook's configuration and the trust entry the
tool wants into the run's own Codex folder (never the owner's), and a small translator turns what Codex sends into what
the kit's check reads and the check's refusal into the form Codex honours (an allow prints nothing; a guard that crashes
or prints nothing refuses). A stand-in for the tool, built from what the tool's public source says, shows a denied
command refused and an allowed one run. The adapter keeps `pretool_hook` false for Codex and gains `hook_state()`
(`none`, `standin`, `proven`); doctor and the pages say "wired, shown with a stand-in, not yet shown on a real run",
and a Codex agent is still counted as not guarded until a real run records otherwise.

The translator is closed by default: a tool name the guard does not know is refused by name, the edit tool's paths and a
shell command given as a list go through the same checks as the text form, the hook's own files and the tool's folder
are closed to every tool, a command that moves the tool's folder or overrides its settings is refused, and a run that
made tool calls with no decision of the hook recorded is parked as "the hook did not run" and named by doctor.

The edit program run through the shell (a list on the shell tool, a here-document) is read as a patch and every path it
names goes to the write check; in a container the hook's two files are mounted read-only over the tool's folder, and
outside one a command whose words resolve into the tool's folder is refused (`../tool`, `cd`, `find`, `git -C`), said
plainly as a reading of text that a path built another way gets past. The canary counts the guard's recorded decisions
against the tool's calls and parks "did not run for every call" or "could not tell whether the hook ran"; a refusal that
is only a text match refuses that call and no longer halts the team; a call over a named size is refused before it is
scanned; and the words of a refused start name the state of the guard ("wired, shown with a stand-in, not yet shown on a
real run").

A shell run as `bash -lc SCRIPT` (any shell, any flags ending in c) is checked as the script, and every command text is
scanned for patch headers whatever precedes them, so a quoted or hidden program name no longer hides a patch; a pattern
that expands into the tool's folder, a search started above it and a write through a link are refused outside a
container, and the doctor line and the page say plainly what that does not catch. The canary sets the ids the tool names
against the ids recorded, strips colour and indentation from the lines it counts, and treats output with no countable
line as "could not tell" even when lines were recorded.

In a container the box's own run folder is the host's run folder for the run, so the guard's record of its calls can be
read from outside; after the run the launcher sets it against the tool's output as it does outside a container, and a
silent hook, or one that cannot be told about, fails the attempt with the sentence in the run's log and a marker for
doctor.

In a container, what the guard writes in the box (its events, its count of refusals, a park file, its record of calls)
used to go to the box's temporary file system and was lost, so three refusals in a box did not park the card and the
refusals the owner is told of were not seen; the box now writes one folder of the run's own folder, `hookrec`, for any
tool whose hook runs in the box, and the runner and the launcher read it as written from the agent's side (it can add a
stop, never clear one). The run's log is now the run's own `agent.log` on this route too, which is where the runner reads
the run's hook files and transcript. A stand-in container runtime runs the hook the way the box would, for both model
tools, and the team halt through the relay is shown for both.

What the kit reads of the one folder a box can write is read with care: a file there is opened without following a link and
without waiting, must be a plain file and is read up to a stated size, and a pipe, a link, a folder or an oversize file is
a stop of its own that parks the card, not "nothing there". The box's own words never come back in the factory's voice: the
card shows the kit's fixed sentence for the row's rule, marked as the box's report. The canary's reader of the call record
takes the same care.

A line the box wrote that is not a JSON object (a number, text, a list, a nesting too deep to parse, an event whose
decision is not an object) is the kit's stop line, never a skipped line and never a crash of the runner's step; the
runner's own folder side is read with the same guard against a kit bug.
