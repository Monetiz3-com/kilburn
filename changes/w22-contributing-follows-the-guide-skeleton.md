# CONTRIBUTING follows the guide skeleton

`CONTRIBUTING.md` now opens with the product's header line and says in two sentences who it is for, then follows the
standard's guide skeleton: "Before you start", four numbered steps (keep to the rules, run the checks, push the commit,
describe the change), each with the exact command and what you should see, then "If something goes wrong" and "Next".
Rule 5 and the ceiling lines are kept as they were, in step 1, with one word changed: the wrapper that `scripts/infra/`
probes is "the owner's", not "an operator's", the word the standard refuses. The page is held to its standard by
`tests/test_doc_structure.py` and its header line by `tests/test_doc_positioning.py`.
