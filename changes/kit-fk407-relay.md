### Added
- Sandbox adapter and reference container runner (FK-406, `sandbox.runtime: docker` or `podman`): each agent runs in
  a container with an unprivileged user, no network but the relay (model calls, and an HTTPS proxy limited to
  `sandbox.network_allow`), only a fresh copy of its worktree mounted (never the project root, a sibling worktree,
  the store or the kit), every capability dropped, a read-only root and CPU, memory, process and disk limits.
  `doctor` prints the isolation level.
- Credential relay (FK-407, `relay: true`): tokens and model keys stay with the runner. Each agent run gets its own
  unix socket; push (to its own `task/<id>` branch only, copied through a repository the agent cannot reach), PR,
  review (of its own card only), GitHub reads, store commands and model calls go through it, stamped with the card
  and role the runner gave it. An agent id or role in a request is ignored. `doctor` reports the relay.
