# A failure a flaky tool makes on its own is never "the same failure"

The rule that moves a card up when the same first failing line comes twice now goes through one function, `flow.signature`.
A timeout, a rate limit or a network error has no signature, so it can never be taken for the same failure twice.
