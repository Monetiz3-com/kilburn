The infrastructure plan and apply honour the owner's controls, the apply never waits in silence, and the owner is told
how staging and production differ. While the owner has paused the team, no plan (drift check included) and no apply
runs, and the release pass waits for the newest version whose apply is still to do; resumed, the next pass goes on. The
plan on the page now offers `hold` beside `approve`: a held plan is not applied until the owner approves it again. The
kit has no control that names the infrastructure alone. The settings check refuses `infra_apply_cmd` with no
`staging_cmd`, for the apply is a step of the release before staging. `docs/SETTINGS.md` and the page say that
FACTORY_INFRA_TARGET (`staging` or `production`) tells the two applies apart.
