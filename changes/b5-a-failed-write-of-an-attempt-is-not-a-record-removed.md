# A failed write of the attempt is a retry, not "part of this card's record was removed"

The runner writes "attempt +1" on a card before it starts an agent. When that one write failed (a 502 from GitHub), the
runner still wrote the void line for an attempt it had not recorded, so the next tick read its own record as tampered with
and handed the card to a person. The attempt is now remembered as recorded only once the write succeeded: the tick says it
could not start the agent, and the next tick starts it. A write that was made and whose reply was lost counts one attempt
and the card still goes on. A test through the runner's tick holds both.
