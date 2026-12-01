# The stand-alone merge-job loop and `lander_kind` are removed (X2, wave 15)

The machine pass (`factory machine`, `--loop`) is the one lander, on the machine or on this computer. Removed:
`mergejob.loop`, `merge-job --once/--dry-run/--interval`, `lander_kind`, `lander_refusal` and their checks (there is
nothing left to choose between; the lander lock stays, so two machine passes never overlap). `factory merge-job --clear`
stays as the owner's way to lift the halt a tree mismatch sets, because the owner-facing words name it; run with
nothing else it says the loop is gone. The quick start runs `machine --loop` for the second terminal. What an owner
loses: a second way to run the lander beside the machine. The lander tests that needed a second lander are removed.
