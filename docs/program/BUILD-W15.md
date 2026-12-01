# Build wave 15: smaller, and the same

This is a plan, as of 26 November 2026, for wave 15 of Kilburn's own build; status: built in the second landing. It is kept as written; what is true now is in the [PRD](PRD.md) and the [build ledger](BUILD-LEDGER.md).

The kit was about 11,000 lines, fell to 16,700 from a peak of 19,400 when its unused second engine was removed, and
has grown again to nearly 19,000 with the guards that waves 11 to 14 demanded. Every line has to be read, tested and
kept safe by whoever maintains it, and the owner asked for a factory that is not messy. This wave makes it smaller
without changing what it does. It runs after the fixes of waves 12 to 14 have passed review and before the go-ahead
rounds.

## X1. The ceiling only falls

- **What:** the size of the kit's code has a ceiling stated in the contribution rules and held by a test. The test
  fails above the ceiling, and fails if the ceiling is raised without a second line that records who decided and why.
  After this wave the ceiling is lowered to what the wave reached.
- **Done when:** raising the ceiling alone fails the test; lowering it passes.

## X2. The trimming pass

- **What the first look found:** almost nothing is dead. Code that no command reaches came to thirty lines. So the kit
  does not get smaller by sweeping; it gets smaller by removing whole features the agreed process does not use, and
  the first target of this task (a number) is withdrawn in favour of that rule.
- **What goes:** the kit's own merge train (a project being adopted lands by its own queue, in its own repository, and
  the factory hands nothing to it); the hosted grading and landing paths and every workflow template (the owner
  refuses hosted runs); the stand-alone merge-job loop (the machine loop is the one lander, on the machine or on this
  computer); and whatever only those used. One feature to a commit, the full suite and both walks green after each,
  the attack tests untouched, and each commit says what an owner loses, if anything.
- **What stays, by ruling:** the credential relay and the container (real mode rests on them); adoption and the
  cut-over; the change notes, the wave report, the flow table, health, learning and the agents' budgets.
- **Then:** a list of what is left, module by module, each with the step of the agreed process that needs it; anything
  with no step is ruled on. The ceiling is lowered to what is left.
- **Done when:** the size test passes below the ceiling; every test of waves 2 to 14 still passes; the list exists and
  every module on it names its step.

## X3. The tests run in a time people will wait for

- **What:** the full suite takes about fifteen minutes, so builders skip it or run it before a merge, not after, which
  is how a red head was pushed twice. The suite is split by a marker into a fast set (under three minutes, everything
  except the end-to-end walk's removal cases and the slowest real-repository tests) that runs before every push, and
  the full set that runs before a landing and in every go-ahead round. The fast set still includes one whole walk.
- **Done when:** the fast set runs under three minutes on this kind of machine and fails for every attack test; the
  full set is unchanged in what it covers; the contribution rules say which to run when.
