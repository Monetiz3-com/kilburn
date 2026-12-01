# The infrastructure lint reads every module a plan runs

Two ways to put a `local-exec` where a plan runs it had passed the lint: a module in the repository but outside the
infrastructure folder (`source = "../tools/m"`, whose files the lint never read), and a link to a folder inside it
(`infra/mods` pointing elsewhere, which the walk did not follow and the tool does). A local module must now lie inside
`infra_dir`, where every file is read, and any link under `infra_dir`, of a file or of a folder, is refused and never
followed. Each has its own test, each seen failing when its rule is removed (`tests/test_w22_infra_lint.py`).
