# An outside module must come from a publisher the owner listed

The infrastructure lint pinned a module to one exact version but let it come from anyone, so an exact-pinned module
from an unknown registry namespace or git organisation passed, though the tool downloads it at init and it can hold
provisioners, the `external` data source or providers of its own, none of which the lint reads. A module from outside
the project is now refused unless its registry namespace, or its git host and organisation, starts (at a whole part)
with an entry of the owner's `infra_allowed_sources`, the list that already allows providers; a module inside `infra_dir`
needs no entry, and the pin is still asked for first. `tests/test_w22_infra_lint_modules.py` holds the registry and git
cases, the owner's list, whole parts, the local module and the order of the two checks; each rule was shown failing when
taken out. Not done: a provider used only by the name of a resource, with no `required_providers`, is still not
checked; the tool resolves it to the `hashicorp` namespace.
