# A git module is pinned by a full commit id, and a refused module says how to allow it

A tag can be moved, so a git module pinned to a tag was still code the lint could not vouch for. The infrastructure lint
now accepts a git module only when its `ref` is a full commit id (40 hexadecimal digits), and says so in those words:
"a git module is pinned to a full commit id, not a tag or a branch". A module from outside the project that the owner did
not list is refused with the way to allow it: "the owner can list it in infra_allowed_sources, from main". An allowed registry module
still needs one exact version; a download of any other form (an archive, a bucket) and a registry on a host the owner did
not list stay refused. The `infra_allowed_sources` row of `docs/SETTINGS.md` says the list covers modules and the pins.
`tests/test_w22_infra_lint_modules.py` and `tests/test_w22_infra_lint.py` hold the cases (a tag, a short id, a branch, an
allowed module on a tag, another registry host, a zip); the commit-id rule and the download rule were each shown failing
when taken out.
