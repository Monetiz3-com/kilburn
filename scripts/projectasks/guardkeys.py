"""Which settings can weaken a guard, kept in one place beside the settings table (`sfk.common.DEFAULTS`). A setting
whose change turns a guard off, widens what runs or lets more through is said first when the owner is asked about a
settings change, and its move is said as "lowers" where the kind of key knows which way weakens, and as "may lower"
where any change might. Every key of the table is a guard (the pattern) or is in NOT_GUARDS with the reason a change
of it cannot weaken anything; a test fails for a key in neither, and for a number whose direction is not set."""

import re

GUARD_KEYS = re.compile(  # DATA: the keys that turn a guard off or widen what runs (add a key here)
    r'adoption|owner_approval|owners|approval_|accounts|accept_scope|acceptance_|gates?$|gate_|test_cmd|sandbox'
    r'|network|own_keys|frozen_docs|timers_checked|risk_|required_checks|lander|merge_mode|max_|_max$|timeout|minutes'
    r'|hours|limit|^mode$|hook_|project_checks|project_required|wave_size|deploy_|destructive_reach|agent_deny|agent_scripts|agent_code'
    r'|fresh_duties|agent_surfaces|agent_env|agent_servers|surface_choice|signin_dirs|gates_unproven|trusted_cards|hidden_|must_keep'
    r'|checks_on|kit_paths|secret_|require_two|judge_|classifier|allow|skip|fresh_old_|unproven|plan_paths|personal_repo'
    r'|proof_|release_none|_cmd$|infra_|status_creators|_family|^main$|local_origin|^repo$|commit_emails|^runner_'
    r'|agent_budget|new_home|^project$|spec_review|keep_file_lines|circle_|build_pause|review_reserve|wave_dir|services'
    r'|tokens|models|jobs|install_targets|relay|profile|old_queue|rules_decision|records_dir|wait|_ratio$|approve_url'
    r'|^rerun|alert_issue|^label$|id_pattern|spec_files|planning_docs|status_docs|fragments|^parallel$|agents_least|ask_label|^map$|map_task_lines|design_lines|spec_design|plan_acceptance|lessons_max_lines|^analysis|^readback$'
)
NOT_GUARDS = {  # DATA: setting -> why a change of it cannot weaken a guard (a new setting goes here or in the pattern)
    'agent_area': 'how much of a very large project an agent works in: a part or the whole (hidden files out of both)',
    'look_files': "the look at a project's scripts: a larger limit judges more, a smaller one refuses more",
    'look_bytes': "the look at a project's scripts: a larger limit judges more, a smaller one refuses more",
    'look_seconds': "the look at a project's scripts: a longer time judges more, a shorter one refuses more",
    'tracked_look_seconds': 'the look for secrets in tracked files: less time reads fewer and says what it left',
    'tracked_look_bytes': 'the look for secrets in tracked files: a lower size reads fewer and says what it left',
    'real_understood': 'a note that the owner answered the warning in set-up: nothing is decided from it',
    'page_address': 'the address the page is published at: where it is read, not what lands',
    'page_issue': 'the issue the page is written to: it only moves a view',
    'page_dir': 'the folder the page is written in: where it is shown',
    'progress_label': 'the label of progress notes: a word on a note',
    'map_prompt_lines': 'how much of the map an agent is shown',
    'plan_rounds_notice': 'after how many rounds a notice is printed',
    'sort_cards': 'how a card nobody opened is sorted for the page',
    'propose_lessons': 'whether lessons are proposed as a pull request that a person merges',
    'lessons_remove_after': 'when a lesson is dropped from the advice file',
    'kit_setup': "the stamp set-up writes into its own file: a wrong one only makes the file read as another tool's",
    'signin_timeout_seconds': "how long doctor's one-line probe of a model tool may take: a report",
    'monitor_timeout_seconds': 'how long the monitor command may take: a report that decides nothing',
    'machine_interval_seconds': 'how often the machine loop looks: speed, not a check',
    'runner_interval_seconds': 'how often the runner loop looks: speed, not a check',
    'machine_wake_minutes': 'how often the timer switches the machine on: speed, not a check',
    'machine_idle_minutes': 'how long a quiet loop waits before it exits: speed, not a check',
    'wait_retry_minutes': 'how long to wait before trying a waiting side again: speed, not a check',
}
ORDER = {  # DATA: the values of a setting in order of strength, weakest first: a move toward the front lowers
    'mode': ('', 'practice', 'real'),
    'hook_mode': ('observe', 'enforce'),
    'rerun': ('off', 'report', 'acceptance', 'all'),  # the kit's second run: report refuses nothing
    'adoption': ('observe', 'enforce'),
    'owner_approval': ('risk', 'every'),
    'spec_review': ('never', 'risk', 'always'),
    'map': ('off', 'auto', 'on'),  # the landing job refuses a change the map says is too wide
    'readback': ('off', 'on'),  # off: no read-back before a build
    'spec_design': ('off', 'on'),  # off drops the design section's check
    'plan_acceptance': (
        'note',
        'refuse',
    ),  # a note on the page, or a refusal of a new acceptance line that decides nothing
    'accounts_pool': ('two', 'three'),  # with two accounts the keys' powers, not the accounts, keep the roles apart
    'merge_mode': ('person', 'job'),  # a job grades on main's tip and lands by evidence; a person merges by hand
    'lander': ('old', 'factory'),  # the old process lands what the factory has not guarded
    'approval_source': ('review', 'records'),  # a review any writer gives, or the owner's keyed record
    'secret_scanner': ('builtin', 'auto', 'gitleaks'),
    'deploy_goes_live': ('no', 'unsure', 'yes'),  # the answer that nothing goes live is the one that asks for less
    'destructive_reach': ('no', 'unsure', 'yes'),
}
HIGHER = frozenset(  # DATA: numbers whose RAISING weakens (a limit, a time-out, a maximum, a deadline, a ratio)
    'infra_spend_limit infra_drift_hours agent_timeout_minutes max_failures circle_cards task_lines_max task_areas_max '
    'task_size_ratio small_files_max wave_size network_wait_max wait_deadline_minutes max_review_rounds '
    'build_pause_reviews owner_items_max inbox_stale_hours hold_deadline_hours full_run_hours test_timeout_minutes '
    'gate_servers_deadline_minutes gate_measured_seconds cutover_deadline_minutes landed_unshown_max '
    'gate_deadline_minutes release_timeout_minutes release_readback_minutes fresh_old_files fresh_old_bytes '
    'map_task_lines design_lines lessons_max_lines analysis_runs_per_day analysis_paragraphs_per_landing '
    'keep_file_lines chat_max_instruction_files chat_max_hooks chat_max_allow_rules plan_requirements_max parallel '
    'agents_least goal_replans_max'.split()
)  # (hold_deadline_hours: the hours before a held task is shown to the owner again: a longer wait hides it longer)
ZERO_IS_OFF = frozenset({'goal_replans_max'})  # numbers where 0 is no limit at all, the weakest value
LOWER = frozenset(
    'proof_sample_files proof_notice_percent review_reserve circle_hours rerun_max_seconds'.split()
)  # DROPPING weakens
UNKNOWN_NUMBERS = {  # DATA: numbers whose direction is not knowable, with why: any change is said as "may lower"
    'classifier_timeout_seconds': 'a command classifier that times out may refuse or let a command pass',
    'alert_issue': 'moving the alerts to another issue can mute them, and no number is stronger than another',
    'rollback_minutes': 'a longer window to roll back can help the rollback and hide a slow one',
}
LIMITS = frozenset(
    'day_limit_minutes day_limit_tokens agent_budget runner_lines'.split()
)  # dicts of limits: raising weakens
ALLOWS = re.compile(  # lists whose GROWING weakens: what runs, what is passed along, who may act, what is let through
    r'_ok$|passed_patterns|ran_patterns|trusted|allowed|checked$|^agent_(env|servers)|old_agent|approval_(accounts|sync)'
    r'|^owners$|^(judge_(plugins|settings)|rerun_plugins)$|^secret_cmd_env$|^gate_env$|^status_creators$|^side_waits$|^network_waits$'
)
# switches that guard when on: `relay` keeps credentials out of agents, `new_home` adds the "release is not connected"
# notice (off silences it). Any other switch weakens when on, among them `old_queue_handover`: it hands an approved
# change to the old queue, which widens who lands.
ON_IS_STRONGER = ('require_two_families', 'relay', 'new_home', 'plain_builds_checked_by_other_family')


def is_guard(key):
    """Whether a change of this setting can weaken a guard."""
    return bool(GUARD_KEYS.search(key)) and key not in NOT_GUARDS


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def raised(key, old, new):
    """Whether `new` is above `old` for a number or for the numbers of a dict of limits."""
    if isinstance(old, dict) and isinstance(new, dict):
        return any(number(v) and (not number(old.get(k)) or v > old[k]) for k, v in new.items())
    return new > old


def weakens(key, old, new):
    """'' when the change does not weaken the guard, 'lowers' when the kind of key says it does (a mode toward its weak
    end, a number moved the weak way, a switch moved the weak way, a list that lost a required entry or an allow list
    that gained one), 'may lower' where the kind knows no direction: a command, a path, a name, an account."""
    if old == new:
        return ''
    if key in ORDER and old in ORDER[key] and new in ORDER[key]:
        return 'lowers' if ORDER[key].index(new) < ORDER[key].index(old) else ''
    if isinstance(old, bool) or isinstance(new, bool):
        return 'lowers' if bool(new) == (key not in ON_IS_STRONGER) else ''
    if key in ZERO_IS_OFF and number(old) and number(new):  # 0 turns the bound off: it is above every number
        return 'lowers' if (new if new > 0 else float('inf')) > (old if old > 0 else float('inf')) else ''
    if key in HIGHER | LOWER | LIMITS and (number(old) and number(new) or key in LIMITS):
        return 'lowers' if raised(key, old, new) == (key not in LOWER) and old != new else ''
    if isinstance(old, list) and isinstance(new, list):
        a, b = set(map(str, old)), set(map(str, new))
        return 'lowers' if (b - a if ALLOWS.search(key) else a - b) else ''
    return 'may lower'
