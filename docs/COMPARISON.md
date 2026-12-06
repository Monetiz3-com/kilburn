# How it compares

> **Kilburn**: From functional spec to finished software.

This page gets you a fair weighing of Kilburn against other projects, for an owner or an engineer. Kilburn is in beta:
it has not yet run on a real project and has no users, and every claim below about it is tested against an in-memory
GitHub, real `git` and scripted stand-ins for the model tools (see [what only a real run can show](REAL-RUN.md)). Most
of the projects compared here are used on real work by many people, several publish benchmark results, and most have
more integrations than this kit. Kilburn has no benchmark, works with two model tools (no other provider and no local
models) and with GitHub only, and was checked during its build by one family of models; weigh every row with that in
mind.

What the kit offers, which no project read for this page offers together by design, is a set of rules held by code:
acceptance tests written before the build and judged by a script the builder cannot change, approval tied to one exact
version, and releases that are staged, verified and rolled back, with a second model family on risky work by design
(one family on both sides is still allowed after an explicit yes at set-up). Each of these is tested against
stand-ins, and the first real run is next. The edge is narrower than it looks: several projects let you put a second model on review, OpenHands and four of the command-line
agents can run on the same subscriptions this kit uses, and this kit's real mode runs on the same subscriptions. Whether
these rules make better software in practice is for a real run to show.

**How this was checked.** Every statement about another project comes from that project's own repository or
documentation, read on **26 November 2026**, and links to the page it came from. Where a documentation site could
not be reached, the same documentation was read from its source in the project's repository, and the link points
there. Star counts are as GitHub showed them that day. Where a project's documentation does not answer a question,
the cell says "not stated in its documentation". Projects change quickly; check the links before relying on a cell.

## The dimensions

| Dimension | The question |
|---|---|
| Who approves | Who says a change may land, and where do they say it? |
| Second model family | Does a model of a different family review the work by design? |
| Tests first, judged apart | Are acceptance tests written before the build, and judged by something the builder cannot change? |
| No self-landing | What stops an agent landing its own work on the main branch? |
| Release and rollback | Does it stage, verify and roll back a release of the software it builds? |
| Non-technical owner | Can someone who does not read code run it? |
| Cost model | Subscriptions on your own computer, or metered use of an API? |
| Existing project | Can it be adopted on a project that already exists? |
| Large codebase | Does it help an agent work on code too large to read whole? |
| Secrets | Are secrets kept away from the agents? |
| Where state lives | Where is the record of what happened and what waits? |
| Licence | Under what licence is it published? |
| Maturity | How much real-world use, community and evidence does it have? |

## In short

| | This kit | Command-line and IDE agents | Autonomous engineering agents | Multi-agent frameworks | Spec-driven kits |
|---|---|---|---|---|---|
| Examples | | OpenCode, Codex CLI, Cline, Goose | OpenHands, mini-swe-agent | MetaGPT, ChatDev, CrewAI, LangGraph | Spec Kit, OpenSpec, BMAD-METHOD |
| Who approves | The owner, on a status page, per exact version | The person at the terminal or IDE, per action; several default to acting without asking | A person, per action (mini-swe-agent) or by merging a pull request (OpenHands) | Optional human-in-the-loop steps you build in | Varies: Spec Kit's checklists ask before implementation; OpenSpec has two review moments and no gates; BMAD asks you to approve a plan for risky work |
| Second model family | By design on risky builds; one family allowed after an explicit yes | Possible, not by design (OpenCode, Cline); no (Codex CLI, Goose) | No; OpenHands has an experimental critic model that can send work back | Possible, not by design | Optional in BMAD's reviews; not in the others |
| Tests first, judged apart | Yes, by a script reading rules from `main` | No (Aider can run your tests after each edit) | No | No (MetaGPT's tester writes tests after the code) | An example rule in Spec Kit's template; not enforced by any |
| No self-landing | Agents may not push to `main` or merge; one machine lands | Your permissions and branch protection | Pull requests plus your branch protection | Not in scope | The host agent's permissions |
| Release and rollback | Staging, verify, owner-approved production, automatic rollback when safe | Local undo only | Not in scope | Not in scope | Not in scope (BMAD suggests `git revert`) |
| Cost model | Practice mode: two subscriptions you already have, no API keys. Real mode: the same subscription sign-ins (an API key through the relay is an option) | Subscription sign-in or API keys, many providers, local models | OpenHands: subscription logins, API keys or local models; mini-swe-agent: API keys or local models | API keys or local models | Whatever agent you use |
| Maturity | Beta; not yet run on a real project, no users | Widely used, frequent releases | Widely used, published benchmarks | Widely used, papers | Widely used, wide agent support |

The sections below give each project, with sources.

## Command-line and IDE agents

Tools a developer runs in a terminal or editor, approving or allowing what the agent does as it works. Continue
([read-only, no longer maintained](https://github.com/continuedev/continue)) and Roo Code
([archived 15 May 2026](https://github.com/RooCodeInc/Roo-Code)) were left out.

### OpenCode

- **Licence and activity:** MIT ([LICENSE](https://github.com/anomalyco/opencode/blob/dev/LICENSE)); about 229k stars
  and commits on 25 November 2026 ([repository](https://github.com/anomalyco/opencode), formerly sst/opencode).
- **Who approves:** rules of allow, deny and ask; with no rule, it asks. The default Build agent allows tools and
  access outside the workspace and asks only for sensitive environment-file reads
  ([permissions](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/permissions.mdx),
  [agents](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/agents.mdx)).
- **Second model family:** possible, not by design: each subagent can set its own provider and model, and the
  documentation's read-only reviewer example pins one (same agents page).
- **Tests first, judged apart:** not stated in its documentation.
- **No self-landing:** its GitHub integration works in a new branch and opens a pull request
  ([GitHub](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/v1/content/github.mdx)); blocking
  `git push` is an example rule, not a default.
- **Release and rollback:** local `/undo` snapshots only
  ([snapshots](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/snapshots.mdx)).
- **Cost model:** many providers, or a ChatGPT Plus or Pro plan in place of an API key; an optional OpenCode Go
  subscription ([providers](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/providers.mdx)).
- **Secrets:** permission rules only (for example denying `*.env`); no sandbox is described (permissions page).
- **Where state lives:** a local database file, `opencode.db`
  ([troubleshooting](https://github.com/anomalyco/opencode/blob/dev/services/site/src/docs/content/troubleshooting.mdx)).
- **Stronger than this kit:** by far the largest community of any project here, many providers, local models, a
  GitHub app, plugins and an SDK.

### OpenAI Codex CLI

- **Licence and activity:** Apache 2.0 ([LICENSE](https://github.com/openai/codex/blob/main/LICENSE)); about 136k
  stars, releases on 26 November 2026 ([releases](https://github.com/openai/codex/releases)). OpenAI's prose
  documentation site could not be reached; the points below come from the repository's README and source.
- **Who approves:** in the terminal, IDE or desktop app. Approval policies are `untrusted`, `on-request` (the
  default: the model decides when to ask), `granular` and `never`; sandbox modes are `read-only` (the default),
  `workspace-write` and `danger-full-access`; a `--yolo` flag skips both
  ([protocol.rs](https://github.com/openai/codex/blob/main/codex-rs/protocol/src/protocol.rs),
  [config_types.rs](https://github.com/openai/codex/blob/main/codex-rs/protocol/src/config_types.rs),
  [shared_options.rs](https://github.com/openai/codex/blob/main/codex-rs/utils/cli/src/shared_options.rs)).
- **Second model family:** not by design; an automatic reviewer subagent can judge approval requests (off by default:
  approvals go to you), and `/review` reviews your changes; which model they use is not stated in the files read
  (config_types.rs, [slash_command.rs](https://github.com/openai/codex/blob/main/codex-rs/tui/src/slash_command.rs)).
- **Tests first, judged apart; no self-landing; release and rollback:** not stated in its documentation.
- **Cost model:** a ChatGPT Plus, Pro, Business, Edu or Enterprise plan is recommended; an API key also works; local
  models through `--oss` ([README](https://github.com/openai/codex/blob/main/README.md), shared_options.rs).
- **Secrets:** an operating-system sandbox; a filter that drops environment variables named like keys or tokens is
  off unless configured (`ignore_default_excludes` defaults to true, config_types.rs).
- **Where state lives:** `~/.codex`
  ([home-dir](https://github.com/openai/codex/blob/main/codex-rs/utils/home-dir/src/lib.rs)).
- **Stronger than this kit:** an operating-system sandbox, installers for macOS, Linux and Windows, and very
  frequent releases. It is also one of the two tools this kit drives.

### Cline

- **Licence and activity:** Apache 2.0 ([LICENSE](https://github.com/cline/cline/blob/main/LICENSE)); about 72k
  stars, release v4.1.27 on 21 November 2026 ([releases](https://github.com/cline/cline/releases)).
- **Who approves:** in the IDE, every file edit and terminal command needs approval unless auto-approve is set; in
  the command line, `--auto-approve` defaults to true
  ([auto-approve](https://github.com/cline/cline/blob/main/docs/features/auto-approve.mdx),
  [CLI](https://github.com/cline/cline/blob/main/docs/usage/cli-overview.mdx)).
- **Second model family:** possible, not by design: different models for planning and acting
  ([plan and act](https://github.com/cline/cline/blob/main/docs/core-workflows/plan-and-act.mdx)).
- **Tests first, judged apart:** not stated in its documentation; it watches linter, compiler and test failures as it
  works ([README](https://github.com/cline/cline/blob/main/README.md)).
- **No self-landing:** its Cloud Agents never commit to the default branch and open a pull request for a person to
  merge ([cloud agents](https://github.com/cline/cline/blob/main/docs/usage/cloud-agents.mdx)).
- **Release and rollback:** checkpoint restore only
  ([checkpoints](https://github.com/cline/cline/blob/main/docs/core-workflows/checkpoints.mdx)).
- **Non-technical owner:** the most accessible here: an IDE extension, a desktop app and browser-based Cloud Agents
  (cloud agents page).
- **Cost model:** API keys for many providers ([README](https://github.com/cline/cline/blob/main/README.md)), or an
  OpenAI subscription sign-in ([OpenAI](https://github.com/cline/cline/blob/main/docs/provider-config/openai.mdx)).
- **Secrets:** `.clineignore` "is not a security or access-control boundary"; a `PreToolUse` hook can block reads,
  edits and shell commands on matching files
  ([clineignore](https://github.com/cline/cline/blob/main/docs/customization/clineignore.mdx)); Cloud Agents run in
  an isolated sandbox (cloud agents page).
- **Stronger than this kit:** usable by people who do not live in a terminal, enterprise features, many providers.

### Goose

- **Licence and activity:** Apache 2.0 ([LICENSE](https://github.com/aaif-goose/goose/blob/main/LICENSE)); about 57k
  stars, a release on 26 November 2026 ([releases](https://github.com/aaif-goose/goose/releases)); governed under the
  Linux Foundation's Agentic AI Foundation ([repository](https://github.com/aaif-goose/goose), formerly block/goose).
- **Who approves:** autonomous mode is the default; manual and smart approval are options
  ([permissions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/managing-tools/goose-permissions.md)).
- **Second model family:** no; Adversary Mode reviews tool calls before they run, with the same model, and is opt-in
  ([adversary mode](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/security/adversary-mode.md)).
- **Tests first; no self-landing; release and rollback:** not stated in its documentation.
- **Cost model:** over 85 providers or local models ([README](https://github.com/aaif-goose/goose/blob/main/README.md)),
  or a ChatGPT or Claude Code subscription
  ([providers](https://github.com/aaif-goose/goose/blob/main/documentation/docs/getting-started/providers.md)).
- **Where state lives:** a local SQLite database
  ([sessions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/sessions/session-management.md)).
- **Stronger than this kit:** open governance and a desktop app. It also has prompt-injection detection, which is on
  only when enabled
  ([detection](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/security/prompt-injection-detection.md)).

### Also read

- **Google Gemini CLI** (Apache 2.0, about 109k stars): its README now says it is for Enterprise Code Assist only,
  and that free individual access moved to another tool on 18 June 2026; sandboxing is off by default
  ([README](https://github.com/google-gemini/gemini-cli/blob/main/README.md),
  [sandbox](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/sandbox.md),
  [settings](https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/settings.md)).
- **Aider** (Apache 2.0, about 50k stars): last release v0.86.0 in August 2025, last commit May 2026
  ([releases](https://github.com/Aider-AI/aider/releases)). It commits every edit it makes, can run your tests after
  each edit and try to fix failures, and keeps a map of the whole repository
  ([git](https://github.com/Aider-AI/aider/blob/main/aider/website/docs/git.md),
  [lint and test](https://github.com/Aider-AI/aider/blob/main/aider/website/docs/usage/lint-test.md),
  [repo map](https://github.com/Aider-AI/aider/blob/main/aider/website/docs/repomap.md)). It publishes a polyglot
  benchmark for comparing models ([leaderboards](https://github.com/Aider-AI/aider/blob/main/aider/website/docs/leaderboards/index.md)).

## Autonomous software-engineering agents

Agents that take an issue and produce a patch or a pull request with little supervision. AutoCodeRover was left out
because its licence allows only a non-competitive purpose
([LICENSE](https://github.com/AutoCodeRoverSG/auto-code-rover/blob/main/LICENSE)); Agentless because its last commit
was in December 2024 ([commits](https://github.com/OpenAutoCoder/Agentless/commits/main)).

### OpenHands

- **Licence and activity:** MIT ([LICENSE](https://github.com/OpenHands/OpenHands/blob/main/LICENSE)); about 94k
  stars, release v1.46.0 on 25 November 2026 ([releases](https://github.com/OpenHands/OpenHands/releases)). Its cloud
  and enterprise offers are commercial
  ([enterprise vs open source](https://github.com/OpenHands/docs/blob/main/enterprise/enterprise-vs-oss.mdx)).
- **Who approves:** its GitHub resolver starts on a label or a mention by a user with write access
  ([GitHub integration](https://github.com/OpenHands/docs/blob/main/enterprise/integrations/github.mdx)) and opens a
  pull request when it judges the issue solved
  ([GitHub installation](https://github.com/OpenHands/docs/blob/main/openhands/usage/cloud/github-installation.mdx)).
  It can also review pull requests (`/codereview`,
  [code review](https://github.com/OpenHands/docs/blob/main/openhands/usage/use-cases/code-review.mdx)).
  The command line's confirmation mode can pause high-risk actions
  ([confirmation mode](https://github.com/OpenHands/docs/blob/main/openhands/usage/confirmation-mode.mdx)).
- **Second model family:** not by design; an experimental critic, a separate model, scores how likely the work is to
  succeed and, with iterative refinement on, sends the agent back below a threshold
  ([critic](https://github.com/OpenHands/docs/blob/main/openhands/usage/agent-canvas/critic.mdx)).
- **Tests first, judged apart:** not stated in its documentation.
- **No self-landing:** its GitHub app has write access to contents
  ([GitHub integration](https://github.com/OpenHands/docs/blob/main/enterprise/integrations/github.mdx)), so branch
  protection is what stops a direct push.
- **Release and rollback:** for the code it writes, not stated in its documentation.
- **Non-technical owner:** a browser interface, a desktop app in preview
  ([overview](https://github.com/OpenHands/docs/blob/main/openhands/usage/agent-canvas/overview.mdx)) and a hosted
  cloud ([cloud](https://github.com/OpenHands/docs/blob/main/openhands/usage/cloud/openhands-cloud.mdx)).
- **Cost model:** your own API keys or local models
  ([LLMs](https://github.com/OpenHands/docs/blob/main/openhands/usage/llms/llms.mdx)); or it can drive Claude Code,
  Codex or Gemini CLI on their subscription logins, which take priority over an API key
  ([ACP agents](https://github.com/OpenHands/docs/blob/main/openhands/usage/agent-canvas/acp-agents.mdx)); its SDK can
  use a ChatGPT Plus or Pro subscription "without consuming API credits"
  ([subscriptions](https://github.com/OpenHands/docs/blob/main/sdk/guides/llm-subscriptions.mdx)).
- **Secrets:** a Docker sandbox by default; its enterprise documentation warns that hiding a secret's value does not
  stop code in the sandbox from reading it
  ([sandboxes](https://github.com/OpenHands/docs/blob/main/openhands/usage/sandboxes/overview.mdx),
  [secrets](https://github.com/OpenHands/docs/blob/main/enterprise/secrets-management.mdx)).
- **Stronger than this kit:** community, a real sandbox, a graphical interface, GitHub, GitLab and Bitbucket, and an
  evaluation harness ([benchmarks](https://github.com/OpenHands/benchmarks)).

### mini-swe-agent (and SWE-agent)

- **Licence and activity:** MIT; about 10k stars, last commit 3 September 2026
  ([repository](https://github.com/SWE-agent/mini-swe-agent),
  [commits](https://github.com/SWE-agent/mini-swe-agent/commits/main)). Its team recommends it over the older
  SWE-agent (MIT, about 21k stars, [README](https://github.com/SWE-agent/SWE-agent)).
- **Who approves:** the command line starts in confirm mode: you approve each action with Enter, or reject it
  ([mini](https://github.com/SWE-agent/mini-swe-agent/blob/main/docs/usage/mini.md)).
- **Second model family; tests first; no self-landing; release:** not stated in its documentation.
- **Cost model:** your own API keys or local models
  ([models](https://github.com/SWE-agent/mini-swe-agent/blob/main/docs/models/quickstart.md)), with a global cost limit
  ([global settings](https://github.com/SWE-agent/mini-swe-agent/blob/main/docs/advanced/global_configuration.md)).
- **Secrets:** the interactive command runs in your local environment; containers are for batch runs (mini page).
- **Stronger than this kit:** research standing (the SWE-agent paper at NeurIPS 2024,
  [SWE-agent](https://github.com/SWE-agent/SWE-agent)) and a result above 74% on SWE-bench Verified, as its
  repository states ([repository](https://github.com/SWE-agent/mini-swe-agent)).

## Multi-agent frameworks and "AI software company" projects

Libraries for building teams of agents, and projects that model a software company as roles. GPT-Pilot was left out:
its README says it is no longer maintained ([repository](https://github.com/Pythagora-io/gpt-pilot)). AutoGen was
archived on 20 November 2026 and points new users to Microsoft Agent Framework
([repository](https://github.com/microsoft/autogen)).

### MetaGPT

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/FoundationAgents/MetaGPT/main/LICENSE));
  about 71k stars; last commit 21 January 2026 and last release 0.8.2 in March 2025
  ([commits](https://github.com/FoundationAgents/MetaGPT/commits/main), [PyPI](https://pypi.org/project/metagpt/)).
- **Non-technical owner:** takes a one-line requirement and writes stories, requirements and designs; install needs
  Python, Node and a settings file ([README](https://raw.githubusercontent.com/FoundationAgents/MetaGPT/main/README.md)).
- **Tests first, judged apart:** no. Its QA role writes unit tests after the code, with the same model
  ([qa_engineer.py](https://github.com/FoundationAgents/MetaGPT/blob/main/metagpt/roles/qa_engineer.py)), and in the
  current code the QA, code review and project manager roles are commented out of the default team
  ([software_company.py](https://raw.githubusercontent.com/FoundationAgents/MetaGPT/main/metagpt/software_company.py)).
- **Who approves; no self-landing; release:** not stated in its documentation.
- **Cost model:** API keys or local models; an "investment" budget caps spending (software_company.py).
- **Existing project:** an incremental mode for an existing repository (software_company.py).
- **Stronger than this kit:** a widely known "software company of roles" design, with papers at ICLR 2024 and 2025
  (README).

### ChatDev

- **Licence and activity:** Apache 2.0 ([LICENSE](https://raw.githubusercontent.com/OpenBMB/ChatDev/main/LICENSE));
  about 35k stars; commits on 30 October 2026 ([commits](https://github.com/OpenBMB/ChatDev/commits/main)). Version 2.0
  is a "zero-code multi-agent platform"; the original software company is kept on a branch
  ([README](https://raw.githubusercontent.com/OpenBMB/ChatDev/main/README.md)).
- **Tests first, judged apart:** no; code review and testing phases run after coding, by agents
  ([wiki](https://github.com/OpenBMB/ChatDev/blob/chatdev1.0/wiki.md)).
- **Who approves:** in version 1, committing to git is opt-in (off in the default settings), the default has no
  human review, and a shipped settings file adds a human review phase (wiki).
- **Cost model:** your own API key (README).
- **Stronger than this kit:** a web interface for non-programmers and a research lineage of several papers (README).

### CrewAI

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/crewAIInc/crewAI/main/LICENSE)); about
  61k stars; release 1.15.45 on 24 November 2026 ([PyPI](https://pypi.org/project/crewai/)).
- **Who approves:** a task can ask a person to review the agent's final answer (off by default); flows have a
  human-feedback step ([tasks](https://raw.githubusercontent.com/crewAIInc/crewAI/main/docs/v1.15.45/en/concepts/tasks.mdx),
  [flows](https://raw.githubusercontent.com/crewAIInc/crewAI/main/docs/v1.15.45/en/concepts/flows.mdx)).
- **Tests first; no self-landing; release:** not stated in its documentation; it has no git or pull-request flow.
- **Cost model:** the OpenAI API by default, or local models
  ([README](https://raw.githubusercontent.com/crewAIInc/crewAI/main/README.md)).
- **Secrets:** its own code execution is deprecated and the documentation points to a sandbox service
  ([agents](https://raw.githubusercontent.com/crewAIInc/crewAI/main/docs/v1.15.45/en/concepts/agents.mdx)).
- **Stronger than this kit:** a general framework for any agent workflow, with frequent releases.

### LangGraph

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/langchain-ai/langgraph/main/LICENSE));
  about 45k stars; release 1.2.24 on 20 November 2026 ([PyPI](https://pypi.org/project/langgraph/)).
- **Who approves:** `interrupt()` pauses a graph for a person's approval, with a saved checkpoint
  ([interrupts](https://raw.githubusercontent.com/langchain-ai/docs/main/src/oss/langgraph/interrupts.mdx)).
- **Everything about building software** (tests, landing, release): not in scope; it is a low-level framework
  ([README](https://raw.githubusercontent.com/langchain-ai/langgraph/main/README.md)).
- **Stronger than this kit:** durable execution and well-documented pause and resume; named users in its README.

### Also read

- **Microsoft Agent Framework** (MIT per [PyPI](https://pypi.org/project/agent-framework/); 1.26.0 on 12 November
  2026): AutoGen's successor, an SDK for agents and workflows; its documentation site could not be reached, and
  nothing on tests, landing or release was found in what could be read.
- **Ruflo**, formerly claude-flow (MIT, about 82k stars, [README](https://raw.githubusercontent.com/ruvnet/ruflo/main/README.md)):
  orchestrates agents on Claude Code and Codex; permission levels default to read and ask; its benchmarks are its own.

## Spec-driven and method kits

Kits of prompts and files that make an agent write a specification and a plan before code. One spec-first kit was left
out because its latest version retired its implementation phases. Task Master was left out: its licence adds the Commons Clause
([repository](https://github.com/eyaltoledano/claude-task-master)). These kits are the closest in spirit to this one.

### GitHub Spec Kit

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/github/spec-kit/main/LICENSE)); about
  151k stars; release v1.4.5 on 25 November 2026 ([releases](https://github.com/github/spec-kit/releases)).
- **Who approves:** the person in the agent's chat, reviewing each step before the next; checklists are an optional
  quality gate: implementation asks before going on when one is unchecked, and must not approve them itself
  ([agentic SDD](https://raw.githubusercontent.com/github/spec-kit/main/docs/reference/agentic-sdd.md)).
- **Tests first, judged apart:** its methodology states test-first as non-negotiable and says tests are approved by
  the person who runs it ([spec-driven.md](https://github.com/github/spec-kit/blob/main/spec-driven.md)); the shipped constitution
  template has it only as a commented example; the tasks template says tests are optional and, where they are
  included, "Write these tests FIRST, ensure they FAIL before implementation"
  ([constitution template](https://raw.githubusercontent.com/github/spec-kit/main/templates/constitution-template.md),
  [tasks template](https://raw.githubusercontent.com/github/spec-kit/main/templates/tasks-template.md)). Nothing
  outside the agent judges them.
- **No self-landing; release and rollback:** not stated in its documentation; its git extension makes branches and
  commits ([git extension](https://raw.githubusercontent.com/github/spec-kit/main/extensions/git/README.md)).
- **Cost model:** free; works with about 40 agents, so the cost is your agent's
  ([integrations](https://raw.githubusercontent.com/github/spec-kit/main/docs/integrations/index.md)).
- **Existing project:** a dedicated guide
  ([existing projects](https://raw.githubusercontent.com/github/spec-kit/main/docs/how-to/existing-projects.md)).
- **Where state lives:** Markdown in the repository.
- **Stronger than this kit:** the most adopted kit, works with almost any agent, a thorough written method.

### OpenSpec

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/LICENSE));
  about 76k stars; release v2.2.0 on 24 November 2026 ([releases](https://github.com/Fission-AI/OpenSpec/releases)).
- **Who approves:** you review the plan before code and the result after; "no rigid phase gates"
  ([README](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/README.md),
  [reviewing](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/docs/reviewing-changes.md)).
- **Tests first; no self-landing; release:** not stated in its documentation.
- **Existing project:** built for it: specs only for what is about to change
  ([existing projects](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/docs/existing-projects.md)).
- **Stronger than this kit:** light, works with 30 or more tools, made for existing codebases.

### BMAD-METHOD

- **Licence and activity:** MIT ([LICENSE](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/LICENSE));
  about 56k stars; release v6.12.4 on 14 October 2026; version 7 is in alpha
  ([README](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/README.md)).
- **Who approves:** risky work gets a written plan that you approve, then you review the diff before a push
  ([build a change](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/docs/build/build-a-change.md)).
- **Second model family:** optional: review lenses can run on another model
  ([review](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/docs/build/review-a-change.md)). By
  default every `bmad-build` run reviews its own work with independent reviewers (build a change page).
- **Tests first, judged apart:** acceptance-test-first is available in an optional module, not the default
  ([testing](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/docs/build/test-completed-work.md)).
- **No self-landing:** its unattended loop commits but does not push, and records a risk level that a CI process can
  read ([loops](https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/docs/build/autonomous-development-loops.md));
  the documentation describes this as the workflow's behaviour, and names no mechanism that enforces it.
- **Release and rollback:** it suggests `git revert` (build a change page).
- **Stronger than this kit:** the most complete method, with roles, retrospectives and planning scaled to risk.

## Hosted commercial products, for context

Not open source; listed because they are what most teams compare against.

- **GitHub Copilot cloud agent:** works in a cloud sandbox
  ([cloud sandboxes](https://raw.githubusercontent.com/github/docs/main/content/copilot/concepts/security-governance-and-network-settings/about-cloud-sandboxes.md))
  behind a firewall; pushes to its own branch (or, on an existing pull request, to that pull request's branch); cannot
  approve or merge its own pull request; the person who asked for it cannot approve it either; and Actions workflows
  wait for a person with write access to approve them
  ([risks and mitigations](https://raw.githubusercontent.com/github/docs/main/content/copilot/concepts/security-governance-and-network-settings/risks-and-mitigations.md)).
  Paid through plan credits
  ([billing](https://raw.githubusercontent.com/github/docs/main/content/copilot/concepts/billing-and-usage/individuals/billing.md)).
  Of everything read, its rule against self-approval is closest to this kit's.
- **Devin:** works in cloud machines and delivers pull requests; its documentation recommends branch protection
  "before Devin can merge changes", which implies it can merge where nothing stops it
  ([GitHub](https://docs.devin.ai/integrations/gh.md)); plans from free to $200 a month
  ([billing](https://docs.devin.ai/admin/billing/self-serve.md)).
- **Cursor Cloud Agents:** each agent in its own isolated virtual machine in Cursor's cloud, with configurable secrets
  and network; the agent opens a pull request for a person to review
  ([security](https://cursor.com/docs/cloud-agent/security.md)).
- **Kiro:** spec-driven, with an approval gate at each phase of a feature spec
  ([feature specs](https://kiro.dev/docs/specs/feature-specs.md)); in its cloud sandbox the agent opens a pull request
  at the end ([how it works](https://kiro.dev/docs/how-kiro-works.md)). Its hooks can gate or block a tool call before
  it runs ([hooks](https://kiro.dev/docs/hooks.md)): enforcement by code, the kind this kit relies on.
- **Claude Code:** not open source ([LICENSE](https://raw.githubusercontent.com/anthropics/claude-code/main/LICENSE.md));
  a subscription or an API key ([overview](https://code.claude.com/docs/en/overview.md)). It is one of the two tools
  this kit drives.
- OpenAI's Codex cloud and Factory's Droids were not checked: their documentation could not be reached.

## Working on a large existing project

Four questions a team bringing a large existing project asks. Each row comes from the product's own page, read on
**26 November 2026** and linked. A blank answer means the page read did not say.

### Understanding a codebase too large to read whole

Most products give the agent instruction files that people or a model write. Two keep a map or index of the code's
structure built by a program, and one has a model write a wiki of it.

| Product | What its own page says |
|---|---|
| This kit | A code map computed by a program from one commit: some languages read and the rest only counted ([the list](EXISTING-PROJECTS.md#1-what-the-kit-reads-and-what-it-only-counts)); static imports, never callers. Each agent that writes gets its task's slice ([LARGE-PROJECTS.md](LARGE-PROJECTS.md)). |
| Aider | A repository map computed from the code: a graph ranking over files and their dependencies, fitted to a token budget ([repo map](https://raw.githubusercontent.com/Aider-AI/aider/main/aider/website/docs/repomap.md)). |
| Metals (Scala) | Uses SemanticDB, and "Indexing happens during batch compilation in the build tool" ([project goals](https://github.com/scalameta/metals/blob/main/docs/contributors/project-goals.md)); a build server needs the SemanticDB compiler plugin ([new build tool](https://github.com/scalameta/metals/blob/main/docs/integrations/new-build-tool.md)); "Symbols are resolved according to the last successful compilation in the build tool" ([overview](https://github.com/scalameta/metals/blob/main/docs/editors/overview.md)). |
| Devin | DeepWiki "automatically indexes your repos and produces wikis with architecture diagrams, links to sources, and summaries", at most 30 pages (80 on enterprise) ([DeepWiki](https://docs.devin.ai/work-with-devin/deepwiki.md)). Its auto-generated Knowledge should be reviewed "for (a) completeness and (b) accuracy" ([knowledge](https://docs.devin.ai/onboard-devin/knowledge-onboarding.md)). |
| Cursor | Rules in `.cursor/rules`, applied always, by description, by file pattern or by hand; "Keep rules under 500 lines" ([rules](https://cursor.com/docs/rules.md)). Search builds its index on your machine and "does not store embeddings of your codebase" ([search](https://cursor.com/docs/agent/tools/search.md)). |
| Kiro | Steering files in `.kiro/steering/`, included always, by file pattern, by hand or by description; it advises to "Test file references after restructuring" ([steering](https://kiro.dev/docs/steering.md)). |
| Claude Code | `CLAUDE.md` files, and rules under `.claude/rules/` that "only apply when Claude is working with files matching the specified patterns"; `/doctor prompt-audit` looks for "references to files or commands that don't exist" ([memory](https://code.claude.com/docs/en/memory.md)). |
| GitHub Copilot | `.github/copilot-instructions.md`, and path-specific `.instructions.md` files with `applyTo` patterns ([repository instructions](https://raw.githubusercontent.com/github/docs/main/content/copilot/how-tos/copilot-on-github/customize-copilot/add-custom-instructions/add-repository-instructions.md)). |
| OpenHands | `AGENTS.md` in the system prompt, and skills with `paths` rules "injected once per conversation when a matching file is read, edited, or created" ([skills](https://github.com/OpenHands/docs/blob/main/overview/skills.mdx)). |
| Cline | Rules with `paths` patterns ([rules](https://github.com/cline/cline/blob/main/docs/customization/cline-rules.mdx)); the memory bank is "a documentation methodology" of files the model writes ([memory bank](https://github.com/cline/cline/blob/main/docs/best-practices/memory-bank.mdx)). |
| Spec Kit | Setting it up "does not rewrite your application or infer specifications for existing behavior"; "The codebase remains implementation context" ([existing projects](https://raw.githubusercontent.com/github/spec-kit/main/docs/how-to/existing-projects.md)). |
| OpenSpec | "You write specs only for what you're about to change"; back-filled specs "go stale, because nothing forces them to track reality" ([existing projects](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/docs/existing-projects.md)). |
| BMAD-METHOD | Its `bmad-document-project` workflow is deprecated; its replacement writes a small block of agent instructions and "checks every path a line names" ([project context](https://github.com/bmad-code-org/BMAD-METHOD/blob/main/docs/existing-codebases/set-and-maintain-project-context.md)). |

OpenAI Codex CLI's own page on `AGENTS.md` could not be opened: its repository points to a documentation site that
could not be reached. Its source reads every `AGENTS.md` from the project root down to the working directory
([agents_md.rs](https://raw.githubusercontent.com/openai/codex/main/codex-rs/core/src/agents_md.rs)).

**Where the kit is behind.** A compiler-grade index exists for Scala (Metals, through SemanticDB) and resolves what
rules cannot: implicits, inferred calls, overloads. The kit uses no compiler's index for any language; it reads Python
with Python's own parser and some other languages by rules, and only counts the rest
([the list](EXISTING-PROJECTS.md#1-what-the-kit-reads-and-what-it-only-counts)). On a large public Scala and Java project its rules
followed 94.6% of the project's own Scala imports and 88.9% of its Java imports
([what was measured](LARGE-PROJECTS.md#a-large-public-scala-and-java-project)); a name declared in more than one module
goes to the module the build files say, or to each candidate marked "may", not yet measured again.

### From a requirement to a spec grounded in the code

| Product | What its own page says |
|---|---|
| This kit | The plan check refuses a task that names a path matching no file, or covers more existing code than one builder can read ([LARGE-PROJECTS.md](LARGE-PROJECTS.md#what-the-plan-check-refuses-and-why)). A spec's contract has a design part naming what it changes, adds and follows. When the map is in use, the merge job refuses a spec that cites, under Changes or Follows, a file or name not in `main`'s code map, and gives the nearest real name; for a language the map only counts it says it cannot tell and refuses nothing (`scripts/sfk/mergejob.py`, `spec_code_problems`; `tests/test_spec_map.py`). Built and tested only against stand-ins; the first real project is next. |
| Spec Kit | `/speckit.analyze` is "read-only" and checks spec, plan and tasks against each other, flagging "Tasks referencing files or components not defined in spec/plan" ([analyze](https://raw.githubusercontent.com/github/spec-kit/main/templates/commands/analyze.md)). `/speckit.converge` "Assesses the codebase against the feature's spec, plan, and tasks" and only adds tasks ([agentic SDD](https://raw.githubusercontent.com/github/spec-kit/main/docs/reference/agentic-sdd.md)). |
| OpenSpec | `/opsx:verify` "Searches codebase for implementation evidence" and "Does not block archive, but surfaces issues"; at archive the delta specs merge into the main specs ([commands](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/docs/commands.md)). `openspec validate` checks structure ([CLI](https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/docs/cli.md)). |
| Kiro | A design-first spec "starts with a technical design or system architecture and derives feasible requirements from it" ([design first](https://kiro.dev/docs/specs/feature-specs/tech-design-first.md)); **Sync Files** creates tasks for new requirements and marks tasks already done in the code ([spec practices](https://kiro.dev/docs/specs/best-practices.md)). |

In the other products read, a program that refuses a spec because it cites a file or name that does not exist in
the code was not found: their checks are instructions to the model, and they report rather than refuse. The kit has
such a program, and it covers only the languages its map reads; it has been tested only against stand-ins.

### Memory between runs

| Product | What its own page says |
|---|---|
| This kit | Lessons, and notes about the code tied to files and to a commit, kept on `main` and landed only with the owner's approval. A note is refused if it names a path not there at its commit; one whose file has changed since says so, and one whose file is gone is left out (`scripts/sfk/notes.py`). |
| Anthropic | A progress file "alongside the git history" lets a fresh context "quickly understand the state of work"; features are kept as JSON because "the model is less likely to inappropriately change or overwrite JSON files" ([long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). |
| Claude Code | `CLAUDE.md` and auto memory "carry knowledge across sessions"; auto memory loads "the first 200 lines or 25KB" and is "machine-local"; both are "context", not "enforced configuration" ([memory](https://code.claude.com/docs/en/memory.md)). |
| Cline | The memory bank: "my memory resets completely between sessions", so the model reads all its files at the start of every task ([memory bank](https://github.com/cline/cline/blob/main/docs/best-practices/memory-bank.mdx)). |

OpenAI Codex's own page on memory could not be opened.

### How many agents run, and what holds them

| Product | What its own page says |
|---|---|
| This kit | As many agents as cards wait, up to `parallel` (2 by default) and fewer when the computer's free memory or a usage limit says so, each in its own worktree, within a memory, CPU and disk budget per agent; an agent run is stopped after `agent_timeout_minutes`; three attempts per side of a card. A day's limit of use per model family, in the tokens or minutes its tools report (`day_limit_tokens`, `day_limit_minutes`), starts no new run of that family once reached ([SETTINGS.md](SETTINGS.md)). No limit in money: a spend alert in the cloud template tells the owner after the money is spent ([fault 12](FAULTS.md#12-cost-that-runs-away)). |
| Claude Code | "Background subagents run concurrently", up to three layers deep, each bounded by `maxTurns` ([subagents](https://code.claude.com/docs/en/sub-agents.md)). Agent teams are experimental; "There's no hard limit on the number of teammates" ([agent teams](https://code.claude.com/docs/en/agent-teams.md)). |
| Archon | Each run in its own worktree; `capacity` sets how many runs hold a resource at once ([triggers](https://raw.githubusercontent.com/coleam00/Archon/main/packages/docs-web/src/content/docs/guides/workflow-triggers.md)); its build queue has a "capacity of 10" by default ([SDLC operations](https://raw.githubusercontent.com/coleam00/Archon/main/packages/docs-web/src/content/docs/guides/sdlc-operations.md)). |
| Cursor | "You can run as many agents as you want in parallel", each in an isolated VM; you are asked to "set a spend limit when you first start using them" ([cloud agents](https://cursor.com/docs/cloud-agent.md)). |
| Devin | Several sessions at once, each "on its own machine" ([advanced capabilities](https://docs.devin.ai/work-with-devin/advanced-capabilities)); budgets and per-user limits block new work once reached ([usage policies](https://docs.devin.ai/enterprise/features/usage-policies.md)). |
| GitHub Copilot | One pull request per task; a session on Actions has "a maximum execution time of 59 minutes" ([Copilot on GitHub](https://raw.githubusercontent.com/github/docs/main/content/copilot/concepts/copilot-surfaces/copilot-on-github.md)). |
| OpenHands | One sandbox per conversation or several sharing one; "Grouping is a placement rule, not a resource scheduler"; a running session is force-paused after 12 hours ([conversations and sandboxes](https://raw.githubusercontent.com/OpenHands/docs/main/enterprise/conversations-and-sandboxes.mdx)); `MAX_BUDGET_PER_TASK` caps spend per task, 0 meaning no limit ([environment variables](https://raw.githubusercontent.com/OpenHands/docs/main/openhands/usage/environment-variables.mdx)). |

**Where the kit is behind.** Cursor, Devin and OpenHands can stop work at a limit in money; the kit cannot, because
it cannot see what a run costs on a subscription. Its day's limit counts what the tools report, tokens or minutes, not
what is charged. The cloud products run as many agents as you pay for; the kit's runner
runs on one machine.

## Where this kit stands

Each line names the dimension and the evidence; the kit's side is in [FAULTS.md](FAULTS.md).

- **Tests first, judged apart.** No project read makes acceptance tests that fail before the build a rule held by
  code and judges them with a script the builder cannot change. Spec Kit states it as a method; BMAD offers it as an
  option. The kit's side: [FAULTS.md, fault 4](FAULTS.md#4-a-test-that-cannot-fail-or-a-pass-claimed-without-proof).
- **Second model family.** None requires it; BMAD, OpenCode, Cline and the frameworks allow it, and OpenHands has a
  separate critic model. The kit asks for it by design on risky builds, and still allows one family on both sides
  after an explicit yes at set-up ([fault 6](FAULTS.md#6-one-model-family-checks-itself)).
- **No self-landing.** Copilot's hosted agent enforces it on GitHub's side, and Kiro's and Cline's hooks can block
  tool calls; the open-source projects otherwise leave it to your permissions and branch protection. The kit refuses it in its own code and sets branch protection
  ([fault 1](FAULTS.md#1-an-agent-approves-or-lands-its-own-work)), but in practice mode a determined agent can get
  past the guard.
- **Release and rollback.** None of the open-source projects stages, verifies or rolls back the software it builds.
  The kit does ([fault 10](FAULTS.md#10-a-broken-release-stays-live)); it has never done so against a real deployment.
- **Cost model.** In practice mode the kit runs on two subscriptions you already have, with no API keys and no hosted
  minutes. In real mode it runs on the same sign-ins, with agents in a container each holding only its own tool's; an API key through the relay is an option and is metered
  ([fault 12](FAULTS.md#12-cost-that-runs-away)). Codex CLI, OpenCode, Cline, Goose and OpenHands can also run on a
  subscription sign-in; mini-swe-agent and the frameworks use API keys or local models.
- **A large codebase.** The kit computes a map of the code from one commit (`scripts/codemap/builder.py`, `build`).
  Each spec writer, re-cut and builder gets the slice of it for its task (`scripts/sfk/agents.py`, `map_section`); the
  plan check notes how much existing code each task covers and refuses one over `map_task_lines`
  (`scripts/sfk/codemap.py`, `plan_problems`); the reviewer of a build is shown who imports the files it changed
  ([LARGE-PROJECTS.md](LARGE-PROJECTS.md)). Aider's repository map lists the most referenced classes and functions with
  their signatures, ranked over the graph of files and fitted to a token budget, and is sent with every change request
  ([repo map](https://github.com/Aider-AI/aider/blob/main/aider/website/docs/repomap.md)). The kit's map follows static
  imports only, never callers; it reads some languages and only counts the rest
  ([the list](EXISTING-PROJECTS.md#1-what-the-kit-reads-and-what-it-only-counts)); it has been measured on one private
  large project and used on none, while Aider's is part of a tool with about 50,000 GitHub stars.
- **Behind on:** real-world use, community, benchmarks, model choice (two tools; no local models), hosts (GitHub
  only), a graphical interface, a sandbox proven on real machines, and use of its code map on real projects (measured
  on one, used on none), a compiler's index for any language, a limit in money, and runners on more than one machine.

## The kit's own answers

| Dimension | Kilburn |
|---|---|
| Who approves | The owner, on the status page, with a record for one exact version of each change; a new commit voids it ([fault 3](FAULTS.md#3-an-approval-outlives-the-code-it-approved)). The page's buttons and the approval function have not been run in a real cloud account. |
| Second model family | By design, risky builds are reviewed by the other family; plain builds are checked by the family that built them, under another account; one family on both sides is allowed after an explicit yes at set-up ([fault 6](FAULTS.md#6-one-model-family-checks-itself)). |
| Tests first, judged apart | The spec lands acceptance tests that must fail before the code exists; a build may not change them; a script judges, with rules read from `main` ([fault 4](FAULTS.md#4-a-test-that-cannot-fail-or-a-pass-claimed-without-proof)). |
| No self-landing | Agents may not push to `main` or merge; only the checks machine lands, on the owner's record ([fault 1](FAULTS.md#1-an-agent-approves-or-lands-its-own-work)). |
| Release and rollback | Staging and verify after each landing when a staging command is set; production only to a verified version on the owner's record; rollback by itself when safe ([fault 10](FAULTS.md#10-a-broken-release-stays-live)). |
| Non-technical owner | The aim: the owner talks to a planning chat and presses buttons on a page. The first hour still has the owner run a few commands and merge one pull request ([FIRST_HOUR.md](FIRST_HOUR.md)). Not yet tried by one. |
| Cost model | Practice mode: two model tools on subscriptions the owner already has, no API keys. Real mode: the same sign-ins inside each agent's container; the option of the relay with `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` is metered API use. No GitHub Actions minutes in either. An optional machine in the owner's own cloud account costs what that account charges. |
| Large codebase | A code map computed from one commit: each agent that writes gets the slice for its task, the plan check refuses a task over its limit in lines of code (`map_task_lines`, 20,000 by default), and the reviewer sees who imports the changed files ([LARGE-PROJECTS.md](LARGE-PROJECTS.md)). Static imports only, never callers; some languages read, the rest only counted; measured on one private project, used on none. |
| Existing project | Observe mode beside the old process, then a step-by-step cut-over ([fault 17](FAULTS.md#17-adopting-a-project-breaks-what-works)). Walked only on a copy, in simulation. |
| Secrets | An allowlisted agent environment with no service secret; graded commands get no token; the model tool's own sign-in still reaches the agent ([fault 9](FAULTS.md#9-a-secret-reaches-an-agent-a-log-the-page-or-main)). |
| Where state lives | GitHub (cards, pull requests, checks, comments), `main`, and the owner's approval record store. |
| Licence | Apache 2.0 ([LICENSE](../LICENSE)). |
| Maturity | Beta; not yet run on a real project, no users, no benchmark; built with one family of models checking itself; two model tools; GitHub only. |

## When to use something else

- **For a real project today.** Kilburn is in beta and its first real run is next, so start on a practice project; for
  work that cannot wait, use a mature tool.
- **When a developer is at the keyboard.** For pairing with an agent on code you read yourself, a command-line or
  IDE agent (OpenCode, Codex CLI, Cline, Goose) is faster and simpler; this kit's gates are made for an owner who does
  not read the code.
- **When you want a hosted service.** Copilot's cloud agent, Devin, Cursor or Kiro need no machine of yours and are
  used at scale.
- **When you need a model or host this kit does not drive.** Local models, a provider other than the two, or GitLab
  and Bitbucket: OpenHands, OpenCode, Goose or Cline.
- **When you want a written method more than enforcement.** Spec Kit, OpenSpec or BMAD add structure to the agent you
  already use, with far less to set up.
- **When you are building agents, not software.** LangGraph, CrewAI or Microsoft Agent Framework.
- **When you want benchmark evidence.** OpenHands and mini-swe-agent publish results; this kit has none.

## Limits

Each row about another project is what its own published files said on the date this page gives, and may have changed
since; each row about Kilburn is tested only against stand-ins. [Where this kit stands](#where-this-kit-stands) says
what Kilburn does not do yet, and [the README's project status](../README.md#project-status) says it in full.

## See also

- [Why it works](WHY_IT_WORKS.md): the published practices behind Kilburn's rules.
- [Positioning](POSITIONING.md): the problems Kilburn answers and what it does about each.
- [How it works](HOW-IT-WORKS.md): every step of the pipeline.
