# The flow

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

This page lists the steps of the flow in the numbers the owner agreed, each with the tests that prove it, for an
engineer or a maintainer checking what is built. The table below is written by `factory flow-table --write` from
`docs/flow-proof.json` and checked by `factory flow-table --check`: a step with no test reads "Not built", one with a
stated gap reads "Partly", and a test that is red counts for nothing, because `--check` and `--write` run the named
tests first. The Master PRD's "Built today" column is filled by the same script, so neither can say more than the tests
that passed.

Two model sides work on every card. The primary side plans, approves specs and reviews risky builds. The secondary
side writes specs, builds and checks. A check is not an approval: only the owner's record for an exact version lets a
card land. By default the primary side is Codex and the secondary side is Claude Code ([the glossary](HOW-IT-WORKS.md#glossary)); the settings `models.primary` and `models.secondary` name the tool of each side, and set-up asks which tool the chat is.

<!-- flow-table -->
| # | Step | Who | Does | Built today | Proven by |
|---|---|---|---|---|---|
| 0 | Set up | Owner; the primary side asks | Asks the set-up questions, writes the settings, writes a starter for a new project, proves the test gate, opens the settings pull request, makes the labels and the page issue, and prints what is left for the owner. | Built: 3 tests | `tests/test_wizard.py` test_answers_write_a_usable_config, `tests/test_gate_proof.py` test_a_gate_that_passes_and_catches_a_planted_fault_is_proved, `tests/test_setup_finish.py` test_a_complete_set_of_answers_ends_with_the_pull_request_open_labels_and_page_issue_made |
| 1a | Plan: requirement | Primary side; the owner answers | Asks in rounds until the requirement is clear; on existing code reads the as-is facts. The plan check refuses a plan with an open question. | Partly: 2 tests; not built: the conversation itself is a skill, not code | `tests/test_plan.py` test_an_open_question_is_named_with_file_and_line, `tests/test_adopt.py` test_what_landed_comes_from_task_lines_and_older_work_is_listed_once |
| 1b | Plan: PRD and architecture | Primary side; the other family checks | Writes the Master PRD with requirement ids, the architecture and the services; a plan pull request is checked and the owner approves that exact version. | Built: 3 tests | `tests/test_plan.py` test_a_finished_plan_passes, `tests/test_plan_whole.py` test_a_requirement_no_task_serves_is_refused_with_its_id, `tests/test_plan_card.py` test_the_checker_reads_a_clean_plan_and_the_owner_is_asked_to_approve_that_version |
| 1c | Plan: tasks | Primary side | Cuts the next wave into tasks with every field filled; the plan check refuses a task with no undo line, no size or too large a size. | Built: 2 tests | `tests/test_plan_whole.py` test_a_task_with_no_undo_or_no_must_not_or_no_size_is_refused, `tests/test_plan_whole.py` test_the_first_wave_is_the_first_one_the_queue_reads_and_every_wave_file_names_its_number |
| 2 | Spec | Secondary spec writer | Writes the spec pull request: manifest, contract and acceptance tests that fail by running; a risky task fills three more sections. | Built: 3 tests | `tests/test_setup.py` test_a_spec_pr_is_graded_as_a_spec, `tests/test_setup.py` test_the_spec_writer_runs_the_new_tests_before_pushing, `tests/test_agreed_points.py` test_a_risky_spec_with_an_empty_required_section_is_refused_by_the_grade |
| 3 | Spec check | Secondary side, as the reviewer account | Reads the exact version cold and posts one review that starts with its role. | Built: 1 test | `tests/test_flow.py` test_no_spec_pr_runs_the_writer_then_review_on_github_then_a_person_merges |
| 4 | Spec approval | Primary side; the owner when the risk table names the owner | Reviews the exact version of every spec in a project Kilburn set up (in a settings file written by hand in person mode, risky ones only, unless `spec_review` is `always`); an unreviewed spec never reads as approved. | Built: 2 tests | `tests/test_flow.py` test_a_spec_nobody_reviewed_never_reads_as_approved, `tests/test_flow.py` test_job_mode_always_reviews_the_spec_and_waits_for_the_merge_job |
| 5 | Queue | Script | Opens a card for each task whose dependencies have landed, up to the number of builders, never twice, never on the same files as a live card. | Built: 3 tests | `tests/test_queue.py` test_two_builders_five_tasks_the_third_waits_for_the_first, `tests/test_queue.py` test_running_it_twice_opens_nothing_new, `tests/test_queue.py` test_two_tasks_on_overlapping_paths_are_never_live_together |
| 6 | Dispatch | Script | Starts a free agent in its own worktree; the machine's budget limits how many run at once; a usage limit holds only its own side. | Built: 3 tests | `tests/test_runner.py` test_reviewers_run_in_the_pr_worktree_and_writers_in_their_branch_worktree, `tests/test_budget.py` test_smallest_resource_wins_and_parallel_caps_a_big_machine, `tests/test_runner.py` test_while_one_card_waits_on_a_usage_limit_no_other_card_on_that_side_starts |
| 7 | Build | Secondary builder | Builds inside the spec's files and opens a pull request; every role's prompt carries its skills from main. | Built: 2 tests | `tests/test_runner.py` test_the_runner_gives_each_agent_its_skills, `tests/test_e2e.py` test_out_of_scope_build_is_refused_and_the_builder_tries_again |
| 8 | Gate | Script, in a clean copy of the exact version (on the checks machine when the checks run there) | Tests main alone once per version, then the change on its exact version; a red main is not run, never a failed attempt. | Partly: 3 tests; not built: the machine in a real cloud account has not been run | `tests/test_gate_proof.py` test_a_red_main_is_not_run_and_not_a_failure, `tests/test_setup.py` test_the_test_gate_grades_as_the_merge_job_does, `tests/test_machine_loop.py` test_a_pass_interrupted_after_grading_and_before_landing_lands_on_the_next_start_and_grades_nothing_twice |
| 9 | Build check | Secondary side, as the reviewer account | Checks the exact version; a plain build needs a clean check, and a new commit voids it. | Built: 2 tests | `tests/test_flow.py` test_a_plain_build_is_sent_to_the_checker_not_the_planning_side_and_a_clean_check_is_enough, `tests/test_flow.py` test_a_new_commit_voids_the_check |
| 10 | Review | Primary side, risky builds only | Reads a risky build as the other model family and includes a security look. | Built: 2 tests | `tests/test_agreed_points.py` test_the_risky_reviewers_prompt_carries_the_security_look, `tests/test_flow.py` test_the_merge_jobs_review_report_adds_the_second_reviewer_or_an_owner |
| 11 | Approve | Owner | Approves from the status page; a record for an exact version is the only approval that counts; plain cards are approved together. | Partly: 3 tests; not built: the approval function and its sign-in have not been run in a real cloud account | `tests/test_flow.py` test_a_plain_cleared_build_waits_for_an_owner, `tests/test_approvals.py` test_a_hold_that_was_applied_does_not_stop_a_later_approve_of_the_same_version, `tests/test_page.py` test_cleared_cards_waiting_for_the_owner_come_first_with_their_version_plain_ones_grouped |
| 12 | Land | Script | Lands what is approved, refreshes the page, then stages and verifies the new main; a failed staging pauses further landings. | Built: 3 tests | `tests/test_e2e.py` test_issue_in_spec_landed_then_behaviour_landed_by_the_merge_job, `tests/test_release.py` test_a_landing_with_a_passing_verify_is_marked_verified_on_that_version, `tests/test_release.py` test_a_failing_verify_pauses_the_next_landing_and_a_later_version_that_verifies_clears_it |
| 12b | Release | Owner approves; script acts | Moves prod forward only to a verified version on the owner's record, and rolls back by itself when that is safe. | Partly: 2 tests; not built: production has not been run in a real cloud account | `tests/test_release.py` test_a_promote_of_a_verified_version_moves_prod_forward_and_verifies, `tests/test_release.py` test_a_failed_verify_with_no_data_change_rolls_back_and_says_so |
| 13 | Learn | Script proposes; the owner approves | A miss seen on two different cards becomes one lesson line in a pull request of kind lessons; a wave closes with a report. | Built: 3 tests | `tests/test_learn.py` test_one_miss_proposes_nothing_and_the_same_miss_on_a_second_card_proposes_one_line, `tests/test_report_wave.py` test_a_wave_with_one_landed_one_dropped_and_one_parked_task_shows_all_three_with_their_numbers, `tests/test_plan_card.py` test_a_lessons_pull_request_takes_the_same_card_and_check_path |
| C | Change | Primary side; the owner approves | A change to the plan is a pull request; an id on main is retired, never deleted, so the tasks that served it can be found. | Built: 2 tests | `tests/test_plan.py` test_an_id_that_was_on_main_and_is_gone_is_refused, `tests/test_change_path.py` test_it_lists_for_each_changed_requirement_its_tasks_cards_and_approvals |
<!-- /flow-table -->

## Limits

What the tests cannot show (anything that needs a real model tool or a real cloud account) is the page
[REAL-RUN.md](REAL-RUN.md). A step marked "Partly" says its gap in the table itself.

## See also

- [How it works](HOW-IT-WORKS.md): each step in words, who acts and what stops a bad result.
- [The Master PRD](program/PRD.md): the same steps with the rules behind them.
- [What only a real run can show](REAL-RUN.md): what the first real run must check.
