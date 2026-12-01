### Changed
- A runner that dies (a power cut, `kill -9`) no longer leaves its agents running for good. Every agent process group
  and container is written down under `.factory/agents/` when it starts and struck out when it ends. The next runner,
  before its first tick, ends what a gone runner left, says in one line how many, and stops with a plain message if one
  cannot be ended, so no card gets a new run beside an old one. A group is only signalled while its leader is the process written down; an entry written before the computer last started is
  dropped without a signal. The page's line about agents now says when it was worked out, and THREAT_MODEL.md says what
  the git lock covers, what a limit hit lowers the agents to, and that two runners for one project are not supported.
