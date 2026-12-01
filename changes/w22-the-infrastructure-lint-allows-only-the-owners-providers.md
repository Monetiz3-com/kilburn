# The infrastructure lint allows only the owner's providers and refuses plugin folders and binaries

`scripts/infra/lint.py` gains four rules for the project's infrastructure folder (`infra_dir`). A provider whose
`source` is not one of the two the kit names (`hashicorp/aws`, `cloudflare/cloudflare`) or on the owner's list (the new
setting `infra_allowed_sources`, a list of text, empty by default, from main, written as the source is in
`required_providers`; the registry host in front is ignored) is refused, and the refusal names the setting. A `terraform.d` or `.terraform` folder is refused and not walked into, because the tool runs
the plugins and modules it holds without the lint seeing them. Any file with a NUL byte, whatever its name, is refused as
a binary nothing can read. Each refusal names the file, the line and the reason.

Two faults are fixed. The common one-line form `aws = { source = "hashicorp/aws", version = "5.0.0" }` was refused for
want of a version, because the version was only found at the start of a line; it passes now. And a block with several
providers named only the first offending one; every offending provider is named now.

`tests/test_w22_infra_lint_round2.py` holds a test for each, and each was shown failing with its rule removed: the
line-start anchor put back, the allow-list check taken out, the built-in names emptied, the folder names emptied, the binary check turned off, and
the naming of every provider cut back to the first. `tests/test_w22_infra_lint.py` now names the allowed providers in
its settings, and `tests/test_w22_infra_sources_setting.py` holds the setting's kind.
