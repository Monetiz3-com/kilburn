# H2 round 6: the judging command runs without a shell, and may not start with a command-runner

Five rounds closed one more wrapper of the judging command (`||`, `;`, `|`, `&`, `sh -c`) and wrappers kept coming. The
rule is now structural. The judging command (`accept`) is run as its own words, with no shell, wherever the kit runs it
(the spec grade and its two stub runs, the build grade, the runner's gate, the parent's accept after its children
land), so no shell word in it means anything; and its first word must be the project's own test runner (the words of `acceptance_test_cmd` before `{path}`, or
`python3 -m unittest`, `python3 -m pytest`, `pytest`), so any other program (`env`, `xargs`, `timeout`, `awk`, `find`, a
git alias, an interpreter with code) is refused, and no word anywhere in the line may be an option that gives code to run (`-c`, `-e`, `-E`, `--eval`,
`--command`, `-exec`, or one of them joined to its value). The refusal says to give the test
runner's own command. The lexer that looked for "another way to pass" is gone. The real guard is unchanged: the build
runs every acceptance test the spec added, itself. Of the 122 `accept` values the kit's tests, docs and examples hold,
2 needed a shell (one in `test_setup`, one in `test_audit_adopt`, which already passes); `tests/test_attacks_h2_round6.py`
drives every wrapped form of rounds 1 to 5 plus `env`, `xargs`, `nice`, `timeout`, `nohup`, a path to a shell,
`python3 -c`, `python3 -W ignore -c`, `perl -E`, `awk`, `node -p`, `find -exec`, `bash -lc`, a here-string and a command substitution through the spec grade, and the ordinary
`python3 -m unittest` and `pytest` commands are still accepted. Removing the runner rule fails nine of its cases;
putting `sh -c` back in `wrapped` fails the `||` and command-substitution cases.
