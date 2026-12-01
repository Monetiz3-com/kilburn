# A git module source with two refs is refused

A git module source such as `...git?ref=<full commit id>&ref=main` named a commit first and a branch second. The tool
takes the first today, so it was pinned, but that rests on how the getter reads the address, not on the lint. A source
with more than one `ref=` is now refused whatever the first says, in the words that already ask for one full commit id.
`tests/test_w22_infra_lint_modules.py` holds both orders and fails when the rule is taken out.
