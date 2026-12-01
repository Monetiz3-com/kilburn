# Plugin mirror folders are refused anywhere in the tree

With the tool's home folder set to the checkout, the tool also reads plugin mirrors from there (`.terraform.d/plugins`,
`.local/share/terraform/plugins`, `.local/share/opentofu/plugins`), and a change could ship a provider in one of them.
The infrastructure lint now refuses these folders, and `terraform.d`, `.terraform` and `.terraform.d`, anywhere in the
tree (the `.git` folder aside), with the path and the reason, and does not read what is inside: a second hit from a file
in one would only repeat the first. The refusal of `terraform.d` and `.terraform` that stood under `infra_dir` now comes
from the same walk of the whole tree. `tests/test_w22_infra_lint_cli_config.py` holds each folder, a file inside that
must not add a second refusal, and the near names that are not mirrors; each name and each of the two walk rules was
shown failing when taken out.
