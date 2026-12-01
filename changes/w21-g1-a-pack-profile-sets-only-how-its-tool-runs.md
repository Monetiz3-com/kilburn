A pack's gate profile sets only how its own tool runs and reports: `all_cmd`, `fixtures`, `test_roots`, and the settings
`acceptance_test_cmd`, `acceptance_norun_patterns` and `acceptance_ran_patterns`. What is tested and how code is judged
(`acceptance_tests`, `suffixes`, `reads`, `source_roots`, `imports`, `package`, `passing_test`, `stub`) is the kit's
profile or the gate's paths, so `factory pack check` names each such key and the gate drops it. A pack profile may not
carry the name of a kit profile (the kit's is the one read). Nothing a pack brings runs before the owner approves it.
