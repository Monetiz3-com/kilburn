### Added
- Outside services (`scripts/sfk/services.py`): `services` in the config lists, for each service, its name, what it is
  for, the environment it serves, the NAME of its secret and a command that checks the connection; `secret_cmd`
  (a command, with `{name}`) fetches a secret on the machine. `factory doctor` runs each check with only that
  service's secret in its environment and reports connected or not; what a check prints is scrubbed of the value and
  withheld whole when it looks like a secret. A missing secret is reported by name. `release_env(cfg, environment)`
  gives a release step the secrets of its own environment only, so a production service is absent from staging.
  No agent run is given a service's secret name: it is removed from the agent environment even when `agent_env` lists
  it. Set-up never asks for a secret; it prints the one command to run in the owner's own terminal (`secret_store_cmd`
  in the config, with `{name}`).
