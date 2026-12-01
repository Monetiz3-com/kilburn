### Changed
- `agent_deny` starts empty: it only adds the project's own entries to the kit's list, which always applies.
- Three settings hold the limits of the computer check for a chat: `chat_max_instruction_files` (3), `chat_max_hooks` (0)
  and `chat_max_allow_rules` (20), each a whole number, in the settings page.
