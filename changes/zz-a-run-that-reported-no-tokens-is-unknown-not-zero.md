# A run whose tool reported no tokens is recorded as unknown, not zero

- A run's use on its card says `Factory use: claude unknown tokens 3.0 min` when the tool reported no token count, instead of `0 tokens`. A run that reported zero still says zero, and the old lines are read as before.
- A day's limit counts unknown tokens as nothing to a token limit, so the run's minutes hold it, as before.
- A card's cost in the wave report says `12,000 tokens + unknown` when some of its runs reported none, `tokens unknown` when none did, and `tokens not reported` when no run left a record.
- A card from before this change that says `0 tokens` may be a run whose tool reported none; since then such a run says `unknown`.
- A family with a day limit in tokens only, whose tools reported no tokens in the last day, gets a line on the page: `claude's tool reported no tokens in 3 runs: a limit in tokens (day_limit_tokens) cannot hold it; a limit in minutes (day_limit_minutes) can`. `factory doctor` reads no GitHub, so it cannot say this.
