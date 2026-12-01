### Fixed
- Set-up's proof of the gate starts the servers each gate names for itself (before, only `gate_servers` and
  `agent_servers`), so a gate whose tests need their own server can be proved. Adoption's list of the tests to keep is
  made with the servers the gate has, as the gate's own two runs are, and says plainly when they did not start.
