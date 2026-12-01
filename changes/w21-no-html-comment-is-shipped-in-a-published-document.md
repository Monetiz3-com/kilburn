### Changed
- A published document (the README, the threat model, the security policy, the contribution guide and `docs/*.md`)
  holds no HTML comment: nobody who reads the page sees it, and it ships all the same. `tests/test_published_words.py`
  refuses one outside a code span or a code block (the two marks of the table the flow command writes are allowed by
  name); a planted comment fails it. The missing-branch check of the commands that read main moved beside the core
  (`scripts/onboarding/setup.py`), 29 lines out of the core.
