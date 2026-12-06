"""Config, clock, subprocess and errors shared by every module."""

import copy
import difflib
import errno
import functools
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import agentguard.codeok
from hostos import locks, safeopen, shell, textio
from hostos.procs import alive  # noqa: F401  (the others take the name from here)
from management.pagewords import CHOICE_LABELS, NO_MACHINE  # noqa: F401  (the words: others take the names from here)


class FactoryError(Exception):
    """A refusal: the message says what is wrong and what to do."""


class SettingsRefused(FactoryError):
    """The settings on main cannot be used; the page says so and the next pass reads them again."""


STAGES = ('intake', 'spec', 'build', 'gate', 'review', 'human', 'done')

# role -> (model side, GitHub account key). The secondary model writes and builds; the primary model approves
# specs and reviews code. Authority comes from the GitHub account a role acts as, never from a model's name.
ROLES = {
    'spec_writer': ('secondary', 'builder'),
    'builder': ('secondary', 'builder'),
    'recut': ('primary', 'builder'),  # the planning side re-cuts a task; it pushes as the builder account
    'readback': ('secondary', 'reviewer'),  # says what the build relies on, once, before it: read-only, one run's words
    'sorter': ('primary', 'reviewer'),  # sorts a card nobody gave a kind, once: one comment, no files
    'spec_checker': ('secondary', 'reviewer'),  # checks only: the building side's second pair of eyes (steps 3 and 9)
    'build_checker': ('secondary', 'reviewer'),
    'plan_checker': ('secondary', 'reviewer'),  # reads a plan or a lessons change: questions and gaps, or clean
    'spec_reviewer': ('primary', 'reviewer'),
    'spec_reviewer2': ('primary', 'reviewer2'),
    'reviewer': ('primary', 'reviewer'),
    'reviewer2': ('primary', 'reviewer2'),
}

CHECK_ROLES = ('spec_checker', 'build_checker', 'plan_checker')


def review_first_line(role, family=''):
    """The first line a review by `role` must carry: the one line the prompt dictates, the guard holds an agent to and
    the relay writes (`Factory check: <role>` for a checker, `Factory review: <role>` for a reviewer, then
    ` family=<family>` when the run was launched on a family): never built anywhere else."""
    fam = str(family or '').lower()
    return '%s: %s' % ('Factory check' if role in CHECK_ROLES else 'Factory review', role) + (
        ' family=' + fam if re.fullmatch(r'[\w.-]+', fam) else ''
    )


INFRA = {'infra_dir': 'infra', 'infra_plan_cmd': '', 'infra_apply_cmd': '', 'infra_drift_cmd': '', 'infra_cost_cmd': ''}
INFRA.update(
    {'infra_backend': '', 'infra_spend_limit': 0.0, 'infra_drift_hours': 24, 'infra_show_cmd': ''}
)  # the project's infrastructure (infra/)
INFRA['infra_allowed_sources'] = []  # the provider sources the owner allows beside the kit's two
DEFAULTS = {
    **INFRA,
    'repo': '',
    'local_origin': False,  # true: this project's origin is a folder on this computer, not GitHub (trials, the demo)
    'main': 'main',
    'label': 'factory',
    'risk_labels': ['risk/security', 'risk/database', 'risk/access', 'risk/ci', 'risk/spend', 'risk/infra'],
    'spec_review': 'risk',  # 'always' | 'risk' | 'never': when the primary model must approve the spec
    'required_checks': [],  # empty: every check on the head must pass, and there must be at least one
    'status_creators': [],  # CI accounts whose commit statuses count, besides the runner (check runs always count)
    'accounts': {
        'builder': '',
        'reviewer': '',
        'reviewer2': '',
        'merger': '',
        'runner': '',
    },  # runner: reads the cards' state
    'accounts_pool': 'three',  # 'two': one account reviews and lands; the keys' powers, tried first, keep roles apart
    'tokens': {
        'runner': '',
        'builder': 'FACTORY_BUILDER_TOKEN',
        'reviewer': 'FACTORY_REVIEWER_TOKEN',
        'reviewer2': 'FACTORY_REVIEWER2_TOKEN',
        'merger': 'FACTORY_MERGE_TOKEN',
    },
    'models': {
        'primary': {'family': 'gpt', 'command': ['codex', 'exec', '-']},
        'secondary': {'family': 'claude', 'command': ['claude', '-p', '--output-format', 'json']},
    },
    # One model family by default (a separate reviewer account is still required). The `cross-family`
    # profile enforces two families and spec_review always; `require_two_families: true` alone enforces the families.
    'profile': '',
    'require_two_families': False,
    'plain_builds_checked_by_other_family': False,  # the other model family also checks a plain build (KI-13)
    'agent_timeout_minutes': 60,
    'max_failures': 3,
    'goal_replans_max': 0,  # replacements one goal may have fail before the queue stops opening more (0 = no limit)
    'circle_cards': 3,  # the same failure on this many cards within `circle_hours` holds new builds
    'circle_hours': 6,
    'lessons_max_lines': 100,
    'plan_rounds_notice': 6,  # checked rounds on one plan before the owner is offered the plain choice
    'signin_timeout_seconds': 60,  # `doctor` runs each model tool once with a one-line prompt and this time limit
    'spec_design': 'on',  # the design part of a contract: 'on' (required when the task changes files on main) or 'off'
    'plan_acceptance': 'note',  # an acceptance line of a plan that names no decider: 'note' it, or 'refuse' new lines
    'design_lines': 10,  # the most names one list of a contract's design part holds (the whole part: four times it)
    'task_lines_max': 400,  # the most changed lines one task may be sized at (`factory plan check`)
    # the code map (`scripts/codemap/`): 'on', 'off', or 'auto' (on for an adopted project, or once main holds source)
    'map': 'auto',
    'readback': 'on',  # 'off': no read-back before a build (an owner's choice; it costs one more read-only model run)
    'analysis': 'off',
    'analysis_runs_per_day': 40,
    'analysis_paragraphs_per_landing': 10,
    'map_task_lines': 20000,  # the most lines of CODE one task may cover (documents and data do not count)
    'task_areas_max': 3,  # the most areas of the code one task may name: one reviewer holds about three
    'task_size_ratio': 10,  # a task may name at most this many times the lines it says it changes (above 2,000 lines)
    'map_prompt_lines': 120,  # the most lines of the code map a spec writer's, re-cut's or builder's prompt carries
    'sort_cards': False,  # true: a card the queue did not open is sorted once into one of five kinds (flow.KINDS)
    'small_files_max': 3,  # a small change names at most this many files; a larger one is sorted again as a change
    'wave_size': 5,  # the most tasks one wave file may hold (`factory plan check`)
    # when a side runs out of attempts, the same job runs once with the model on the other side of this map
    'other_family': {'primary': 'secondary', 'secondary': 'primary'},
    # a failure that is not the task's fault: name -> regex (case-blind) on the tool's own error lines, never the
    # model's answer (the runner reads stderr and a JSON result marked is_error). A match is a wait
    # (never an attempt), retried after wait_retry_minutes; past wait_deadline_minutes since the first wait the card
    # goes to a person. A wait named in side_waits holds every card on that model side, not only the one that hit it
    'wait_patterns': {
        'usage limit': r'usage limit|limit reached|out of (usage|credits)|quota (exceeded|exhausted)',
        'not signed in': r'not (logged|signed) in|please (run )?/?login|authentication (failed|required)|token expired',
        'network unreachable': r'network (is )?unreachable|could not resolve host|temporary failure in name resolution',
        'rate limited': r'rate[- ]limit|too many requests|\b429\b',
        'connection lost': r'connection (reset|lost|closed|timed out)|econnreset|etimedout|broken pipe',
    },
    'side_waits': ['usage limit', 'not signed in'],
    # a lost connection is ambiguous (a task about network code prints the same words): after network_wait_max in a
    # row on one card the next one counts as one attempt
    'network_waits': ['network unreachable', 'connection lost'],
    'network_wait_max': 3,
    'wait_retry_minutes': 30,
    'wait_deadline_minutes': 720,
    'max_review_rounds': 3,
    'parallel': 2,  # the most agents at once
    'agents_least': 1,  # the fewest agents at once: more start while cards wait, up to `parallel`
    'review_reserve': 1,  # slots only a reviewer may take, so builders never starve the reviews
    'build_pause_reviews': 3,  # no new build starts while this many cards wait for a review
    'agent_budget': {},  # the memory, CPUs and disk each agent gets; empty: the built-in limits
    'agent_area': 'auto',  # an agent's work area: auto (a part when the whole is too big), sparse, or full
    'install_targets': {},  # overrides where a model tool keeps its skills and instruction file
    'lessons_remove_after': 5,  # a lesson shown this many times that never matched is proposed for removal
    'page_address': '',  # the address of the factory page, given in the daily summary
    'page_issue': 0,  # the issue the page is written to; set-up fills it
    'project_checks': [],  # commands that must stay green while set-up changes the project
    'relay': False,  # true: agents reach GitHub and the model through the credential relay
    'relay_providers': {},  # the model providers the relay may forward to
    'rules_decision': '',  # the file that records the owner's decision on an existing instruction file
    'sandbox': {},  # the runtime and limits of the box agents run in
    'summary_cmd': '',  # the command that sends the daily summary; empty: none
    'owner_items_max': 5,  # with this many items waiting for the owner the queue opens nothing more
    'inbox_stale_hours': 24,  # an inbox item nobody has dealt with for this long is a roadblock on the page
    'hold_deadline_hours': 72,  # a task held by a closed card is a page item for the owner again after this long
    'test_cmd': '',
    'gates': [],  # one gate per build tool: {name, paths, profile, cmd, setup_cmd, timeout_minutes}; none: test_cmd
    'gate_cache_dir': '',  # a folder on the machine that keeps the build tools' caches between gate runs; empty: none
    'gate_env': [],  # the names of the settings a gate's commands may pass through (JAVA_HOME ...); never a secret
    'accept_scope': 'all',  # `affected`: a grade runs only the landed tasks' tests the change reaches
    'full_run_hours': 24,  # the most hours between full runs of main (every gate, every landed acceptance command)
    'fast_check_cmd': '',  # one quick command (start the project, run a few tests): run first and before a push
    # the command that formats a file the way the project's own check wants; `{files}` stands for the paths, else they
    # follow the command. Every file the kit and its agents write goes through it before it is committed
    'format_cmd': '',
    'grade_setup_cmd': '',  # runs first in each grading worktree, e.g. `npm ci`; a failure fails the grade
    'test_timeout_minutes': 30,
    'own_keys': [],  # settings of the project's own in this file: the kit never reads them and does not refuse them
    'gates_unproven_ok': [],  # gates whose tests set-up could not show to catch a fault, accepted by the owner
    # extra environment variable names an agent may see. Empty: agents use the model CLI's own login
    # (Claude Code or Codex, signed in once on the machine), never an API key. Add a key name only to bill a key.
    'agent_env': [],
    # A command that judges each tool call from the action alone; empty uses the built-in rules
    'classifier_cmd': [],
    'classifier_timeout_seconds': 10,
    # the pre-tool hook's severity (see sfk/hook.py): 'observe' records what it would block and stops nothing;
    # hook_rules sets one rule's severity (halt, block or observe), e.g. {"push-main": "halt"} while observing
    'hook_mode': 'enforce',
    'hook_rules': {},
    # Run records folder (empty: .factory/records); a path outside the repository is best
    'records_dir': '',
    # Optional monitor command; flags are posted as one comment on this issue number (0: records only)
    'monitor_cmd': [],
    'monitor_timeout_seconds': 30,
    'alert_issue': 0,
    # --- v0.4 merge job. The merge job reads these from the config on main only.
    'rerun': 'report',  # the second run of the tests: 'report' (refuses nothing) | 'acceptance' | 'all' | 'off'
    'rerun_plugins': [],  # plug-ins the second run loads by name (-p), because it loads none by itself (from main)
    'rerun_max_seconds': 600,  # the project's suite is not run a second time when its first run took longer (from main)
    'merge_mode': 'person',  # 'person': a person merges; 'job': the merge job merges once protection is on
    'approval_source': 'review',  # 'review' (a GitHub review by an owner) | 'records' (the approval records only)
    'secret_scanner': 'auto',  # 'auto' (gitleaks when installed) | 'gitleaks' (required) | 'builtin' (two patterns)
    'approval_sync': [],  # a command that copies new approval records into {store}; empty: none
    'owners': [],  # GitHub logins of people who may give owner-class approvals
    # `every`: nothing lands until an owner (or an `approval_accounts` identity, such as the dashboard's) has
    # approved the exact version; `risk`: only where the risk table asks. An agent account never counts, and listing
    # one is refused.
    'owner_approval': 'every',
    'approval_accounts': [],
    # Files many PRs would edit at once. A PR never edits them; it adds its own file under `dir`, and a release PR
    # folds those files into `into` (`factory fragments check|render`).
    'fragments': {
        'dir': 'changes',
        'into': 'CHANGELOG.md',
        'shared': ['CHANGELOG.md'],
        'rows': [{'dir': 'docs/learnings', 'into': 'docs/LEARNINGS.md', 'prefix': 'L'}],
    },
    'ask_label': '',  # open issues with this label are listed as the owner's pending asks
    'spec_files': [],  # paths on main whose freshness health --post reports against the last product change
    'progress_cmd': '',  # optional: prints "<done> <total>" for health --post; default counts cards
    'progress_label': '',
    'commit_emails': {},  # account role -> commit email; default <login>@users.noreply.github.com
    'risk_policy': {
        'none': 'reviewer',  # every code change gets one GitHub review on its exact head; only docs/test may skip it
        'docs': 'none',
        'test': 'none',
        'spec': 'reviewer',
        'ui': 'reviewer',
        'security': 'two',
        'access': 'two',
        'database': 'two',
        'tenant': 'two',
        'ci': 'two',
        'plan': 'reviewer',  # a plan or a lessons change: the other family's clean check, and the owner's approval
        'lessons': 'reviewer',
        'partner': 'owner',
        'spend': 'owner',
        'install': 'owner',
        'seats': 'owner',
        'credentials': 'owner',
        'infra': 'owner',  # a change to the infrastructure of production: the owner's approval, as for spend
    },
    # globs on changed files -> risk label; labels only add review, nothing removes it
    'risk_paths': {
        '**/migrations/**': 'database',
        '**/auth/**': 'security',
        '.github/**': 'security',
        '.factory/**': 'security',
        '**/CODEOWNERS': 'security',
        '**/install*': 'security',
        '**/settings*': 'security',
    },
    'acceptance_paths': ['tests/acceptance/**'],  # only spec and interface tasks may change these
    'acceptance_tests': ['tests/acceptance/**/test_*.py'],  # which added files are acceptance tests
    'acceptance_test_cmd': 'python3 -m unittest {path}',  # runs one test file; a NEW one must fail
    'acceptance_fail_codes': [1],  # exits that mean "ran, and the verdict was failed" (unittest, pytest, sh)
    # regexes (one output line each) that mean "did not run": syntax, import and collection errors, no tests, errors.
    # Anchored to the runner's own lines, so a test's assertion text that mentions them does not match.
    'acceptance_norun_patterns': [
        r'^(SyntaxError|IndentationError|TabError)\b',
        r'^ModuleNotFoundError\b',
        r'^ImportError\b',
        r'^\S*: No module named ',  # the interpreter has no runner: `-m pytest` without pytest
        r'^(=+ )?(Ran 0 tests|no tests ran|collected 0 items|No tests found)',
        r'^ERROR[: ]',
    ],
    # regexes, one of which must match a line of output for the run to count as a verdict (unittest, pytest). A crash
    # at module level prints no summary line, so it is refused. An empty list switches the check off (sh runners).
    'acceptance_ran_patterns': [r'^Ran [1-9]\d* tests? in ', r'\b[1-9]\d* failed\b'],
    # what the runner prints when every test passed, and when any failed (data of the runner's profile): a pass is
    # exit 0 with the first and none of the second; a report that says failed is a failure whatever the exit code
    'acceptance_passed_patterns': [r'^OK\b'],
    'acceptance_failed_patterns': [r'^FAILED \(', r'^(FAIL|ERROR): '],
    # lines that say nothing ran in THIS module (an aggregate's other modules): they decide only where no passed or
    # failed line shows anywhere
    'acceptance_empty_patterns': [],
    # what a runner loads by itself to decide how it runs (data of its profile): globs a build may not add or change,
    # and, for a shared file, a regex of the lines that set the runner (a change to any other line lands)
    'runner_files': [],
    'runner_lines': {},
    # the isolated judge of a profile (data): the command that runs the landed acceptance test from main's copy outside
    # the tree, the names of main's settings files, the environment it gets besides the allowlist
    'judge_cmd': '',
    'judge_settings': [],
    'judge_env': {},
    'judge_plugins': [],  # modules the judge loads by name: installed plug-ins the acceptance tests need (from main)
    # checks the builder never sees: a folder on the checks machine, outside the repository, holding
    # <task id>/<check> and <task id>/<check>.line (the one public line that may be shown if it fails). The hook
    # refuses agents the folder, but a guard cannot keep it hidden from anyone else on the same computer: it is
    # only hidden when the checks run on the machine (checks_on: machine); `doctor` warns otherwise
    'hidden_checks_dir': '',
    # `factory hidden sync` copies the planning side's checks from hidden_source_dir to hidden_checks_dir with this
    # command ({src} and {dst} are filled in), e.g. `rsync -a {src}/ {dst}/`
    'hidden_source_dir': '',
    'hidden_sync_cmd': '',
    # which side runs each job and which model it uses ('' is the tool's own default). A risky task is built by
    # `risky_builder`; the other family, at the end of the ladder, uses its own tool's default model
    'jobs': {
        'spec_writer': {'side': 'secondary', 'model': ''},
        'checker': {'side': 'secondary', 'model': ''},
        'builder': {'side': 'secondary', 'model': ''},
        'risky_builder': {'side': 'secondary', 'model': ''},
        'planner': {'side': 'primary', 'model': ''},
        'reviewer': {'side': 'primary', 'model': ''},
    },
    # the gate for the project's test tool: a file of `profiles/` fills the acceptance settings; what is set wins
    'id_pattern': '',  # a regex one whole requirement id matches, to keep the project's own ids; empty: default
    'gate_profile': 'python-unittest',
    'day_limit_tokens': {},  # per model family: no new run starts once its tools reported this many tokens in a day
    'day_limit_minutes': {},  # the same in agent minutes (a tool that reports no tokens is held by these)
    'agent_servers': [],  # servers the kit starts for an agent run that runs tests (builder, re-cut, spec writer)
    'gate_servers': [],  # the servers the tests need, by name (recipes in the pack on main), run around the grade
    'gate_servers_deadline_minutes': 60,  # servers that do not start for this long become the page's first item
    'gate_measured_seconds': 0,  # the slower of the two gate runs `factory adopt` timed; the limit is twice it
    # the cut-over (adoption/cutover.py): while `lander` is old the machine hands approved changes to the old queue's
    # label
    'cutover_deadline_minutes': 120,  # changes held for the cut-over this long become the page's first item
    'lander': 'factory',  # 'old' | 'factory'
    'old_queue_handover': False,  # hand an approved change to the old queue by its label while the old process lands
    'old_queue_label': '',
    'old_queue_workflow': '',
    'old_agent_accounts': [],
    # adoption (adoption/adopt.py): an 'existing' project counts only the cards the queue opened or `trusted_cards`
    # names
    'project': 'new',  # 'new' | 'existing'
    'adoption': 'enforce',  # 'observe': the factory's own gate reports and blocks nothing; 'enforce': it decides
    'trusted_cards': [],  # card numbers a person with write access marked as the factory's own
    # the old status documents the owner names at set-up (none by default): only these get the one-line pointer to
    # the page, and never one matching `frozen_docs` (what the project's own check protects)
    'status_docs': [],
    'frozen_docs': [],
    'timers_checked': [],  # `name:blob id` of timed workflows on main checked by hand not to merge or push
    'planning_docs': ['README.md', 'docs/**/*.md'],  # what `factory adopt` reads as planning documents
    'must_keep_cmd': '',  # prints the names of the tests that pass today, one per word
    'runner_interval_seconds': 300,  # `factory run`: the wait between passes; two of them quiet and the page says so
    'machine_wake_minutes': 60,  # how often the timer switches the machine on; the page says so after two
    'propose_lessons': True,  # the runner opens a lessons pull request when one miss was seen on two cards
    'approve_url': '',  # the https address the page's buttons post to (the cloud set-up prints it); empty: no buttons
    'page_dir': '',  # a folder the machine pass also writes the page's two files into (page.json, index.html)
    'landed_unshown_max': 3,  # the queue opens nothing while more tasks than this are landed and not shown working
    'gate_deadline_minutes': 60,  # a card waiting at the gate for checks that never arrive is a page item after this
    'machine_interval_seconds': 60,  # `factory machine --loop`: the wait between passes
    'machine_idle_minutes': 15,  # quiet this long and the loop exits idle
    # the release step (release.py) and outside services (services.py): the project's own commands and settings
    'staging_cmd': '',
    'verify_cmd': '',
    'production_cmd': '',
    'rollback_cmd': '',
    'running_cmd': '',  # prints the running version (its sha); read back after a release
    'production_version_cmd': '',  # prints the live version: read before a rollback
    'new_home': False,  # this project was started in a new home by the fresh start (release is then asked for)
    'release_none': False,  # the owner recorded "none: nothing goes live from here" for this project
    'rollback_minutes': 30,
    'release_timeout_minutes': 30,
    'release_readback_minutes': 10,  # how long `running_cmd` may keep showing the old version after a deploy
    'services': [],
    'secret_cmd': '',
    'secret_cmd_env': [],
    # 'practice' (the guard is all there is: not for real work) or 'real' (every agent runs in the sandbox); set-up asks
    'mode': '',
    'approval_public_key': '',  # a file with the owner's public key: records must be signed with its private half
    'approval_store': '',  # the folder of the owner's approval records the machine reads
    'approval_applied': '',  # the folder of the machine's own ledger of records acted on; empty: .factory/applied
    'hidden_check_cmd': 'sh {path}',  # runs one hidden check; the operator's container must be able to read the folder
    # who runs the scan and test gates on each change: `runner` (its tick, as before) or `machine` (the checks
    # machine, on the exact head in a clean checkout; the runner and the agents' accounts then never count for them)
    'checks_on': 'runner',
    'plan_paths': [
        'docs/plan/**',
        'docs/program/PRD.md',
        'docs/conversations/**',
        'docs/history/old-plan/**',
    ],  # a plan change may change only these
    'wave_dir': 'docs/plan',  # the approved wave files on main, one JSON file per wave (`factory queue`)
    'kit_paths': [],  # where the kit lives in this repository; behaviour and fix tasks may not change it
    # a project that already had its own way of working with coding agents (found by the fresh start and the chat)
    'fresh_duties': [],  # the duty keys of staying in place (`key` or `key:name`), the words are the kit's own
    'agent_surfaces': [],  # the paths of the old instruction files, tool folders and hook folders the look found
    'surface_choice': '',  # the owner's answer about them: a new home, in place with them hidden, in place and visible
    'agent_deny': [],  # the project's own additions to the kit's list of commands the guard refuses an agent
    'deploy_handling': '',  # how a merge that builds or goes live by itself is handled, in the owner's words
    'deploy_goes_live': '',  # does a merge build or go live by itself: yes, no or unsure (which counts as yes)
    'deploy_goes_live_by': '',  # who is said to have given that answer: kept as said, never believed
    'destructive_reach': '',  # can the project's tools change a cloud or a server: yes, no, or not sure
    'signin_dirs': {},  # per side (primary, secondary): the sign-in folder that side's tool uses
    'personal_repo': False,  # a person's own repository, not an organisation's: GitHub takes no push restrictions there
    'proof_sample_files': 10,  # the proof that the tests notice a fault breaks at most this many files, one at a time
    'proof_notice_percent': 25,  # and fails the tests when they notice a fault in fewer than this share of them
    'project_required_checks': [],  # the names of checks the project's own branch protection already requires
    'kit_setup': '',  # the stamp set-up writes into its own settings file; without it the file is another tool's
    'fresh_old_files': 200,  # an old way of working larger than this many files is not kept in place
    'fresh_old_bytes': 5000000,  # or than this many bytes
    'real_understood': False,  # the owner's typed yes to "I understand this has not run for real" (set-up)
    'chat_family': '',  # the tool the chat says it is (claude or codex): stated, never measured
    'keep_file_lines': 40,  # an old instruction file of at most this many lines may stay visible
    'chat_max_instruction_files': 3,  # the computer check stops in a folder that loads more instruction files
    'chat_max_hooks': 0,  # ... more hook folders
    'chat_max_allow_rules': 20,  # ... more allow rules
    'agent_scripts_ok': [],  # package scripts an agent may run by name beside the project's checks (a plain name each)
    'agent_code_guard': ['own-script'],  # the kinds of code an agent's command is refused for (agentguard.codeok.KINDS)
    'agent_scripts_no': [],  # package scripts an agent never runs by name, though they would pass (a plain name each)
    'deploy_files_ok': [],  # project files the owner says only test: the look does not name them by what they hold
    'look_files': 20000,  # the most script and build files the look at a project's scripts reads (then it says so)
    'look_bytes': 40000000,  # and the most bytes
    'look_seconds': 10,  # and the most seconds
    'tracked_look_seconds': 300,  # the most seconds set-up's look for secrets in tracked files takes (then it says so)
    'tracked_look_bytes': 5000000,  # the largest tracked file that look reads; a larger one is counted and said
    'plan_requirements_max': 150,  # a document that would make more requirements than this is read as a status record
}

# The allowed values of the settings that name one of a few choices. Every other setting is judged by the kind of its
# default (number above zero, list, text, yes/no, object); a *_cmd setting, or approval_sync, may be text or a list.
ALLOWED = {
    k: v.split('|')
    for k, v in dict(
        agent_area='auto|sparse|full',
        lander='old|factory', mode='|practice|real', checks_on='runner|machine', approval_source='review|records',
        secret_scanner='auto|gitleaks|builtin', adoption='|observe|enforce', merge_mode='person|job',
        rerun='report|acceptance|all|off',
        spec_review='always|risk|never', spec_design='on|off', accept_scope='all|affected',
        plan_acceptance='note|refuse',
        owner_approval='every|risk', profile='|cross-family', hook_mode='enforce|observe', map='auto|on|off',
        analysis='off|on', readback='on|off', surface_choice='|new-home|hidden|visible',
        destructive_reach='|yes|no|unsure',
        deploy_goes_live='|yes|no|unsure', deploy_goes_live_by='|owner|file|scan', chat_family='|claude|codex',
        accounts_pool='three|two',
    ).items()
}  # fmt: skip

# What any child process may inherit: the basics a shell and toolchain need, never a token.
BASE_ENV = ('PATH', 'HOME', 'USER', 'LOGNAME', 'SHELL', 'LANG', 'TERM', 'TMPDIR', 'TZ', 'PWD')


NOTES_FILE = '.factory/notes.md'  # what cards learned about files (sfk/notes.py)
GENERATED_DIRS = {'node_modules', 'dist', 'build', 'generated', '__generated__', 'snapshots', '__snapshots__'}
GENERATED_DIRS |= {'vendor', 'target', 'coverage', '.next', '.nuxt'}
GENERATED_ENDS = ('.snap', '.min.js', '.map')
NOT_ORIGINAL_DIRS = frozenset(
    'docs doc documentation draft drafts example examples sample samples archive archives'.split()
)
BUILD_FILES = frozenset(
    'package.json pyproject.toml setup.py Cargo.toml go.mod pom.xml build.gradle build.gradle.kts CMakeLists.txt '
    'composer.json Gemfile mix.exs Makefile'.split()
)  # a folder holding one of these is the root of a piece of the project's code
LOCK_FILES = frozenset(
    'package-lock.json yarn.lock pnpm-lock.yaml poetry.lock Pipfile.lock Cargo.lock composer.lock Gemfile.lock go.sum '
    'uv.lock npm-shrinkwrap.json bun.lockb'.split()
)  # data the package managers write: not the project's code
GENERATED_HEAD = re.compile(
    r'(?i)^\s*(?://|#|/\*|\*|--|<!--|"""|\'\'\')[^\n]{0,24}?(@generated|auto-?generated|automatically generated|'
    r'code generated|file is generated|generated by(?! hand))'
)  # a comment in the first lines that says the FILE was generated, near its start; "do not edit" alone is an
# instruction people write by hand, and "generated by hand" is no tool
MIN_COPY_LINES = 10
EMPTY_BLOB = 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'


PACKAGE_NAMES = {
    'build',
    'dist',
    'target',
    'vendor',
}  # output folders beside the sources; under `src`, a package's name


def generated_names(folders):
    """The folder names that mark a path generated: a `build` under a `src` folder is a Java package, not output."""
    src = folders.index('src') if 'src' in folders else len(folders)
    return set(folders[:src]) | (set(folders[src:]) - PACKAGE_NAMES)


def says_generated(head):
    """True when one of the first five lines of a file is a comment that says it was generated."""
    return any(GENERATED_HEAD.match(line) for line in str(head or '').splitlines()[:5])


def generated_or_copied(files, head=None, lines=None):
    """{path: 'generated' | 'data' | 'copy'} for what need not be read or reported one by one. `files` is {path:
    identity} (a git blob id, or `identities`' digest). Under a generated folder, ending as a generated file does, or
    (with `head`, a function from a path to the first characters of the file) a header that says so is 'generated'; a
    lock file is 'data'; the same identity as a path that ranks earlier (`rank`) is a 'copy' of it, and the first is
    kept. An empty file is never a copy, nor (with `lines`, a function from a path to its line count) one of fewer than
    MIN_COPY_LINES lines: short files that happen to be alike (barrel files) are each their own."""
    seen, out = set(), {}
    roots = {str(p).rpartition('/')[0] for p in files if str(p).rpartition('/')[2] in BUILD_FILES}

    def rank(p):  # the original of identical files: outside documentation, draft and example folders, under a build
        # file's folder, then by name
        folders = str(p).split('/')[:-1]
        under = any('/'.join(folders[:i]) in roots for i in range(len(folders) + 1))  # the ancestors, not every root
        return (sum(f.lower() in NOT_ORIGINAL_DIRS for f in folders), not under, str(p))

    for p in sorted(files, key=rank):
        parts = str(p).split('/')
        if GENERATED_DIRS & generated_names(parts[:-1]) or str(p).endswith(GENERATED_ENDS):
            out[p] = 'generated'
        elif parts[-1] in LOCK_FILES:
            out[p] = 'data'
        elif head is not None and says_generated(head(p)):
            out[p] = 'generated'
        elif files[p] in seen and files[p] != EMPTY_BLOB and (lines is None or lines(p) >= MIN_COPY_LINES):
            out[p] = 'copy'
        else:
            seen.add(files[p])  # only a file that is kept can be copied: a skipped one is read nowhere
    return out


def identities(paths):
    """{path: identity} for files on disk: the digest of the bytes where another file has the same size (only those
    are read), else the path itself."""
    by_size, out = {}, {}
    for p in map(str, paths):
        try:
            by_size.setdefault(os.stat(p).st_size, []).append(p)
        except OSError:
            out[p] = p
    for size, same in by_size.items():
        for p in same:
            out[p] = p  # a file alone of its size, an empty one, or one that cannot be read is its own identity
            if size and len(same) > 1:
                h = hashlib.sha256()
                try:
                    with open(p, 'rb') as f:
                        for block in iter(lambda: f.read(1 << 20), b''):
                            h.update(block)
                    out[p] = h.hexdigest()
                except OSError:
                    pass
    return out


SECRET_PARTS = ('TOKEN', 'APIKEY', 'SECRET', 'PASSWORD', 'PASSWD', 'CREDENTIAL')  # anywhere in a name, any letter case
SECRET_WORDS = {'KEY', 'PASS', 'PAT', 'AUTH', 'DSN', 'PWD', 'SIGNING', 'COOKIE', 'SESSION'}  # a whole word of a name


def secret_like(name, value=None):
    """True when a variable holds a secret: by its name (`my_token`, `STRIPE_KEY`, `DB_PASS`, `GITHUB_PAT`; not `PATH`
    or `KEYBOARD`) or by its value, an address with a sign-in in it (`DATABASE_URL`). A name pattern is a net, not a
    boundary. Never passed to an agent, whatever `agent_env` lists."""
    up = str(name).upper()
    value = os.environ.get(name, '') if value is None else str(value)
    if any(p in up for p in SECRET_PARTS) or SECRET_WORDS & set(up.split('_')):
        return True
    return '://' in value and '@' in value.split('://', 1)[1].split('/', 1)[0]


def clean_env(extra=()):
    """A child environment from an allowlist: BASE_ENV, LC_* and the named extras; nothing else passes."""
    keep = set(BASE_ENV) | set(extra)
    return {k: v for k, v in os.environ.items() if k in keep or k.startswith('LC_')}


def project_root():
    return Path(os.environ.get('FACTORY_ROOT') or os.getcwd()).resolve()


def refuse_inside_agent(what):
    """The owner's commands (an approval, a decision, a resume) refuse when the runner has marked this process as part
    of an agent's run, however the agent reached them. The hook refuses any command that names or clears the mark; a
    program the agent writes that clears it is what only the container stops."""
    if os.environ.get('FACTORY_AGENT_RUN'):
        raise FactoryError(
            "This is the owner's command (%s), and it was started inside an agent's run. "
            'Nothing was written, because an agent may not approve, decide or resume. '
            'The owner does this from the page, or from their own terminal outside any agent' % what
        )


CHAT_SAYS = "This is the owner's command. Type it yourself in a terminal; a chat's approval is not yours."


def need_terminal():
    """A typed answer needs a terminal: a pipe or a chat's input is not the owner."""
    if not sys.stdin or not sys.stdin.isatty():
        raise FactoryError(CHAT_SAYS)


def owner_asks(what, name):
    """What the owner's forward commands (an approval, a cut-over, a release, a resume) ask before they act: standard
    input must be a terminal, and the owner types the name of the thing. A chat that runs the command has no terminal.
    The stopping commands (halt, pause) never ask: stopping is safe from anywhere."""
    need_terminal()
    try:
        said = input('To %s, type its name (%s): ' % (what, name)).strip()
    except EOFError:  # the input ended (Ctrl-D): a plain refusal, as everywhere else
        raise FactoryError('Nothing was done: the input ended before you typed %s' % name) from None
    if said != name:
        raise FactoryError('Nothing was done: what you typed is not %s' % name)


def master_write(facts, count, yes):
    """What may be written into docs/program/PRD.md, from the facts the reader of the file gives (the lines of its two
    markers, whether the begin marker is inside a fenced block, whether the file is a link, behind one or has a second
    name, whether it is the project's own and not the kit's template): 'refuse' for a link, for one marker standing
    alone, and for markers that stand twice, the wrong way round or fenced (the kit's reader would not see what is
    written); 'ask' when it is the project's own file and the owner has not said yes; '' when it may go on (the yes is
    typed at a terminal, here). With no markers it says '' (`master_collision` refuses), unless `adding` is set:
    set-up asks the same yes for the two marker lines it adds."""
    b, e = facts['begin'], facts['end']
    both = b and e
    if (
        facts.get('linked')
        or bool(b) != bool(e)
        or (both and (len(b) > 1 or len(e) > 1 or b[0] > e[0] or facts['fenced']))
    ):
        return 'refuse'
    if not (both or facts.get('adding')):  # no markers: refused elsewhere, unless set-up is about to add them
        return ''
    if not facts['own']:
        return ''
    if not yes:
        return 'ask'
    owner_asks('write %d lines into docs/program/PRD.md' % count, 'yes')
    return ''


def halt_file(root):
    """The team halt marker: written by a security-class block, removed only by `factory resume`."""
    return Path(root) / '.factory' / 'halt'


def merge_halt_file(root):
    """The merge job's halt marker (K1-3): written when main's tree after a merge differs from the tree the job
    graded; while it exists the job merges nothing and health is red. A person clears it (`merge-job --clear`)."""
    return Path(root) / '.factory' / 'merge-halt'


def lift_merge_halt(root):
    """The one remover of the merge halt marker, for `merge-job --clear` and the page's button: whatever is at the path
    goes (a folder with what is in it), so a halt that is not a plain file can be lifted too."""
    p = merge_halt_file(root)
    shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink(missing_ok=True)


def merge_halted(root):
    """The one reader of the merge halt marker: '' when there is none, else why. A marker that is empty or cannot be
    read still means stopped, for the page and the machine pass alike."""
    p = merge_halt_file(root)
    if not os.path.lexists(p):
        return ''
    try:
        return p.read_text(encoding='utf-8').strip() or 'the halt marker is empty: a person lifts it'
    except (OSError, UnicodeError) as e:
        return 'the halt marker cannot be read (%s): a person lifts it' % type(e).__name__


class HaltedBefore(Exception):
    """A halt stood when something was about to be written or run: it was not, and what it was for is as it was."""


def landing_stop(root):
    """Why nothing may be written or run now, else '': the landing halt (the owner's halt raises it with the team's)."""
    return merge_halted(root)


def config_path(root=None):
    return Path(root or project_root()) / '.factory' / 'config.json'


# The owner's choices on a parked card: the one definition. The record values, the page's buttons, the comment, the
# machine's reader and `release` all read these (tests/test_attacks_sf13.py holds them to it).
CHOICES = ('drop', 'simpler', 'more', 'retry', 'accept', 'restore')
CONTROL_VALUES = ('pause', 'resume', 'first', 'other', 'auto', 'takeover', 'halt') + tuple(
    'max-%d' % n for n in range(1, 33)
)
RECORD_VALUES = ('approve', 'hold') + CHOICES + ('promote', 'reopen', 'handled', 'retest') + CONTROL_VALUES
AGENT_ACCOUNTS = ('builder', 'reviewer', 'reviewer2', 'merger')  # the logins agents and the merge job act as


def agent_logins(cfg):
    """The lower-case logins that are agents. The runner's account is not one: it is the login of the person who
    runs the factory, so it may trust a card, own the project and merge by hand."""
    acc = (cfg or {}).get('accounts') or {}
    return {str(acc.get(k) or '').lower() for k in AGENT_ACCOUNTS} - {''}


def owner_barred(cfg):
    """The lower-case logins the owner may not approve under: the agents'. In practice the agents run as the owner, so
    the owner's own sign-in may be the one that lands work (and then approves too); in real work it may not."""
    acc, agents = (cfg or {}).get('accounts') or {}, agent_logins(cfg)
    lander = str(acc.get('merger') or '').lower()
    others = {str(acc.get(k) or '').lower() for k in AGENT_ACCOUNTS if k != 'merger'}
    if (
        (cfg or {}).get('mode') == 'practice'
        and lander
        and lander == str(acc.get('runner') or '').lower()
        and lander not in others
    ):
        return agents - {lander}
    return agents


# the job each role does: the table `jobs` in the config names its side and model
JOB_OF_ROLE = {
    'spec_writer': 'spec_writer',
    'builder': 'builder',
    'readback': 'builder',  # the builder's own side and model
    'recut': 'planner',
    'spec_checker': 'checker',
    'build_checker': 'checker',
    'spec_reviewer': 'reviewer',
    'spec_reviewer2': 'reviewer',
    'reviewer': 'reviewer',
    'reviewer2': 'reviewer',
}


def refusal(error):
    """One line for an `OSError` (what and which file) or a text that is not UTF-8 (the file named, and what to do):
    `read_text` has the file as `self`, the error itself does not say."""
    if not isinstance(error, UnicodeDecodeError):
        return '%s%s' % (error.strerror or error, ': %s' % error.filename if error.filename else '')
    name, tb = 'a file', error.__traceback__
    while tb:
        if tb.tb_frame.f_code.co_name == 'read_text' and 'self' in tb.tb_frame.f_locals:
            name = os.path.relpath(os.fspath(tb.tb_frame.f_locals['self']))
        tb = tb.tb_next
    return '%s is not UTF-8 text: save it as UTF-8, then run the command again' % name


def maker(cfg, who='machine'):
    """The account that makes a mark: the machine's (`accounts.merger`) or the runner's (`accounts.runner`), whoever
    computes the page. '' when it is not set: every reader then believes nothing, a null creator included."""
    return (cfg['accounts'].get('runner' if who == 'runner' else 'merger') or '').lower()


def makers(cfg):
    """The accounts a record or mark that decides is believed from: the machine's and the runner's, never a builder's or
    a reviewer's. Empty when neither is named."""
    return {maker(cfg), maker(cfg, 'runner')} - {''}


def made_by(gh, sha, context, who):
    """The statuses `context` on `sha`, newest first, made by one of the accounts `who` (a null creator is nobody)."""
    return (
        s
        for s in gh.statuses(sha) or []
        if s.get('context') == context and ((s.get('creator') or {}).get('login') or '').lower() in who
    )


def status_held(gh, sha, context, state, description):
    """True when the account that runs already holds exactly this status (state and text) as its latest `context` on
    `sha`. Every status a pass posts is posted only when this is False, so a change that keeps waiting is not written
    again and is not activity."""
    me = gh.login().lower()
    for s in made_by(gh, sha, context, {me}):  # newest first
        return s.get('state') == state and (s.get('description') or '') == description[:140]
    return False


def side_of(cfg, role, risky=False):
    """The model side (primary or secondary) a role runs on: the one place that asks. The launch, the other family at
    the end of the ladder, the runner's side-wide wait and the relay all call it. A risky task is built by
    the risky builder."""
    job = 'risky_builder' if role == 'builder' and risky else JOB_OF_ROLE.get(role)
    entry = (cfg.get('jobs') or {}).get(job)
    return (entry.get('side') if isinstance(entry, dict) else None) or ROLES[role][0]


def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


LOGIN_ENV = {k: 'FACTORY_%s_LOGIN' % k.upper() for k in ('builder', 'reviewer', 'reviewer2', 'merger')}


def with_env_logins(cfg, env=None):
    """Accounts left empty in the config are read from FACTORY_<ROLE>_LOGIN on this machine, so a project can keep
    its people's logins out of the repository. A login in the config always wins. The merge job reads its rules
    from the config on main only, so `merge_mode: job` needs the logins in the config."""
    env = os.environ if env is None else env
    acc = dict(cfg['accounts'])
    for key, var in LOGIN_ENV.items():
        if not acc.get(key) and isinstance(env.get(var), str) and env[var].strip():
            acc[key] = env[var].strip()
    return dict(cfg, accounts=acc)


def recorded_where(root, ref):
    """`sandbox.where` as main holds it, 'container' when it holds none: the owner's recorded choice of where agents
    run, never this working copy's own file (what an agent can write is not a choice)."""
    from . import sandbox

    base = root or project_root()
    shown = git(base, 'show', '%s:%s' % (ref, config_path(base).relative_to(base)), check=False).stdout
    try:
        on_main = json.loads(shown or '{}')
    except ValueError:
        return 'container'
    box = on_main.get('sandbox') if isinstance(on_main, dict) else None
    return box['where'] if isinstance(box, dict) and box.get('where') in sandbox.WHERES else 'container'


def random_name(name):
    """True for a long name with no word in it: a run of 20 with no separator, hex, a UUID, digits through letters."""
    if len(name) < 20:
        return False
    if re.search(r'[A-Za-z0-9]{20,}', name):  # no separator in a run of twenty: no part of it is a word
        return True
    plain = re.fullmatch(r'[A-Za-z0-9+/=_.-]+', name) and re.search(r'\d', name) and not re.search(r'[a-z]{4}', name)
    return bool(re.fullmatch(r'[0-9a-fA-F-]{20,}', name) or plain)


def shown_key(name):
    """A settings name as it may be said: cut at 40, control characters escaped, none that is long and random or has the
    shape of a secret (the name, it with each separator a boundary, or what follows any separator)."""
    from . import leaks

    name = str(name)
    cuts = [name[m.end() :] for m in re.finditer(r'[^A-Za-z0-9]', name)]
    if random_name(name) or any(
        leaks.scan_text(x, [], 'builtin') for x in [name, re.sub(r'[^A-Za-z0-9]', ' ', name)] + cuts
    ):
        return 'a setting whose name looks like a secret'
    return ascii(name[:40])[1:-1]


def older_keys(cfg):
    """The settings an older version of the kit wrote and this one no longer has: the names on the list the package
    keeps (letter case ignored). Any other unknown name stays refused. [] with a stamp: a file set-up wrote and a hand
    then changed is not an older one."""
    from freshstart import oldkeys  # at the call: the list is data the package keeps

    said = [p[: p.index(' is not a setting')] for p in kind_problems(cfg) if 'is not a setting the kit knows' in p]
    return [] if cfg.get('kit_setup') else [k for k in said if k.lower() in oldkeys.NAMES]


def load_config(root=None):
    p = config_path(root)
    try:
        raw = json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else {}
    except ValueError as e:
        raise FactoryError('%s is not valid JSON: %s. Run set-up to start afresh' % (p, e)) from None
    except OSError as e:
        raise FactoryError('cannot read %s: %s' % (p, e.strerror or e)) from None
    if not isinstance(raw, dict):
        raise FactoryError('%s must hold a JSON object, not %s' % (p, type(raw).__name__))
    ref = 'refs/remotes/origin/%s' % (raw.get('main') or DEFAULTS['main'])
    cfg = apply_profile(merge(DEFAULTS, with_gate_profile(raw, root, ref)))
    if cfg.get('mode') == 'real' and isinstance(cfg.get('sandbox'), dict):  # only real work has a place to choose
        cfg['sandbox'] = dict(cfg['sandbox'], where=recorded_where(root, ref))
    return cfg if kind_problems(cfg) else with_env_logins(cfg)  # a wrong kind is said by the caller, not crashed on


PROFILES = {'': {}, 'cross-family': {'require_two_families': True, 'spec_review': 'always'}}


PROFILE_DIR = Path(__file__).resolve().parent.parent.parent / 'profiles'
PACK_PROFILE = re.compile(r'\.factory/packs/[^/]+/profiles/([\w.-]+)\.json')


def pack_profiles(root, ref):
    """[(name, data)] of the profiles the project's packs hold on `ref` (main), in the order of the packs' names. The
    one reader of them: a pack's profile is read from main only, so a change cannot give itself a gate."""
    if root is None or ref is None:
        return []
    r = git(root, 'ls-tree', '-r', '--name-only', ref, '--', '.factory/packs/', check=False)
    out = []
    for path in sorted(x for x in r.stdout.splitlines() if PACK_PROFILE.fullmatch(x)):
        try:
            data = json.loads(git(root, 'show', '%s:%s' % (ref, path)).stdout)
        except ValueError:
            data = None
        if not isinstance(data, dict) or not isinstance(data.get('settings', {}), dict):
            raise FactoryError('%s on main is not a JSON object with its settings as an object' % path)
        out.append((PACK_PROFILE.fullmatch(path).group(1), data))
    return out


PACK_KEYS = (
    'about',
    'all_cmd',
    'fixtures',
    'test_roots',
    'launcher',
    'module_form',
    'expects',
)  # all a pack's profile may set: how its tool runs and reports
PACK_SETTINGS = tuple(
    'acceptance_test_cmd acceptance_norun_patterns acceptance_ran_patterns acceptance_passed_patterns '
    'acceptance_failed_patterns acceptance_empty_patterns runner_files runner_lines'.split()
)


def gate_profiles(root=None, ref=None):
    """{name: profile}: the files of `profiles/` in the kit, then the profiles of the project's packs on `ref`. A pack
    sets only how its own tool runs and reports (`PACK_KEYS`, `PACK_SETTINGS`): what is tested and how code is judged
    is the kit's, so a key of any other kind is dropped, and a profile with the name of a kit's is not read."""
    out = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in sorted(PROFILE_DIR.glob('*.json'))}
    for name, data in pack_profiles(root, ref):
        if name not in out:
            out[name] = {k: data[k] for k in PACK_KEYS if k in data}
            out[name]['settings'] = {k: v for k, v in data.get('settings', {}).items() if k in PACK_SETTINGS}
    return out


def command_words(cmd):
    """The words of a command that is run with no shell (a judging command): the one splitter, so a quote that never
    closes is one sentence (FactoryError), never a raw error from wherever the command is read."""
    try:
        return shlex.split(cmd)
    except ValueError as e:
        raise FactoryError('%r cannot be read as a command (%s): close its quotes' % (cmd[:60], e)) from None


CODES = re.compile(
    r'\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)'
)  # CSI (colour, cursor) and OSC (title, link)


def strip_codes(text):
    """`text` without its terminal control codes: a runner colours or moves the cursor when it thinks a person reads,
    and the patterns that read its report are written for the words. The grade and the recorder of the fixtures both
    read through this, so the fixtures show the kit what the grade sees."""
    return CODES.sub('', text)


def norun_line(lines, patterns):
    """The output line that says the test did not run (syntax, import or collection error, no tests), or ''. An
    earlier pattern wins, so the config lists the most telling pattern first."""
    for p in patterns:
        for line in lines:
            if re.search(p, line):
                return _around(line.strip(), p)
    return ''


def _around(line, pattern, width=200):
    """The line, or past `width` the part of it with the words that matched: a long folder in front of a runner's own
    line (`/a/long/folder/python3: No module named pytest`) never cuts off the words that say why."""
    if len(line) <= width:
        return line
    m = re.search(pattern, line)
    start = max(0, m.end() - width // 2) if m else 0  # the match's last words, and what follows them
    if not start:
        return line[: width - 3] + '...'
    if len(line) - start <= width - 3:  # the rest of the line fits: its end, whole
        return '...' + line[3 - width :]
    return '...' + line[start : start + width - 6] + '...'


def with_gate_profile(raw, root=None, ref=None):
    """The config as written plus the gate profile's settings for every key the config does not set itself, and every
    profile (`_profiles`) for the code that reads their other keys."""
    name = (raw or {}).get('gate_profile') or 'python-unittest'
    profiles = gate_profiles(root, ref)
    if name not in profiles:
        raise FactoryError('gate_profile %r is not one of: %s' % (name, ', '.join(sorted(profiles))))
    cfg = dict(profiles[name].get('settings', {}), **(raw or {}), _profiles=profiles)
    if 'acceptance_test_cmd' in (raw or {}) and 'judge_cmd' not in raw:
        cfg['judge_cmd'] = ''  # a command written by hand is the runner: the profile's judge is for the profile's own
    gates = [g for g in (raw or {}).get('gates') or [] if isinstance(g, dict)]
    own = [
        t
        for g in gates
        if g.get('profile') in profiles
        for t in profiles[g['profile']]['settings'].get('acceptance_tests') or DEFAULTS['acceptance_tests']
    ]
    if (
        own
    ):  # each gate's own tool: its tests are in scope too (`_project_tests`: the project's own, the default gate's)
        cfg['_project_tests'] = cfg.get('acceptance_tests') or DEFAULTS['acceptance_tests']
        cfg['acceptance_tests'] = list(dict.fromkeys(cfg['_project_tests'] + own))
    if 'acceptance_paths' not in (raw or {}) and cfg.get(
        'acceptance_tests'
    ):  # where the specs live is where its tests are
        cfg['acceptance_paths'] = sorted({g.rsplit('/', 1)[0] if '/' in g else g for g in cfg['acceptance_tests']})
    return cfg


LEVELS = ('quick', 'standard', 'strongest')  # a job's level, lowest first (modelchoice asks the tools which work)


def jobs_problems(cfg):
    out = []
    for name, entry in cfg['jobs'].items():
        if name not in DEFAULTS['jobs']:
            out.append('jobs.%s is not a job (%s)' % (name, ', '.join(sorted(DEFAULTS['jobs']))))
        elif not isinstance(entry, dict):
            out.append('jobs.%s must be an object with a side and a model' % name)
        else:
            if entry.get('side') not in ('primary', 'secondary'):
                out.append('jobs.%s names the side %r: it is primary or secondary' % (name, entry.get('side')))
            if not isinstance(entry.get('model', ''), str):
                out.append("jobs.%s.model must be text (the model name, or empty for the tool's own)" % name)
            if entry.get('tier', '') not in ('',) + LEVELS:
                out.append('jobs.%s.tier is quick, standard or strongest' % name)
    return out


def apply_profile(cfg):
    """A profile's settings win over the same keys set by hand: a profile is a promise about the route."""
    return merge(cfg, PROFILES.get(cfg.get('profile') or '', {}))


AT_MOST = {'goal_replans_max': 50}  # the highest a counted setting may be set to
ITEMS = {
    'trusted_cards': int,
    'services': dict,
    'acceptance_fail_codes': int,
    'gates': dict,
}  # what a list holds; else text


def own_keys_in(cfg):
    """The keys of a settings file that the kit does not know: a project's own, when they were there before set-up
    ran (set-up lists them under own_keys; one that appears later is refused as a likely typing mistake)."""
    return sorted(k for k in cfg if k not in DEFAULTS and k != 'grade_wrapper' and not k.startswith('_'))


def kind_problems(cfg, choices=True):
    """The one check of every setting's kind and allowed values: a wrong one is a problem, never a default. With
    `choices` false only the kinds are judged: a wrong kind stops the other checks, a wrong choice does not."""
    out = []
    for k, d in DEFAULTS.items():
        v = cfg.get(k, d)
        if k in ALLOWED and not choices:
            continue
        if k in ALLOWED:
            ok, want = v in ALLOWED[k], ' or '.join(repr(x) if x else 'empty' for x in ALLOWED[k])
        elif k.endswith('_cmd') or k == 'approval_sync':
            ok = isinstance(v, str) or (isinstance(v, list) and all(isinstance(x, str) for x in v))
            want = 'text or a list'
        elif isinstance(d, bool):
            ok, want = isinstance(v, bool), 'true or false'
        elif isinstance(d, (int, float)):
            whole = isinstance(d, int) and not k.endswith(
                ('_minutes', '_seconds', '_hours')
            )  # a count is a whole number
            ok = (
                isinstance(v, int if whole else (int, float))
                and not isinstance(v, bool)
                and v >= (1 if whole and d else 0)
                and (v or not d)
                and v <= AT_MOST.get(k, v)
            )
            want = ('a whole number above zero' if whole else 'a number above zero') + (
                ' and at most %d' % AT_MOST[k] if k in AT_MOST else ''
            )
        elif isinstance(d, list):
            ok, want = isinstance(v, list) and all(isinstance(x, ITEMS.get(k, str)) for x in v), 'a list of its kind'
        else:
            ok, want = isinstance(v, type(d)), {str: 'text', dict: 'an object'}[type(d)]
        if not ok:
            out.append('%s must be %s, not %r' % (k, want, str(v)[:30]))
    from freshstart import oldkeys  # at the call: the list is data the package keeps

    out += [
        '%s is not a setting the kit knows%s'
        % (
            shown_key(k),
            ' (an older version of the kit wrote it)' if oldkeys.near(k) else ' (did you mean %s?)' % m[0] if m else '',
        )
        for k in cfg
        if k not in DEFAULTS
        and k != 'grade_wrapper'
        and not k.startswith('_')  # grade_wrapper has its own line below
        and k not in (cfg.get('own_keys') or [])
        for m in [difflib.get_close_matches(k, DEFAULTS, 1)]
    ]
    from . import sandbox  # the numbers of the box and its budget are settings too (sandbox imports this module)

    for sect in ('agent_budget', 'sandbox'):
        for k, v in (cfg.get(sect) if isinstance(cfg.get(sect), dict) else {}).items():
            if isinstance(sandbox.DEFAULTS.get(k, sandbox.LIMITS.get(k)), (int, float)) and not (
                isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0
            ):
                out.append('%s.%s must be a number above zero, not %r' % (sect, k, str(v)[:30]))
    rt = cfg['sandbox'].get('runtime') if isinstance(cfg.get('sandbox'), dict) else None
    if rt not in (None, '', *sandbox.RUNTIMES):
        out.append(
            'sandbox.runtime must be %s or %s, not %r'
            % (', '.join(sandbox.RUNTIMES[:-1]), sandbox.RUNTIMES[-1], str(rt)[:30])
        )
    from . import use

    out += use.problems(cfg)
    ma = cfg['sandbox'].get('model_access') if isinstance(cfg.get('sandbox'), dict) else None
    if ma not in (None, *sandbox.ACCESS):
        out.append('sandbox.model_access must be %s or %s, not %r' % (*sandbox.ACCESS, str(ma)[:30]))
    return out


REPO_NAME = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')  # what GitHub allows in an owner and a repository name


def config_problems(cfg, root=None):
    """Everything that would make the runner act on a wrong basis. Empty means usable. `root` is the project (the
    folder the factory was started in when none is given): the deploy answer is checked against its files."""
    if kind_problems(cfg, False):  # a setting of the wrong kind stops the check here: nothing below is run on it
        return kind_problems(cfg)
    out = (
        agentguard.codeok.kind_problems(cfg)
        + jobs_problems(cfg)
        + [
            '%s is Infinity or not a number: it must be a number' % k
            for k, v in cfg.items()
            if isinstance(v, float) and not math.isfinite(v)
        ]
    )
    if not isinstance(cfg.get('repo'), str) or not REPO_NAME.fullmatch(cfg['repo']):
        out.append('repo must be owner/name, with only letters, digits, dashes, dots and underscores')
    lab = cfg.get('label')
    if isinstance(lab, str) and (
        not lab.strip()
        or len(lab) > 50
        or lab != lab.strip()
        or lab[0] in '-/'
        or any(c in lab for c in ' ,/')
        or any(ord(c) < 32 or ord(c) == 127 for c in lab)
    ):
        out.append(
            'label is not a label GitHub takes: no spaces, commas or slashes, no start with a dash, no control '
            'characters, at most 50 characters'
        )
    if 'grade_wrapper' in cfg or '_wrapper' in cfg:
        out.append('grade_wrapper is never read from a config file: the owner sets FACTORY_GRADE_WRAPPER')
    acc = cfg['accounts']
    if any(not isinstance(acc.get(k, ''), str) for k in ('builder', 'reviewer', 'reviewer2')):
        return out + ['accounts.builder, reviewer and reviewer2 must be GitHub login strings']
    for k in ('builder', 'reviewer'):
        if not acc.get(k):
            out.append('accounts.%s is not set' % k)
    if not isinstance(acc.get('merger', ''), str):
        out.append('accounts.merger must be a GitHub login string')
    if not acc.get('merger') and (
        cfg.get('merge_mode') == 'job' or 'machine' == cfg.get('checks_on') or cfg.get('staging_cmd')
    ):
        out.append(' '.join(NO_MACHINE))
    two = (
        cfg.get('accounts_pool') == 'two'
    )  # the reviewer may land too: the keys' powers, not the account, keep them apart
    out += ['owners and approval_accounts must name GitHub logins: one entry is blank'] * any(
        not str(x).strip() for x in list(cfg.get('owners') or []) + list(cfg.get('approval_accounts') or [])
    )
    same = two and str(acc.get('merger') or '').strip().lower() == str(acc.get('reviewer') or '').strip().lower()
    held = {}  # login -> the roles that use it
    for k in AGENT_ACCOUNTS:
        if isinstance(acc.get(k), str) and acc[k] and not (same and k == 'merger'):
            held.setdefault(acc[k].strip().lower(), []).append(k)
    out += [
        'the roles %s share the account %s, but builder, reviewer, reviewer2 and merger must be different GitHub '
        'accounts: no one reviews their own work'
        % (' and '.join(roles), who)
        + ' (accounts_pool "two" lets the reviewer also be the merger and the runner)' * (not two)
        for who, roles in held.items()
        if len(roles) > 1
    ]
    mine = {
        str(x).strip().lstrip('@').lower() for x in cfg.get('owners') or []
    }  # real work: no account the machine or an agent holds
    out += [  # is an owner's own sign-in (@name and name are one login)
        "in real work the %s account %s is also an owner: the machine would hold an owner's own sign-in"
        % (' and '.join(r), who)
        for who, r in held.items()
        if cfg.get('mode') == 'real' and who.lstrip('@') in mine
    ]
    out += [  # the old automation's accounts are compared by login, so an entry that is none would match nothing
        'old_agent_accounts holds %r, which is not a GitHub login' % str(x)[:40]
        for x in cfg.get('old_agent_accounts') or []
        if not isinstance(x, str)
        or not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\[bot\])?', x.strip().lstrip('@'))
    ]
    run = acc.get('runner')
    if isinstance(run, str) and run.lower() in {
        str(acc.get(k) or '').strip().lower() for k in ('builder', 'reviewer2') + (() if two else ('reviewer',))
    } - {''}:  # its marks are believed: no agent may hold them
        out.append(
            'accounts.runner must not be the builder, reviewer or reviewer2 account: what it marks is believed, so '
            'an agent holding that account could mark its own work'
        )
    if cfg.get('infra_plan_cmd') or cfg.get('infra_apply_cmd') or cfg.get('infra_drift_cmd'):
        from infra import words as infra_words

        out += [infra_words.NOT_ON_MACHINE] * (cfg.get('checks_on') != 'machine')
        out += [infra_words.APPLY_NEEDS_PLAN] * bool(cfg.get('infra_apply_cmd') and not cfg.get('infra_plan_cmd'))
        out += [infra_words.APPLY_NEEDS_STAGING] * bool(cfg.get('infra_apply_cmd') and not cfg.get('staging_cmd'))
        out += [infra_words.NEEDS_BACKEND] * (not cfg.get('infra_backend'))
        out += [infra_words.NEEDS_SHOW] * (not cfg.get('infra_show_cmd'))
        from sfk import infrarules

        out += [
            infra_words.IN_REPO % (k, w)
            for k in ('infra_plan_cmd', 'infra_show_cmd', 'infra_apply_cmd')
            if (w := infrarules.inside(cfg.get(k)))
        ]
    models = cfg['models']
    for side in ('primary', 'secondary'):
        m = models.get(side) or {}
        if not isinstance(m, dict):
            out.append('models.%s must be an object with family and command' % side)
            models = dict(models, **{side: {}})
            continue
        if not m.get('family'):
            out.append('models.%s.family is not set' % side)
        if not isinstance(m.get('command'), list) or not m['command']:
            out.append('models.%s.command must be a non-empty list (the prompt is sent on stdin)' % side)
    profile = cfg.get('profile') or ''
    fam = {s: str((models.get(s) or {}).get('family', '')).lower() for s in ('primary', 'secondary')}
    jobsides = {  # the sides the `jobs` setting gives the building and the reviewing jobs, not the fixed table
        'building': {side_of(cfg, r, k) for r, k in (('spec_writer', 0), ('builder', 0), ('builder', 1))},
        'reviewing': {side_of(cfg, 'reviewer')},
    }
    same = {fam.get(a) for a in jobsides['building']} & {fam.get(b) for b in jobsides['reviewing']} - {None, ''}
    if (cfg['require_two_families'] or profile == 'cross-family') and same:
        out.append(
            'the building jobs (side %s) and the reviewing job (side %s) are both family %r: the reviewing model must'
            ' be a different family from the building one (%s)'
            % (
                '/'.join(sorted(jobsides['building'])),
                '/'.join(sorted(jobsides['reviewing'])),
                min(same),
                'the cross-family profile' if profile else 'require_two_families is true',
            )
        )
    if profile == 'cross-family' and cfg['spec_review'] != 'always':
        out.append('the cross-family profile reviews every spec: spec_review must be always')
    from . import setupstops

    root = root or project_root()
    from freshstart import repo as repo_words  # the sentences are the package's

    if found := setupstops.deploy_unproven(cfg, root):
        said = (
            setupstops.stands(cfg, root, setupstops.DEPLOY_ITEM)[1]
            or setupstops.stands(cfg, root, setupstops.VOUCH_ITEM)[1]
        )
        out.append(repo_words.no_needs(found, said))
    if cfg.get('mode') == 'practice' and setupstops.may_go_live(cfg, root):
        out.append(repo_words.practice_stop(cfg, root))
    sd = cfg.get('signin_dirs')
    if any(k not in ('primary', 'secondary') or not isinstance(v, str) or not v for k, v in sd.items()):
        out.append('signin_dirs names a folder (text) for primary or secondary, nothing else')
    other = cfg.get('other_family')
    if not isinstance(other, dict) or any(
        other.get(a) not in models or other.get(a) == a for a in ('primary', 'secondary')
    ):
        out.append('other_family must name, for primary and for secondary, the other entry of models')
    pats = cfg.get('wait_patterns')
    if not isinstance(pats, dict) or not all(isinstance(v, str) for v in pats.values()):
        out.append('wait_patterns must map a reason to a regular expression')
    else:
        for name, pat in pats.items():
            try:
                re.compile(pat)
            except re.error:
                out.append('wait_patterns.%s is not a valid regular expression' % name)
    sides = cfg.get('side_waits')
    if not isinstance(sides, list) or not all(isinstance(x, str) for x in sides):
        out.append('side_waits must list the names of wait_patterns that hold a whole model side')
    rules = cfg.get('hook_rules', {})
    if not isinstance(rules, dict) or any(v not in HOOK_RULE_SEVERITIES for v in rules.values()):
        out.append('hook_rules must map hook rule names to halt, block or observe')
    else:
        from . import hook  # a rule that no block carries would silently do nothing (hook imports this module)

        out += [
            'hook_rules.%s is not a hook rule (known: %s)' % (str(r)[:30], ', '.join(hook.HOOK_RULES))
            for r in rules
            if r not in hook.HOOK_RULES
        ]
    if isinstance(pats, dict):  # a wait that names no pattern would never hold anything
        out += [
            '%s names %r, which is not in wait_patterns' % (k, str(w)[:30])
            for k in ('side_waits', 'network_waits')
            for w in (cfg.get(k) if isinstance(cfg.get(k), list) else [])
            if w not in pats
        ]
    waits = [c for c in cfg.get('required_checks') or [] if c in ('factory/review', 'factory/merge')]
    if waits:
        out.append(
            'required_checks must not name %s: the merge job posts them after the reviews the runner asks for'
            % ', '.join(waits)
        )
    return out + rule_problems(cfg)


HOOK_RULE_SEVERITIES = (
    'halt',
    'block',
    'observe',
)  # what an owner may set a hook rule to; the hook's own 'stop' is not one
POLICY_RULES = ('none', 'reviewer', 'two', 'owner')


def id_pattern_problem(pattern):
    """Why `pattern` cannot be the project's own id pattern, or ''. The plan wraps it in a group of its own, so one with
    a group of its own would shift which text is the id and which is the rest of the line."""
    try:
        groups = re.compile(str(pattern)).groups
    except re.error as e:
        return 'is not a pattern (%s)' % e
    return 'must not hold a group of its own: write (?:...) instead of (...)' if groups else ''


def rule_problems(cfg):
    """Problems in the merge job's rules (the keys it reads from main), after the one check of every setting."""
    out = kind_problems(cfg)
    if kind_problems(cfg, False):
        return out
    from . import gateprofile

    out += gateprofile.gate_problems(cfg)  # a bad gate or gate_env on main is refused: nothing is graded on it
    pol = cfg.get('risk_policy')
    if not isinstance(pol, dict) or any(v not in POLICY_RULES for v in pol.values()):
        out.append('risk_policy must map labels to one of %s' % ', '.join(POLICY_RULES))
    elif 'security' not in pol:
        out.append('risk_policy must keep a security rule: unknown labels count as security')
    if not isinstance(cfg.get('risk_paths'), dict) or not all(isinstance(v, str) for v in cfg['risk_paths'].values()):
        out.append('risk_paths must map globs to labels')
    for k in ('owners', 'approval_accounts', 'acceptance_paths', 'acceptance_tests', 'kit_paths'):
        if not isinstance(cfg.get(k), list) or not all(isinstance(x, str) for x in cfg[k]):
            out.append('%s must be a list of strings' % k)
    codes = cfg.get('acceptance_fail_codes')
    if not isinstance(codes, list) or not codes or not all(isinstance(c, int) and c > 0 for c in codes):
        out.append('acceptance_fail_codes must be a list of exit codes above zero')
    for k in (
        'acceptance_norun_patterns',
        'acceptance_ran_patterns',
        'acceptance_passed_patterns',
        'acceptance_failed_patterns',
        'acceptance_empty_patterns',
    ):
        pats = cfg.get(k)
        if not isinstance(pats, list) or not all(isinstance(x, str) for x in pats):
            out.append('%s must be a list of regular expressions' % k)
            continue
        for x in pats:
            try:
                re.compile(x)
            except re.error:
                out.append('%s has an invalid regular expression: %s' % (k, x))
    if cfg.get('approval_source') == 'records' and not cfg.get('approval_store'):
        out.append('approval_source is records, so approval_store must name the folder of the approval records')
    agents = owner_barred(cfg)  # an agent's account is never the owner, by records as by reviews (who_problem)
    merger = str((cfg.get('accounts') or {}).get('merger') or '').lower()
    for k in ('owners', 'approval_accounts'):
        for who in cfg.get(k) or []:
            if isinstance(who, str) and who.strip().lower() in agents:
                lands = ': that login also lands the work: approve under another login' * (
                    who.strip().lower() == merger
                )
                out.append(
                    '%s lists %s, which is an agent account: the owner approves on the page, '
                    "not with an agent's account%s" % (k, who, lands)
                )
    if cfg.get('id_pattern') and (why := id_pattern_problem(cfg['id_pattern'])):
        out.append('id_pattern %s' % why)
    d = cfg.get('hidden_checks_dir')
    if not isinstance(d, str) or (d and not d.startswith('/')):
        out.append('hidden_checks_dir must be empty or an absolute path outside the repository')
    if '{path}' not in str(cfg.get('hidden_check_cmd', '')):
        out.append('hidden_check_cmd must contain {path}')
    src = cfg.get('hidden_source_dir')
    if not isinstance(src, str) or (src and not src.startswith('/')):
        out.append('hidden_source_dir must be empty or an absolute path outside the repository')
    cmd = cfg.get('hidden_sync_cmd')
    if not isinstance(cmd, str) or (cmd and not ('{src}' in cmd and '{dst}' in cmd)):
        out.append('hidden_sync_cmd must be empty or contain {src} and {dst}')
    cmd = str(cfg.get('acceptance_test_cmd', ''))
    if not re.search(r'\{(path|class)\}', cmd):
        out.append('acceptance_test_cmd must contain {path} or {class}')
    try:
        command_words(cmd)
    except FactoryError as e:  # the judge reads its words: a quote that is never closed cannot be read
        out.append('acceptance_test_cmd ' + str(e).split("' ", 1)[1])
    return out


def now():
    s = os.environ.get('FACTORY_NOW')
    if s:
        return datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def fmt(t):
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def shell_argv(cmd, inside=False):
    """The argv that runs a project's own command, the one way at every entry (the gate, the machine's grade, a release
    step, a test server, set-up's proof): through `sh -c`, so `&&`, `||` and a pipe work; a command written as a list is
    quoted word by word into one line. Not used by commands that do not run project code (a secret store, a service
    check, the check commands the owner lists in `project_checks`, each a single text by its setting) nor by the sync
    command written as a list (a text one goes through here, with its `{store}` quoted for the shell) nor by the
    judging command with `shell=False` (mergejob.wrapped): its words run directly, by design."""
    return shell.argv(cmd if isinstance(cmd, str) else shlex.join(str(x) for x in cmd), inside)


GIT_DENY = re.compile(  # what can redirect where git reads or what it runs: never inherited by the kit's own git
    r'GIT_(DIR|WORK_TREE|COMMON_DIR|INDEX_FILE|EXTERNAL_DIFF|OBJECT_DIRECTORY|NAMESPACE|REPLACE_REF_BASE'
    r'|ALTERNATE_OBJECT_DIRECTORIES|CONFIG\w*)$'
)
KIT_GITCONFIG = str(Path(__file__).with_name('gitconfig'))  # the only global config the kit's git reads
NETWORK = ('fetch', 'push', 'ls-remote', 'clone', 'pull')
GIT_OPTIONS = (  # (a call may name its own hooks); no tidying started in the background mid-job by the kit's own git
    'core.hooksPath=/dev/null',
    'core.fsmonitor=false',
    'core.pager=cat',
    'gc.auto=0',
    'maintenance.auto=false',
)


AGENT_GIT = (('gc.auto', '0'), ('maintenance.auto', 'false'))  # an agent's git starts no tidying in the background


def git_settings(env, *pairs):
    """`env` with these (key, value) settings added to the pairs git reads from GIT_CONFIG_COUNT and its numbers."""
    n = int(env.get('GIT_CONFIG_COUNT') or 0)
    for i, (k, v) in enumerate(pairs, n):
        env['GIT_CONFIG_KEY_%d' % i], env['GIT_CONFIG_VALUE_%d' % i] = k, v
    env['GIT_CONFIG_COUNT'] = str(n + len(pairs))
    return env


def _file(path):
    try:
        return Path(path).read_text(encoding='utf-8').strip()
    except OSError:
        return ''


def tree_admin(path):
    """(git folder, tree) the project root recorded for the linked work tree that holds `path`, ('', '') when none:
    read from the root's `worktrees/*/gitdir`, never from the tree's own `.git`."""
    git_dir = Path(project_root(), '.git')
    if git_dir.is_file():  # the root is itself a linked tree: its git folder names the common one
        git_dir = Path(_file(git_dir).removeprefix('gitdir:').strip())
        git_dir = (git_dir / _file(git_dir / 'commondir')).resolve() if (git_dir / 'commondir').is_file() else git_dir
    trees = {
        os.path.realpath(os.path.dirname(_file(n))): str(n.parent) for n in Path(git_dir, 'worktrees').glob('*/gitdir')
    }
    here = Path(os.path.realpath(str(path)))
    return next(((trees[str(t)], str(t)) for t in (here, *here.parents) if str(t) in trees), ('', ''))


def safe_git(cmd, env=None):
    """(argv, env) for one git the kit starts, the one place that says how: no replace refs, hooks, file-system monitor
    or pager, no inherited variable that redirects it, a linked work tree named by the git folder the ROOT recorded
    (`--git-dir`, `--work-tree`), never by its own `.git` (a changed pointer raises FactoryError). `run` calls this."""
    env = {k: v for k, v in (os.environ if env is None else env).items() if not GIT_DENY.fullmatch(k)}
    env.update(
        GIT_NO_REPLACE_OBJECTS='1', GIT_CONFIG_GLOBAL=KIT_GITCONFIG, GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0'
    )
    if cmd[1:2] == ['--version']:
        return list(cmd), env  # reads no repository
    named = [a for a in cmd if a.startswith('core.hooksPath=')]
    opts = [
        x
        for o in GIT_OPTIONS + ('safe.directory=%s' % project_root(),)
        if not (o.startswith('core.hooksPath') and named)
        for x in ('-c', o)
    ]
    sub = next((a for i, a in enumerate(cmd[1:], 1) if a[:1] != '-' and cmd[i - 1] not in ('-C', '-c')), '')
    if sub in NETWORK and not any(a.startswith('credential.helper') for a in cmd):  # the sign-in the documents name
        opts += ['-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential']
    if sub in ('fetch', 'pull'):  # git 2.48+ writes origin/HEAD on a fetch: a look writes nothing
        opts += ['-c', 'remote.origin.followRemoteHEAD=never']
    where, tree = [], cmd[cmd.index('-C') + 1] if '-C' in cmd[:-1] else ''
    admin, top = tree_admin(tree) if tree else ('', '')  # a tree the root recorded: its folder is named, never found
    if admin:
        pointer = os.path.join(top, '.git')
        names = (
            os.path.isfile(pointer) and not os.path.islink(pointer) and _file(pointer).removeprefix('gitdir:').strip()
        )
        if not names or os.path.realpath(names) != os.path.realpath(admin):  # missing, a folder, a link or changed
            raise FactoryError("this work tree's git pointer was changed by a command that ran in it: %s" % tree)
        where = ['--git-dir=' + admin, '--work-tree=' + top]
    return [cmd[0]] + opts + where + list(cmd[1:]), env


OWN_WORKTREE = {'core.sparsecheckout': 'true', 'core.sparsecheckoutcone': 'false'}  # what hiding old files writes


def hiding_only(path):
    """True when a work tree's own configuration file holds nothing but the kit's hiding of old instruction files."""
    got = git(path.parent, 'config', '-f', str(path), '--list', check=False).stdout.lower().split('\n')
    return all(not x or OWN_WORKTREE.get(x.partition('=')[0]) == x.partition('=')[2] for x in got)


def git_control(root):
    """{what: value} of what can steer the kit's git: each setting (its file named), the shared hooks and info files,
    the replace refs. Accepted: the shared setting that lets a work tree have its own file (`extensions.worktreeConfig`
    true), and in that file only the two settings of hiding old instruction files."""
    lines = git(root, 'config', '--list', '--show-origin', '--includes', check=False).stdout.splitlines()
    refs = git(root, 'for-each-ref', '--format=%(refname) %(objectname)', 'refs/replace', check=False).stdout.split(
        '\n'
    )
    folder = Path(shared_git_folder(root))
    own = {str(p) for p in folder.glob('worktrees/*/config.worktree') if hiding_only(p)}  # origins: `file:<path>`
    files = [
        p
        for p in sorted([*folder.glob('hooks/*'), *folder.glob('info/*'), *folder.glob('worktrees/*/config.worktree')])
        if p.is_file() and str(p) not in own and p.parts[-2:] != ('info', 'refs')  # git's own listing for web serving
    ]
    found = {
        'setting ' + x.split('\t')[1].split('=')[0]: x.partition('=')[2]  # a key with no value: ''
        for x in lines
        if '\t' in x
        and x.split('\t')[0] != 'command line:'  # the kit's own -c, not a value that says "line:"
        and x.split('\t')[1].lower() != 'extensions.worktreeconfig=true'
        and x.split('\t')[0][5:] not in own
    }
    found.update(('%s/%s' % (p.parent.name, p.name), hashlib.sha256(p.read_bytes()).hexdigest()[:12]) for p in files)
    found.update(('replace ' + r.split(' ')[0], r) for r in refs if r)
    remotes = {k.split('.')[1] for k in found if k.startswith('setting remote.')}
    for k in [k for k in found if re.fullmatch(r'setting branch\..*\.(remote|merge|rebase)', k)]:  # a tracking branch
        if found[k] in remotes or found[k].startswith('refs/heads/') or found[k] in ('true', 'false'):
            del found[k]  # (push -u, gh pr create): it names a remote that is configured, or a branch
    return found


BASELINE = {}  # root -> what steers git as the job holding a tree there saw it at its start (in memory only)
ORIGIN = '.factory/state/git-origin'  # the address of a push that is not to GitHub, as the kit first pushed to it
RECORD = '.factory/state/git-altered.json'  # what a job's command changed, carried to the next jobs until cleared


def _changed(before, now):
    return [k for k in sorted(set(before) | set(now)) if before.get(k) != now.get(k)]


def _words(names):
    return (
        "a command of this change changed what steers this repository's git (%s): that is not a build, it is refused; "
        'undo it (`git config --unset <setting>`, `git replace -d <ref>`, the hook or info file) or accept it as yours '
        "with `factory resume` (in practice mode a change's own command can erase this record)" % ', '.join(names[:5])
    )


@contextmanager
def git_watch(root):
    """Around a job's tree: no start while an earlier job's change is neither undone nor accepted (`factory resume`);
    what steers git is held in memory as it is at the start, never in a file a command could write."""
    path, now = Path(root, RECORD), git_control(root)
    if path.is_file():
        held = json.loads(path.read_text(encoding='utf-8'))
        if _changed(held['before'], now):
            raise FactoryError(_words(held['names']))
        path.unlink()  # back as it was
    BASELINE[str(root)] = now
    try:
        yield now
    finally:
        BASELINE.pop(str(root), None)


def git_altered(root):
    """'' while what steers git is as the job's start held it, else the words for refusing the job (recorded, so the
    next job says it too). Called after every phase in which a project command ran, and before a network command."""
    before = BASELINE.get(str(root))
    names = _changed(before, git_control(root)) if before is not None else []
    if names:
        path = Path(root, RECORD)
        path.parent.mkdir(parents=True, exist_ok=True)
        textio.write_text(path, json.dumps({'before': before, 'names': names}))
    return _words(names) if names else ''


def git_accept(root):
    """The owner accepts what an earlier job's command changed (`factory resume`): True when there was one."""
    path = Path(root, RECORD)
    return path.is_file() and not path.unlink()


class TreeLink(FactoryError):
    """A link of a work tree leads out of it: a command of the change left it there."""


def links_out(tree, kept=()):
    """'' when no symbolic link of the work tree leads out of it and nothing in it is other than a file, a folder or a
    link, else the words for refusing the job. `kept` names the links the kit made itself (an installed-dependencies
    folder linked into a scratch copy)."""
    top = os.path.realpath(tree)
    for here, dirs, files in os.walk(tree):
        for name in [n for n in dirs + files if n not in kept]:
            link = os.path.join(here, name)
            mode = stat.S_IFMT(os.lstat(link).st_mode)
            out = mode == stat.S_IFLNK and os.path.commonpath([top, os.path.realpath(link)]) != top
            if out or mode not in (stat.S_IFLNK, stat.S_IFDIR, stat.S_IFREG):  # a pipe, a socket, a device
                what = 'a link that leaves the work folder' if out else 'a file that is not a file'
                return '%s: %s: that is not a build, it is refused' % (what, os.path.relpath(link, tree))
    return ''


def job_guard(work, made, root):
    """The guards of a job's tree, in order: the commit moved, what steers git changed, a link out of the folder.
    '' or the words for refusing the job. Called after every phase in which a project command ran."""
    return unmoved(work, made) or git_altered(root) or links_out(work)


def tree_path(tree, rel):
    """`rel` in `tree` for the kit to read or write after a command ran there: refused when it, or a folder on the
    way, is a link that leaves the tree."""
    path, top = os.path.join(tree, rel), os.path.realpath(tree)
    if os.path.islink(path) or os.path.commonpath([top, os.path.realpath(path)]) != top:
        raise TreeLink('a link of the work folder leads out of it: %s' % rel)
    return path


def _regular(path, flags):
    """An open descriptor of `path` that is one file of its own: never a link, a pipe, a device, or a file the owner's
    other folders hold under a second name (a hard link)."""
    try:
        fd = safeopen.open_file(path, flags)
    except OSError as e:
        if e.errno in (errno.ENXIO, errno.ELOOP, errno.ENOTDIR, errno.EISDIR, errno.EOPNOTSUPP, errno.ENOTSUP):
            # a pipe nobody reads, a link, a folder; a socket (a Mac says 'operation not supported')
            raise TreeLink('the work folder holds a file that is not a file of its own: %s' % path) from None
        raise
    seen = os.fstat(fd)
    if not stat.S_ISREG(seen.st_mode) or seen.st_nlink > 1:
        os.close(fd)
        raise TreeLink('the work folder holds a file that is not a file of its own: %s' % path)
    return fd


def tree_read(tree, rel, **kw):
    with os.fdopen(_regular(tree_path(tree, rel), os.O_RDONLY), 'r', **kw) as f:
        return f.read()


def tree_write(tree, rel, text):
    """Write `text` to `rel` in `tree`, never through a link, a pipe or a hard link (checked before it is emptied)."""
    with os.fdopen(_regular(tree_path(tree, rel), os.O_WRONLY | os.O_CREAT), 'w') as f:
        f.truncate(0)
        f.write(text)


def unmoved(tree, recorded):
    """'' when the work tree is where the job left it (its commit is `recorded` and its index holds that commit's tree),
    else the words for refusing the job. Called after every phase in which a project command ran."""
    head = git(tree, 'rev-parse', 'HEAD', check=False)
    if head.returncode == 126:
        return head.stderr  # the git pointer was changed
    if (
        head.stdout.strip() != recorded
        or git(tree, 'diff-index', '--cached', '--quiet', recorded, check=False).returncode
    ):
        return "a command of this change moved the work tree's commit: that is not a build, it is refused"
    return ''


def run(cmd, cwd=None, env=None, stdin=None, timeout=None):
    """Run a command; never raises on a non-zero exit (callers decide). A timeout returns code 124. Git goes through
    `safe_git` (a work tree whose git pointer was changed answers code 126). The command is the leader of a process
    group of its own, and the whole group ends however the call is left (a timeout, an exception, a stop signal through
    `adapters.guard`), so a project's test process never outlives the kit."""
    from .adapters import run_tracked  # adapters imports this module

    if cmd and cmd[0] == 'git':
        try:
            cmd, env = safe_git(cmd, env)
        except FactoryError as e:
            return subprocess.CompletedProcess(cmd, 126, '', str(e))
    return run_tracked(cmd, cwd, env, stdin, timeout, record=False)


MEMO = []  # holds one dict while a pass runs: what git said of a commit, which cannot change within the pass
REFTOKEN = re.compile(
    r'((?:refs/remotes/|origin/)[\w./-]+|[0-9a-f]{40})(:.*)?$'
)  # a remote ref or a commit, and a path
READS = ('show', 'rev-parse', 'ls-tree')  # what the memo keeps; any other git command forgets where the refs point


def one_pass(fn):
    """Decorator for a pass (the page, the runner's tick, the merge job): what one commit holds is read once per pass,
    and the memo is dropped at its end, never kept across passes. A ref is resolved to its commit before a read; a
    fetch or any other git command makes the refs resolve again (what a commit holds is kept: it cannot change)."""

    @functools.wraps(fn)
    def wrapper(*a, **k):
        if MEMO:
            return fn(*a, **k)
        MEMO.append({})
        try:
            return fn(*a, **k)
        finally:
            MEMO.clear()

    return wrapper


def _remembered(root, args, memo):
    """The memo's answer to a read of settled commits, made once ({} when the read cannot be settled)."""
    root, kept = str(root), []
    rest, tail = (args[1 : args.index('--')], args[args.index('--') :]) if '--' in args else (args[1:], ())
    for x in rest:
        m = REFTOKEN.match(x)
        if not m:
            if x.startswith('-'):
                kept.append(x)
                continue
            return None
        ref = m.group(1)
        if args[0] != 'rev-parse' and not re.fullmatch('[0-9a-f]{40}', ref):  # a read of content goes by the commit
            at = (root, 'rev-parse', ref)
            res = memo.get(at)  # held in a local: another thread may forget the key at any moment
            if res is None:
                res = memo[at] = _git_run(['git', '-C', root, 'rev-parse', '--verify', '-q', ref + '^{commit}'], root)
            if res.returncode != 0:
                return None
            ref = res.stdout.strip()
        kept.append(ref + (m.group(2) or ''))
    key = (root, args[0], tuple(kept), tuple(tail))
    res = memo.get(key)
    if res is None:
        res = memo[key] = _git_run(['git', '-C', root] + list(args), root)
    return res


GIT_LOCK = threading.Lock()  # the runner's cards run in threads: two git commands at once in one copy fail on its locks


# the git commands that change the repository's own records of worktrees and objects, or read the HEAD of every worktree
# (a fetch and a gc check that every object is there, and meet one that another process is making): they take turns
REGISTRY = ('worktree', 'gc', 'prune', 'repack', 'fsck', 'fetch', 'pull')
GIT_LOCK_WAIT = 600  # seconds a registry command waits for a live process's lock before it is not run (and says so)


SHARED = {}  # a project folder -> the git folder every worktree of its repository shares (its lock lives there)


def shared_git_folder(root):
    """The git folder shared by `root` and every linked worktree of its repository (`git rev-parse --git-common-dir`),
    '' when `root` is not in a repository. Asked once per folder."""
    key = str(root)
    if key not in SHARED:
        r = run(['git', '-C', key, 'rev-parse', '--git-common-dir'])
        out = r.stdout.strip() if r.returncode == 0 else ''
        SHARED[key] = (out if os.path.isabs(out) else os.path.join(key, out)) if out else ''
    return SHARED[key]


def _git_run(cmd, root=None):
    """Every git command of the runner, one at a time in this process (the thread lock). The commands that change the
    repository's own records of worktrees and objects, or read the HEAD of every worktree (`REGISTRY`, and any command
    given `--all`), also take turns across the processes of one computer (the runner, the machine, a person's command)
    by a lock in the repository's shared git folder, the same for a project and every linked worktree of it: so that
    one's `worktree prune` never lands inside another's `worktree add`, and a fetch never meets a worktree that another
    process is half way through making. A plain read of one ref, a status or a log never waits for it. The lock is held
    for one git command and released by the system when that ends or its process dies, so a wait is only ever on a live
    process. A command that has waited `GIT_LOCK_WAIT` seconds is not run, and its result says so (a failed step, never
    a step run without the lock). An agent's own long run is not one, and stays parallel. Nor is the merge a grade makes
    in its own worktree (`mergejob.composed`, by `run`): its objects are written before its HEAD moves, so no fetch sees
    a HEAD that names a missing object."""
    with GIT_LOCK:
        step = cmd[3] if len(cmd) > 3 and cmd[1] == '-C' else ''
        folder = shared_git_folder(root) if locks.AVAILABLE and root and (step in REGISTRY or '--all' in cmd) else ''
        if not folder or not os.path.isdir(folder):
            return run(cmd)
        with open(os.path.join(folder, 'factory-git.lock'), 'a') as held:
            for _ in range(int(GIT_LOCK_WAIT * 20)):
                try:
                    locks.lock(held, wait=False)
                except OSError:
                    time.sleep(0.05)
                    continue
                return run(cmd)
            why = "git %s waited %d seconds for another process's git step on this project and was not run (%s)"
            return subprocess.CompletedProcess(cmd, 75, '', why % (step, GIT_LOCK_WAIT, held.name))


def git(root, *args, check=True):
    memo = MEMO[0] if MEMO else None
    r = None
    if memo is not None and args:
        if args[0] not in READS:
            for k in [k for k in list(memo) if k[1] == 'rev-parse']:  # (a copy: other threads add to it)
                memo.pop(k, None)  # a fetch or a checkout: the refs may point elsewhere now
        else:
            r = _remembered(root, args, memo)
    why = git_altered(root) if args and args[0] in NETWORK else ''  # nothing reaches the network over a change
    r = r or (
        subprocess.CompletedProcess(args, 126, '', why)
        if why
        else _git_run(['git', '-C', str(root)] + list(args), root)
    )
    if check and r.returncode != 0:
        if (
            args
            and args[0] in NETWORK
            and re.search('could not read Username|Authentication failed|prompts disabled', r.stderr)
        ):
            raise FactoryError(
                'git could not sign in to the remote: sign in with `gh auth login` (the kit uses gh), then run it again'
            )
        raise FactoryError('git %s failed: %s' % (' '.join(args[:3]), r.stderr.strip()[:300]))
    return r


class NoRoom(FactoryError):
    """A copy would not fit on the disk: said before anything is made, and nobody's fault: a card waits, never fails."""


def origin_head(root):
    """The branch `refs/remotes/origin/HEAD` names when that branch is there, else '': newer git (2.48 and later) makes
    that ref on a fetch, and a branch removed afterwards leaves it pointing at nothing, which is no answer; nor is a ref
    that points outside `refs/remotes/origin/`."""
    ref = git(root, 'symbolic-ref', '-q', 'refs/remotes/origin/HEAD', check=False).stdout.strip()
    found = (
        ref.startswith('refs/remotes/origin/')
        and git(root, 'rev-parse', '--verify', '-q', ref, check=False).returncode == 0
    )
    return ref.removeprefix('refs/remotes/origin/') if found else ''


def room_for(root, where, what, ref='HEAD', copies=1, clone=False):
    """Says what a checkout of the commit `ref` needs of the disk `where` is on, and refuses with that one sentence
    (a FactoryError) when it holds less: nothing is made first, and nothing goes on after a note."""
    from management import copyroom

    need, free, size = copyroom.numbers(root, where, copies, what, ref, clone=clone)
    if need > free:
        raise NoRoom(copyroom.TOO_BIG % (need, size, free))


def hide_login(url):
    """An address as it may be printed: all that comes before its last `@` is left out, whatever form it has (a scheme,
    a `user:password@host:path`, a name and token with no scheme, a password that holds `@` or `/`). When what is left
    is not an address, only that there was a login is said."""
    url = str(url)
    rest = url.rsplit('@', 1)[-1]
    if rest == url:
        return url
    scheme = re.match(r'[a-z][a-z0-9+.-]*://', url, re.I)
    ok = re.fullmatch(r'[\w.-]+(?::\d*)?(?:[:/][\w./~-]*)?', rest)
    return (scheme.group(0) if scheme else '') + rest if ok else 'an address with a login (hidden)'


def origin_address(root, cfg):
    """(the origin's own address, the address the kit pushes and reads at, whether that is GitHub's by the settings on
    main): the one place both a push and a read of the claim take it from."""
    url = git(root, 'config', '--get', 'remote.origin.url', check=False).stdout.strip()
    main = 'refs/remotes/origin/%s:%s' % (cfg.get('main', 'main'), '.factory/config.json')
    raw = git(root, 'show', main, check=False).stdout
    try:
        rules = json.loads(raw or '{}')  # the settings as main holds them: the local file is not the owner's word
    except ValueError:
        rules = {}
    repo = str(rules.get('repo') or '').lower() if isinstance(rules, dict) else ''
    web = bool(repo) and not rules.get('local_origin')
    return url, 'https://github.com/%s.git' % repo if web else url, web


def push_to(root, cfg, ref, branch, expect='', check=False, record=True):
    """Push `ref` to `refs/heads/<branch>` of origin from a throwaway bare repository whose objects are the project's
    (alternates): the project's own settings (`url.*.insteadOf`, `pushInsteadOf`, `pushurl`) are never read. When the
    settings ON MAIN (never the local file) name a repository, the push goes to the address they give
    (`https://github.com/<repo>.git`), whatever the origin says; a project they say has none (`local_origin`), or none
    that names one yet, to the address the kit recorded at its first push. With `expect` the push may move the branch
    backwards, but only off that commit (a lease with the value spelled out: the throwaway repository tracks
    nothing)."""
    url, address, web = origin_address(root, cfg)
    held = Path(root, ORIGIN)
    recorded = held.read_text(encoding='utf-8').strip() if held.is_file() else address
    why = (
        ''
        if web or address == recorded
        else 'origin is %s, the kit recorded %s: nothing was pushed' % (hide_login(url), hide_login(recorded))
    )
    why = why or git_altered(root)
    r = subprocess.CompletedProcess(['push'], 126, '', why)
    if not why:
        sha = git(root, 'rev-parse', ref).stdout.strip()
        objects = os.path.join(os.path.abspath(str(root)), git(root, 'rev-parse', '--git-common-dir').stdout.strip())
        with tempfile.TemporaryDirectory(prefix='sfk-push-') as tmp:
            with GIT_LOCK:  # the push reads the project's objects: it takes its turn with the other git commands
                run(['git', 'init', '--bare', '-q', tmp])
            if not web and record:  # (a claim leaves no record in the working folder: the release's push does)
                held.parent.mkdir(parents=True, exist_ok=True)
                textio.write_text(held, address)
            textio.write_text(Path(tmp, 'objects', 'info', 'alternates'), os.path.join(objects, 'objects') + '\n')
            dest = branch if branch.startswith('refs/') else 'refs/heads/' + branch  # a branch, or a ref of its own
            with GIT_LOCK:
                r = run(
                    ['git', '--git-dir=' + tmp, 'push', '-q']
                    + ['--force-with-lease=%s:%s' % (dest, expect)] * bool(expect)
                    + [address, '%s:%s' % (sha, dest)]
                )
        if not r.returncode and dest.startswith('refs/heads/'):  # as a push by name leaves it
            git(root, 'update-ref', 'refs/remotes/origin/' + branch, sha)
    if check and r.returncode:
        raise FactoryError('git push failed: %s' % r.stderr.strip()[:300])
    return r


def retry_wait(interval, failures):
    """Seconds to wait before the next tick: `interval`, doubled per tick that failed in a row, at most 8 times."""
    return interval * min(2 ** max(failures - 1, 0), 8)


class glob_re:  # a name that reads like a function: the matcher of a path glob, whose `.match(path)` is true or false
    """A path glob: `**/` is any folders (or none), `**` anywhere else any characters, `*` and `?` stay inside one
    name, a trailing / means everything under it. The positions of the path reached are kept after each piece of the
    glob and nothing is tried twice, so the work is the glob's pieces times the path's length and no glob can hang
    a caller (a regular expression made of the same pieces backtracks without limit)."""

    def __init__(self, pattern):
        p = pattern.strip()
        p = p[2:] if p.startswith('./') else p
        self.pieces = re.findall(r'\*\*/|\*\*|\*|\?|.', p + '**' if p.endswith('/') else p, re.S)

    def match(self, path):
        n = len(path)
        reached = {0}
        for piece in self.pieces:
            if not reached:
                return False
            low = min(reached)
            if piece == '**/':  # none, or any folders: every place just after a slash from here on
                reached |= {i + 1 for i in range(low, n) if path[i] == '/'}
            elif piece == '**':
                reached = set(range(low, n + 1))
            elif piece == '*':  # as far as the next slash from each place
                reached = {j for i in reached for j in range(i, (path.find('/', i) if '/' in path[i:] else n) + 1)}
            elif piece == '?':
                reached = {i + 1 for i in reached if i < n and path[i] != '/'}
            else:
                reached = {i + 1 for i in reached if i < n and path[i] == piece}
        return n in reached


# a token variable, by the one list of words every guard reads: `$NAME`, `${NAME}`, `os.environ['NAME']`,
# `.get("NAME")`, `os.getenv('NAME')`, `process.env.NAME`, `ENV['NAME']`
TOKEN_WORDS = r'TOKEN|SECRET|API_?KEY|PASSWORD|PASSWD'
TOKEN_VAR = re.compile(
    r'(?:\$\{?|environ(?:\.get)?\s*[\[(]\s*[\'"]|getenv\s*\(\s*[\'"]|\benv\.|\bENV\s*\[\s*[\'"])'
    r'[A-Z0-9_]*(?:' + TOKEN_WORDS + r')',
    re.I,
)


def shown(path, root):
    """A folder as a reader finds it: from the project's folder (`.claude/skills`), else from the home folder
    (`~/.codex/skills`), else in full."""
    for base, prefix in ((Path(root), ''), (Path.home(), '~/')):
        if base in Path(path).parents:
            return prefix + Path(path).relative_to(base).as_posix()
    return str(path)
