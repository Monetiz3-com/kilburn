`factory protect` now reads what each rule of a repository ruleset asks for, not only that it exists: the pull-request
rule must ask for at least one approval with stale approvals dismissed or the last push approved, and the checks the
rules name are compared with the factory's, so a ruleset that names other checks or asks for no approval is listed as
lacking and refuses `--apply`; a rule whose settings cannot be read counts as lacking. Required linear history is a
blocker only when the repository has squash merging switched off (the factory lands by squash merge); otherwise it is
a note. The shape of the rules answer is still to be confirmed on a real repository (docs/REAL-RUN.md).
