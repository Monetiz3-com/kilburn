### Changed
- The owner's approval has three honest strengths. On the machine path it is signed, and with no key every record is
  refused ("no key: no approval can be believed"; `doctor` reports a problem); the key's path is absolute and outside the
  repository. On the owner's own computer it is protected by the sandbox when the agents run in a container that never mounts
  the approval folder; with no sandbox the agents run as the owner and the approval is practice strength: the page carries a
  standing first-screen line saying so, each local record is marked practice, and `doctor` reports a problem unless the
  config says `mode: practice`, which set-up writes only when the owner answers `practice` to where the checks run.
- A command that names the approvals folder (a Python or Perl write, a copy) is refused by the agents' guard, as defence in
  depth; the protection itself is the sandbox.
