The plan and cost commands of an infrastructure change ran the change's own code as the machine's user, with the
infra-plan secrets in the process environment. They now run behind the operator's container wrapper, in a checkout of the
head, with an environment that is built (a short list, the run's home, the plan environment's own secrets and the plan's
path, passed with `env -i`) and never the parent's. With no wrapper (in real work or in practice) or a wrapper that is too
wide, nothing of the change runs and the status of the plan says why and what the owner can set. New setting
`infra_providers` (the providers the owner allows beyond the built-in ones, read by the lint). The kept plans under
`.factory/infra/` are ignored by git.
