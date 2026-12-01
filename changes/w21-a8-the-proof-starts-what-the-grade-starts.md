### Fixed
- Set-up's proof of the gate starts exactly the servers a grade starts: `gate_servers` and the servers each gate names
  for itself. It no longer also starts `agent_servers`, which no grade starts, so a gate whose tests lean on a server
  only an agent is given is not proved (and the proof says that the tests could not reach the services they need) rather
  than passed in set-up and failed in every grade.
