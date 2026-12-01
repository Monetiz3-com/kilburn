"""The settings older versions of the kit wrote that this version no longer has: a name here is an older install's key
(`sfk.common.older_keys` judges by it, letter case ignored); any other unknown name stays refused. Built from the whole
history of the settings' defaults, with `train` (an object a gone module read) and `poll_minutes` (the first public
versions), without `grade_wrapper` (refused by design). A setting removed in a release is added here too."""

NAMES = frozenset(
    """
    agent_cpus agent_memory_mb agent_network agent_pids agent_write allow_no_ci areas ci_limits ci_workflows
    contract_chars_per_line contract_max_proposed_ratio contract_render_max_lines deploy_optional_vars
    deploy_required_vars deploy_run deploy_templates dispatch doctor_packages former_landers
    gate_services_deadline_minutes gate_services_start gate_services_stop gates_on github_cache_seconds guards
    health_label hosted_check idle_minutes lander_kind leak_terms_file ledger_comment_limit long_post_risks
    main_ref merge_required_roles migration_paths name_hash_file old_checks one_writer_per_area operator_needs
    owner_decides_file parts_coverage_cmd pin_file plan_file poll_minutes post_max_chars pr_size_fail pr_size_warn
    prd_max_days_behind project_scripts_dir reach_cmd reach_entries reach_paths reach_test_paths reach_typescript
    real_model_run require_manifest reserve_memory_mb review_scripts risky_paths role_runtimes roles
    rollover_ratio runner_login stale_pr_days startup_paths store_limits tally_totals tool_rosters tools_registry
    tools_registry_schema train unpushed_hours wip_cap
    """.split()
)


def edits(a, b):
    """The fewest single-letter changes that turn `a` into `b`."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        new = [i]
        for j, y in enumerate(b, 1):
            new.append(min(row[j] + 1, new[j - 1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def near(name):
    """True when `name` is on the list or within two edits of a name on it (letter case ignored)."""
    name = str(name).lower()
    return any(abs(len(name) - len(n)) <= 2 and edits(name, n) <= 2 for n in NAMES)
