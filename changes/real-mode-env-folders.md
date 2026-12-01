### Fixed
- A model tool's sign-in folder variable (for example the one that moves a tool's home) never enters an agent's container as a host path: each container gets only its own tool's variable, pointing at the run's own copy. Set-up is held, by a test, to ask nothing about how the model tools reach their service.
