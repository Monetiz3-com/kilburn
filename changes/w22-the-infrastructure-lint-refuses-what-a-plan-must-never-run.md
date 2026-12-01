# The infrastructure lint refuses what a plan must never run or fetch

`scripts/infra/lint.py` reads the `.tf` files of the project's infrastructure folder (`infra_dir`, default `infra`)
before any plan and refuses, with the file, the line and the plain reason: a `local-exec` or `remote-exec` provisioner,
the `external` and `http` data sources, a provider or module that is not pinned to one exact version (a range, a branch,
`latest`, none), a module from a path outside the repository, and a state place (a `backend` or `cloud` block) that is
not the one the owner set (`infra_backend`, written `s3://bucket/key`). A comment is not read as code, a configuration in a form the lint does not read (JSON, `.tofu`) and a file that is a
link are refused and never read, and nothing here starts a program: a test fails when a file under `scripts/infra`
imports `subprocess` or calls `os.system` or `os.popen`. Each rule has its own test and each is shown failing when the
rule is removed (`tests/test_w22_infra_lint.py`).

Which rule each test removal proves (for the reviewer): taking out the `provisioner` rule fails the local-exec and
remote-exec test and the sorted-list test; the `data` rule, the external and http test and the sorted-list test; the
provider rule (`required_providers`), the exact-version test for providers; the module rule (`source_problem`), the
registry, git, URL and path tests; the `backend` and `cloud` rule, the state-place test; the rule on the forms read
(`.tf` only), the JSON and `.tofu` test; the use of `tree_read`, the link test (a link read with `open()` returns the
host file's text).
