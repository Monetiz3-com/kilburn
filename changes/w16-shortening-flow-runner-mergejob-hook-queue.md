# Shorter, same behaviour: one `alive`, dedupes and helpers used once folded in

`common.alive(pid, group)` replaces three copies of the same signal probe (runner, adapters, budget); in `mergejob` the
four reads of what the risk table lacks and the two refusal exits are one function each; single-use helpers (the status
pick in `flow`, the choice line, the void comment, the template-wave test, the closed-by-hand test, the stdlib/dependency
name test, the first failing line, the error-wait text, the acceptance-helper test, the literal-query test) are folded
into their one caller; long docstrings in `flow` say the same in fewer lines. No test was changed or loosened.
