### Fixed
- Set-up scans the one-sentence project description for a secret before anything is written (it went to the README in the settings pull request unscanned), and refuses with the same words as for any other answer.
- A GitHub login typed in set-up must be a login (letters, digits and dashes, up to 39, and `[bot]` for an app): a URL, an email, a repository name or punctuation is refused with the rule.
- `factory setup` is the owner's command: it refuses inside an agent's run and the guard on an agent's tools blocks it by name.
