### Changed
- When the chat has said which tool it is (a new setting, `chat_family`), the runner no longer starts the plan checker
  on that same family unless the owner allowed one family on both sides: it says which family wrote the plan and which
  would have judged it, and starts nothing.
