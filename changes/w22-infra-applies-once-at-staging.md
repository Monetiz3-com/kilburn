The kit applies infrastructure once, at the step before staging, to the one account `infra_apply_cmd` names; it does not
apply it again at production, so a plan made against one state is never applied to another account unreviewed. A project
with a separate production account runs that through its own `production_cmd`. The variable FACTORY_INFRA_TARGET and the
`factory/infra-apply-production` status are gone. `docs/SETTINGS.md`, the page and `docs/REAL-RUN.md` item 57 say so.
