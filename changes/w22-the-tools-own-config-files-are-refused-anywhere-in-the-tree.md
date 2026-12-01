# The tool's own config files are refused anywhere in the tree

The infrastructure lint read only the files under `infra_dir`, but the tool also reads its own configuration
(`.terraformrc`, `.tofurc`, `terraform.rc`) from where it runs, and a `provider_installation` block with `dev_overrides`
there makes it run a binary of the change's own as an allowed provider. A file of one of those three names, anywhere in
the tree (the `.git` folder aside) and a link with that name too, is now refused with its path and the reason. The lint
reads nothing more of it and starts nothing. `tests/test_w22_infra_lint_cli_config.py` holds each name at the root and
deep in the tree, a root config with a provider binary beside it, a link, and the `.git` folder; each of the four rules
was shown failing when taken out.
