# Why it works

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

Kilburn invents very little, and this page, for an engineer or a maintainer who asks why a rule is there, shows where
each rule comes from. Each rule it enforces is a practice that teams running coding agents, or landing code at scale,
have published. This page names the practice, its public source, and where the kit puts it. The links were checked on 23
November 2026.

## Sources

| Short name | Source |
|---|---|
| Long-running harnesses | Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents) |
| Harness design | Anthropic, [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps) |
| Claude Code practices | Anthropic, ["Claude Code best practices"](https://code.claude.com/docs/en/best-practices) |
| Multi-agent research | Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) |
| Harness engineering | OpenAI, [Harness engineering: leveraging Codex in an agent-first world](https://openai.com/index/harness-engineering/) |
| Codex practices | OpenAI, ["Codex best practices"](https://developers.openai.com/codex/learn/best-practices) |
| Small batches | DORA, [Working in small batches](https://dora.dev/capabilities/working-in-small-batches/) |
| Merge queue | GitHub, [Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue) |
| SubmitQueue | Uber, [CI at Scale: Lean, Green, and Fast](https://arxiv.org/abs/2501.03440) (the paper on SubmitQueue, Uber's always-green landing system) |
| Single-threaded agents | Cognition, [Don't build multi-agents](https://cognition.ai/blog/dont-build-multi-agents) |
| Planners and workers | Cursor, [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents) |

## Practices

### A separate judge, never self-grading

Agents rate their own work too kindly; a separate, skeptical evaluator is easier to make strict than a builder is to
make self-critical (Harness design). A second session that did not watch the code being written is the easiest
independent reviewer (Claude Code practices), and automated review of every pull request is how Codex is used in practice
(Codex practices).

**In the kit:** the reviewer is a different GitHub account with its own token, its approval counts only on the
exact head commit, and by default it runs a different model family from the builder. In job mode the merge job, not
any agent, decides whether work lands.

### Tests first, and "done" checked end to end

Agents tend to declare a feature finished without testing it end to end; a harness that keeps a list of features and
verifies each before moving on does better (Long-running harnesses). An agent that says it is done when it is not
usually had no way to check its own work, so give it a check to run, such as a failing test written before the fix
(Claude Code practices).

**In the kit:** a spec task lands acceptance tests first, the grade refuses tests that already pass, the builder may
not touch them, and every landed task's tests run again on every later change.

### Fresh context with a structured handoff

Long runs drift; resetting to a fresh agent with a structured handoff of state and next steps works better than
stretching one context (Harness design, Long-running harnesses). Writing the spec down and building from it in a
fresh session gives the build a clean context and a written definition of done (Claude Code practices); Cursor's
long runs also start each cycle fresh (Planners and workers).

**In the kit:** every agent run is a new process. A builder works in its task's own worktree, reset to the branch
on the remote before each run once that branch has been pushed; a reviewer runs in the project checkout. Its handoff is the card, the manifest
and contract on `main`, and the pull request; nothing is carried in a model's memory.

### Clear task boundaries

Subagents duplicate work or leave gaps unless each gets an objective, an output format and clear boundaries
(Multi-agent research). Parallel agents that each make implicit decisions without shared context produce conflicting
results, so one writer per decision is safer (Single-threaded agents).

**In the kit:** one card is one task with a Goal and Acceptance; its manifest names the only paths the build may
change; claims are atomic, so one builder owns a task; the spec lands before the build, so every builder works from
the same decisions.

### Roles, not a flat team

A flat team of equal agents claiming tasks from a shared file held locks too long or forgot to release them and,
with no hierarchy, became risk-averse; splitting planners from workers, with workers that just finish their task,
worked (Planners and workers).

**In the kit:** spec writer, builder and reviewer are separate roles; the reviewer acts through its own account,
separate from the one the spec writer and builder share; a task that keeps failing is cut narrower by the planning
side, and when it still fails it is parked with a plain choice, so a person decides what is dropped. (The claim and
lease commands this section once described were removed.)

### The environment enforces the rules

With agents writing the code, engineers design the environment: constraints checked mechanically, and feedback
loops that let agents correct themselves (Harness engineering). Durable instructions belong in repository files
(`AGENTS.md`), and agents run inside sandbox and approval limits (Codex practices). Rules that cannot have
exceptions belong in hooks and permissions, not prompts (Claude Code practices).

**In the kit:** the rules are read from protected `main`, never from the pull request; branch protection, the
pre-push hook, the scope check and the scan are mechanical; a failed grade is posted back as a check the builder
reads on its next attempt.

### Small batches

Small changes are faster to review, easier to test and safer to roll back (Small batches).

**In the kit:** one card produces a spec pull request and then a build pull request limited to its manifest's paths; a builder splits a task that
is too big instead of growing it.

### Keep `main` green with a queue

Testing each change against the latest `main` before it lands keeps `main` green at scale (SubmitQueue). GitHub's
merge queue does this, but only for public repositories owned by an organization or private ones on GitHub
Enterprise Cloud (Merge queue).

**In the kit:** the merge job grades each pull request in a clean worktree of the current `main` plus the change,
updates a branch that is behind, and lands one change at a time. It needs no Enterprise plan.

## Limits

A practice that works for the team that published it is evidence, not proof that it works here: each source reports
its own setting. Kilburn has had no real run, so no rule on this page has yet been measured on Kilburn's own work;
[the README's project status](../README.md#project-status) says so in full.

## See also

- [How it works](HOW-IT-WORKS.md): where each rule acts in the pipeline.
- [The comparison](COMPARISON.md): how other tools for running coding agents treat the same problems.
- [Positioning](POSITIONING.md): the problems Kilburn answers and what it does about each.
