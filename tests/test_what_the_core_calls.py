"""What the core takes from the packages beside it, held by a table.

The core is what decides (CONTRIBUTING, rule 5): a verdict, a refusal or a proof is in `scripts/factory.py` and
`scripts/sfk/`. A package beside the core reads, draws or is a tool of its own. This test reads the code (ast), lists
every name the core takes from a package beside it, and holds each one to a class in the table below:

- reads:  returns facts the core then judges;
- draws:  text nobody reads back (a page line, a prompt, a table);
- tool:   the kit's own commands, not a landing;
- owed:   returns a verdict, a refusal or a proof the core passes on, which the rule puts in the core. These are a
          recorded debt: the test does not fail on those that exist, it prints their lines, and it fails when that
          number grows.

A name the core takes that is not in the table fails the test: classify it, and have a reviewer sign the class. A name
in ASK is a class its builder could not decide alone; it waits for a reviewer's signature and is listed below."""

import ast
import unittest
from pathlib import Path

import _paths  # noqa: F401

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
CLASSES = ('reads', 'draws', 'tool', 'owed')
RECORDED_OWED_LINES = 191  # the debt as recorded: it may fall (lower this number), it may not grow

TABLE = {
    # brief (what a card asked for: the core judges by what it returns)
    'brief.body.how': 'reads',  # whether a card's body is the queue's own and unedited, and how it differs
    'brief.body.stamp': 'draws',  # the closing mark of a card's body: text the queue reads back as a fact
    'brief.cards.Cards': 'reads',  # the cards of a plan's tasks found by the task's id: facts the queue judges by
    'brief.signature.task_key': 'reads',  # the id of a task from its marker: a fact the lookup uses
    'brief.labels.to_add': 'reads',  # the risk labels the plan names that a card lacks: facts the queue acts on
    'brief.labels.dropped': 'reads',  # the risk labels the plan once named and no longer does: facts the queue says
    'brief.labels.unsaid': 'reads',  # which of them the card has not been told of yet
    'brief.labels.NOTE': 'draws',  # the words of the one note about a risk label the plan dropped
    'brief.labels.BACK': 'draws',  # the words of the one note that a label the plan names is back
    'brief.labels.unsaid_back': 'reads',  # which of those labels the card has not been told came back
    'brief.guard.compare': 'reads',  # whether the recorded signature is the card's now: a fact each side words itself
    'brief.guard.current': 'reads',  # the signature of the card's brief now: a fact the check compares
    'brief.guard.line': 'reads',  # the words of the runner's record of the brief shown: a format `seen` reads
    'brief.guard.seen': 'reads',  # the signature the newest record names: a fact the check compares
    'brief.guard.REASON': 'draws',  # the words of the refusal the core makes when the two differ
    'brief.rounds.ROUND_KEYS': 'reads',  # the names of the counters that count review rounds: data judged by
    'brief.rounds.before_recut': 'reads',  # the builds a card had had when its re-cut landed: a number the park says
    'brief.rounds.recut_line': 'draws',  # the words of the runner's record of a landed re-cut, read back as a fact
    'brief.rounds.line': 'draws',  # the words of one more count on the record, with the rejected head
    'brief.rounds.heads': 'reads',  # the distinct heads the ledger holds as rejected: what a hold is counted against
    'brief.rounds.counted': 'reads',  # whether the ledger already holds a round for a head: a fact the runner acts on
    'brief.rounds.builds': 'reads',  # how many builds a card has had: a number the park's words say
    'brief.signature.changed': 'reads',  # which keys of a card's signature differ from the build's: facts judged
    'brief.text.sections': 'reads',  # the card's sections with a code fence respected: facts `card_problems` judges by
    'brief.text.open_fence': 'reads',  # whether the text ends in a fence never closed: a fact the problems say
    # circling (the words for one failure on several cards)
    'chatstart.family.CI_MARKERS': 'reads',  # the variables a shared build server sets: data the core judges by
    'chatstart.family.SHARED': 'draws',
    'chatstart.family.LOCAL_DEV': 'draws',
    'chatstart.family.TOOL_PREFIXES': 'reads',  # a family name's start and the tool it stands for
    'chatstart.filesafe.put': 'tool',  # writes one file of the project, no link followed
    'protection.proposed.not_run_words': 'draws',  # why the loop does not run a pull request: words of a line it prints
    'freshstart.oldkeys.near': 'reads',  # whether a name is within two edits of a removed setting's: for a sentence
    'freshstart.oldkeys.NAMES': 'reads',  # the names of settings removed in a release: data `older_keys` judges by
    'freshstart.unknown.without': 'reads',  # the settings with the keys this version lacks left out: data judged
    'freshstart.unknown.said': 'draws',  # the words of a refusal for those keys in an older install
    'freshstart.reposbelow.holds': 'reads',  # whether repositories stand below a folder: a look, the core refuses
    'circling.words.held': 'draws',
    'circling.words.repair': 'draws',
    'circling.words.lost': 'draws',
    'circling.words.rebuilt': 'draws',
    'circling.words.returned': 'draws',
    'circling.words.stopped': 'draws',
    # adoption (the opening of an existing project)
    'adoption.adopt.AS_IS': 'reads',
    'adoption.adopt.cards': 'owed',
    'adoption.adopt.created_by_factory': 'owed',
    'adoption.adopt.documents': 'reads',
    'adoption.adopt.finding_items': 'draws',
    'adoption.adopt.foreign_branch': 'owed',
    'adoption.adopt.gate_notes': 'draws',
    'adoption.adopt.landed': 'reads',
    'adoption.adopt.mark_handled': 'tool',
    'adoption.adopt.mark_merged_handled': 'tool',
    'adoption.adopt.merged_items': 'draws',
    'adoption.adopt.observations': 'draws',
    'adoption.adopt.observed_findings': 'draws',
    'adoption.adopt.record_openings': 'owed',
    'goalcheck.passes.pass_once': 'tool',  # runs the goal journey and its control on the delivered version, records
    'rerun.decide.facts': 'reads',  # the facts of the kit's own second run: the core decides what they refuse
    'adoption.adopt.unrecorded_factory_prs': 'reads',  # the factory-account pull requests no record names: a listing
    'adoption.adopt.record_opening': 'tool',  # writes the runner's record that a pull request is one it opened
    'adoption.adopt.recorded_opening': 'owed',
    'adoption.adopt.run': 'tool',
    'adoption.cutover.HELD_MARKS': 'reads',
    'adoption.cutover.back': 'tool',
    'adoption.cutover.held_notes': 'draws',
    'adoption.cutover.hold_reason': 'owed',
    'adoption.cutover.in_progress': 'owed',
    'adoption.cutover.merge_marks': 'reads',
    'adoption.cutover.own_label_off': 'owed',
    'adoption.cutover.regressions': 'draws',
    'adoption.cutover.run': 'tool',
    'adoption.cutover.under_way': 'owed',
    # the inbox, a card's own question: the fact the core judges, the filing after a run, the prompt text
    'depspecs.pyproject.CannotRead': 'reads',
    'depspecs.pyproject.pyproject_specs': 'reads',
    # `factory plan open`: the card, the branch and the pull request of a plan change (the core checks, this publishes)
    'reporting.queuewords.closed_words': 'draws',  # the words for why a closed card did not land
    'reporting.queuewords.closed_by': 'draws',  # the words for who closed a pull request
    'reporting.queuewords.closer': 'reads',  # who GitHub's events name as the one who closed it
    'planning.goals.end_of': 'reads',  # how a card ended: its labels and state
    'planning.goals.failed': 'reads',  # the cards of a goal that failed, once each
    'planning.goals.limit_reached': 'reads',  # whether a goal has used up its replans
    'planning.goals.root_of': 'reads',  # the end of a chain of replaces
    'planning.goals.standing': 'reads',  # the runner's own goal_more and goal_drop lines on a card
    'planning.goals.lookalike': 'reads',  # a task that repeats the title or the files of one whose card failed
    'planning.goals.parked_end': 'reads',  # how a card that waits for a person ended, from its own state
    'planning.goals.problems': 'reads',  # what the plan check says about the links of a replacement to its task
    'planning.landing.delivered': 'reads',  # whether a merge reached the project's main: GitHub's answer
    'planning.landing.pick_pr': 'reads',  # a pull request as the card reads it
    'planchange.openchange.branch_of': 'reads',
    'planchange.openchange.kept_card': 'reads',  # the card an earlier run kept: a look at GitHub
    'planchange.openchange.open_pull_request': 'tool',  # the publication itself
    'planchange.openchange.take_on': 'tool',
    'planchange.openchange.waits': 'draws',  # the words of the refusal while another plan change is open
    'evidencewords.reach.reach_evidence': 'reads',
    'evidencewords.retry.retry_items': 'draws',
    'inbox.questions.asked': 'reads',
    'inbox.questions.file_question': 'tool',
    'inbox.questions.file_words': 'tool',  # keeps the words a run asks the owner as the card's own question
    'readback.reading.read': 'reads',  # the lines a run printed, as data
    'readback.reading.invented': 'reads',  # which named callers the code on main does not show
    'readback.reading.unnamed': 'reads',  # the files the map adds that the read-back did not name
    'readback.words.state': 'reads',  # the runner's own read-back lines: how many askings, and the newest result
    'readback.words.started': 'draws',
    'readback.words.comment': 'draws',  # the runner's comment, the builder's words quoted as data
    'readback.words.again': 'draws',
    'readback.words.question': 'draws',
    'readback.words.for_prompt': 'draws',  # the block the builder and the reviewers are shown
    'inbox.questions.for_card': 'draws',
    'inbox.source.of_card': 'reads',  # the item a card came from, said on its run's record
    # the inbox: what the owner says, kept, proposed and confirmed
    'inbox.confirm.apply': 'tool',
    'inbox.confirm.items': 'draws',
    'inbox.pagelines.lines': 'draws',
    'inbox.pagelines.release_note': 'draws',
    'inbox.propose.pass_once': 'tool',
    # the model levels the probe found working: facts the core then judges
    'protection.labelrisk.NOT_WHOLE': 'draws',
    'protection.labelrisk.MARK': 'draws',  # the mark a said removal carries, so it is said once
    'protection.labelrisk.SAID': 'draws',
    'protection.twoaccounts.tried': 'reads',  # the tries on GitHub, as raw outcomes: what each means is the core's
    'protection.twoaccounts.READ': 'draws',
    'protection.twoaccounts.UNSURE': 'draws',
    'protection.twoaccounts.unsure': 'draws',  # the sentence for a try that proved nothing, from what it is given
    'protection.twoaccounts.TOO_MUCH': 'draws',
    'protection.twoaccounts.NO_PAGE': 'draws',
    'protection.twoaccounts.NO_KEY': 'draws',
    'protection.keys.read': 'reads',  # the pass kept for each key: a hint that saves a try, never a proof
    'protection.keys.fingerprint': 'reads',
    'protection.keys.keep': 'tool',  # writes that pass
    'protection.shape.read_rules': 'reads',  # what the rules of a ruleset give, from their parameters: the core decides
    'modelchoice.probe.levels_of': 'reads',
    'modelchoice.probe.level_of_run': 'reads',
    'modelchoice.words.said': 'draws',  # the page's line about the levels in use, left with the runner's own sentence
    # the owner's pace: the number of agents the owner asked for, which the budget then caps by what the computer holds
    'lessons.propose.open_proposal': 'tool',
    'monitoring.monitor.report': 'tool',
    'monitoring.monitor.scan': 'reads',
    'pace.choice.asked': 'reads',
    # the kit's own command line
    'commandline.dispatch.early': 'tool',
    'commandline.dispatch.run': 'tool',
    'commandline.parser.build_parser': 'tool',
    'commandline.refusals.no_settings': 'draws',
    # the code map and the questions asked of it
    'codemap.cli.main': 'tool',
    'codemap.ensure': 'reads',
    'codemap.owner_text': 'reads',
    'codemap.resolve_commit': 'reads',
    'codemap.ownerwords.paragraph': 'draws',
    'mapquery.say.counted_only': 'draws',
    # the kit maintainers' own tools
    'kitkeeping.flowtable.check': 'tool',
    'kitkeeping.flowtable.flow_table': 'tool',
    'kitkeeping.flowtable.write': 'tool',
    'kitkeeping.fragments.check': 'tool',
    'kitkeeping.fragments.render': 'tool',
    'kitkeeping.fragments.table': 'tool',
    'kitkeeping.publishcheck.run': 'tool',
    'kitkeeping.settingsrules.seen': 'owed',
    'maintainers.ceilings.run': 'tool',
    'maintainers.demo.run': 'tool',
    # set-up, install and the interview
    'management.choicewords.choices_text': 'draws',
    'management.choicewords.refusal_text': 'draws',
    'management.choicewords.repair_words': 'draws',
    'management.controls.halt_at': 'reads',
    'management.controls.in_force': 'reads',
    'management.controls.page_items': 'draws',
    'management.controls.said': 'draws',
    'management.controls.takeover_at': 'reads',
    'management.pagewords.APPROVED_SENTENCE': 'draws',
    'management.pagewords.CHOICE_WORDS': 'draws',
    'management.pagewords.NOTES_SENTENCE': 'draws',
    'management.pagewords.PACK_PROVED': 'draws',
    'management.pagewords.PACK_SENTENCE': 'draws',
    'management.pagewords.PLAN_SENTENCE': 'draws',
    'management.pagewords.press_sentence': 'draws',
    'management.runs.attempt_of': 'reads',
    'management.runs.finish': 'draws',
    'management.runs.start': 'tool',
    'onboarding.choose.run': 'tool',
    'onboarding.install.install': 'tool',
    'onboarding.hiddenwords.folder_report': 'draws',
    'onboarding.redwords.why_red': 'draws',
    'onboarding.setup.doctor': 'tool',
    'chatstart.kitid.line': 'draws',  # doctor's line that says which kit this is, printed with no settings
    'onboarding.setup.init': 'tool',
    'onboarding.setup.protect': 'tool',
    'onboarding.setup.require_main_branch': 'tool',
    'onboarding.wizard.run': 'tool',
    # what helps write and keep a plan
    'planning.contradiction.notes': 'draws',
    'planning.formatting.format_file': 'tool',
    'planning.idpattern.kept': 'tool',
    'planning.problemwords.in_words': 'draws',
    'planning.requirement_ids.left_out': 'reads',
    'planning.requirement_ids.sidecars_of': 'reads',
    'planning.requirement_ids.used': 'reads',
    'planning.requirement_ids.make_ids': 'tool',
    'planning.staleness.note': 'draws',
    'planning.staleness.note_for': 'draws',
    'planning.staleness.since': 'draws',
    'planning.trace_words.screen_lines': 'draws',
    'planning.trace_words.summary': 'draws',
    'prompting.build.text': 'draws',
    'prompting.mapslice.section': 'draws',
    # what a secret looks like (it only finds: the core decides to withhold or refuse)
    'freshstart.deny.refusal': 'reads',
    'freshstart.newhome.staged': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'freshstart.newhome.git': 'reads',  # a read of one repository
    'freshstart.newhome.tree': 'reads',  # {path: (mode, blob id, size)} of one commit, from git's own tree
    'freshstart.surfacenames.ere': 'reads',  # a name written as a POSIX pattern that matches it literally: a search
    'freshstart.newhome.plain': 'draws',  # a name cleaned of control characters for a sentence
    'freshstart.reads.NAMES': 'reads',
    # signed on the track W reviewer's reading, 3 December 2026; gates.py runs it in the proof, judged by its exit:
    'projectasks.testsfound.manager': 'reads',  # the package manager and test command the project's own files name
    'projectasks.testsfound.of': 'reads',  # the package manager the project's files name: a read
    'projectasks.proofnotice.clean': 'reads',  # makes the scratch copy the proof runs on; the proof is the core's
    'projectasks.proofnotice.notice': 'reads',  # breaks each sampled file in turn and counts what the tests noticed
    'projectasks.proofnotice.noticed': 'draws',
    'projectasks.proofnotice.thin': 'draws',  # the sentence of the problem the core raises when too few were noticed
    'projectasks.proofnotice.unsaved': 'draws',
    'freshstart.reads.SYSTEM': 'reads',
    'chatstart.names.listed_in': 'reads',
    'chatstart.namefold.found': 'reads',  # which listed names a text holds: one fold, one rule
    'chatstart.namefold.refusal': 'draws',  # the sentence for a post held back for a secret or a private word
    'chatstart.namefold.TRACKED': 'draws',  # the sentence for a private-names file that git tracks
    'chatstart.namefold.text': 'reads',  # the private-names file's text, only where git does not track it
    'chatstart.namefold.fold': 'reads',  # the one fold of a name and a text
    'chatstart.namefold.parse': 'reads',  # the names and the dropped words of the owner's private-names file
    'chatstart.namefold.computer': 'reads',  # what this computer says of its owner: the git name words and the host
    'chatstart.endings.GITHUB_NO_NET': 'reads',  # the words of a tool that show there is no connection, and what to say
    'chatstart.endings.key_advice': 'draws',  # the end of the advice for a setting the kit does not know
    'chatstart.names.lines': 'draws',  # what `plan open` says before it posts
    'chatstart.names.known': 'reads',  # the words of the kit's templates and the names already on main
    'chatstart.names.on_main': 'reads',  # the names and links already in the project's files on main
    'chatstart.problemgroups.merged': 'draws',  # two problems that speak of one task and one path, said as one sentence
    'chatstart.problemgroups.report': 'draws',  # the plan check's problems, said by kind
    'freshstart.gitlink.DIR_RECORD': 'reads',  # the record of a box's clone: data the guard compares
    'freshstart.gitlink.pin': 'reads',  # the variables that tie a git to its own work area: values the launch sets
    'freshstart.gitlink.record': 'reads',  # the work area's link to the repository as made: text the core compares
    'freshstart.gitlink.changes': 'reads',  # how the link differs from the record, as facts
    'freshstart.gitlink.says': 'draws',  # the words of that refusal
    'freshstart.gitshared.facts': 'reads',  # what a git command would write into the shared folder, as tuples
    'freshstart.gitshared.setting': 'reads',  # the fact for a `-c` setting that is off the short list
    'freshstart.gitshared.HABIT': 'reads',  # the facts of a habit command: data the core judges by
    'freshstart.gitshared.says': 'draws',  # the words of a refusal for one fact
    'freshstart.timing.LONG': 'draws',  # the sentence of a refusal the core makes
    'freshstart.timing.TOOL_TIMEOUT': 'reads',  # the number the settings written for the tool carry
    'freshstart.timing.start': 'tool',  # the guard's own timer: it ends the process itself when it runs out
    'freshstart.timing.too_long': 'reads',  # whether a command, path or pattern is longer than the guard judges
    'freshstart.hiding.PRESENT': 'draws',  # the sentence of a refusal the core makes
    'management.copyroom.numbers': 'reads',  # what a full copy needs and what is free: the core compares and refuses
    'management.copyroom.TOO_BIG': 'draws',  # the sentence of that refusal
    'management.copyroom.SHORT': 'draws',  # the sentence of a grade not run for want of disk
    'management.copyroom.free_mb': 'reads',  # the megabytes free on the disk the kit's copies are on
    'management.copyroom.where_copies': 'reads',  # the folder the kit's copies are made in
    'management.copyroom.area_mb': 'reads',  # what one agent's work area takes, measured from git
    'freshstart.homeconfig.odd': 'reads',  # the setting a new home's own file holds that steers git; the core refuses
    'freshstart.standing.listed': 'reads',  # the owner's standing answers, for the page's data
    'freshstart.words.release_unset': 'draws',  # the sentence of a new home with no release, naming kept workflows
    'freshstart.newhome.record': 'reads',  # the state record of a take-over in a folder, read with care
    'freshstart.newhome.MESSAGE': 'draws',  # the one commit's message the making writes
    'freshstart.newhome.MADE': 'reads',  # the name of the token file the steps leave in a folder they made
    'freshstart.words.FRESH': 'draws',  # the sentences of the fresh start's outward refusals
    'freshstart.words.RELEASE_UNSET': 'draws',  # the one sentence the page says of a new home with no release
    'freshstart.planmeaning.MOST_LINE': 'reads',  # the longest acceptance line read: a number the core judges by
    'freshstart.planmeaning.WORDS': 'reads',  # the words and stems that say something can be seen: tables
    'freshstart.planmeaning.STEMS': 'reads',
    'freshstart.planmeaning.SEEABLE': 'reads',
    'freshstart.planmeaning.NOT_NUMBER': 'reads',
    'freshstart.planmeaning.UNREAD': 'draws',  # the lines of a language the check does not read, for its one note
    'freshstart.planmeaning.plain': 'draws',  # a line without format and zero-width characters
    'freshstart.hiding.add': 'reads',
    'freshstart.sparse.area': 'tool',  # the include lines of a work area (reads git)
    'freshstart.hiding.pattern': 'reads',
    'freshstart.hiding.files': 'reads',
    'freshstart.hiding.into': 'reads',  # leaves the hidden files out of the box's clone, by the same rule as `add`
    'freshstart.hiding.listed': 'reads',
    'freshstart.hiding.present': 'reads',
    'freshstart.hiding.undoes': 'reads',
    'freshstart.hookless.SAY': 'draws',
    'freshstart.hookless.Refused': 'draws',  # the type of that refusal: the runner parks the card by it
    'freshstart.hookless.TOOLS': 'reads',  # the sentence of a refusal the core makes
    'freshstart.wrapped.SHELLS': 'reads',
    'freshstart.wrapped.decode': 'reads',
    'freshstart.wrapped.shell_c': 'reads',
    'freshstart.wrapped.unwrap': 'reads',
    'freshstart.sources.read_targets': 'reads',
    'freshstart.namecheck.ask': 'draws',  # what `plan open` says when it stops
    'freshstart.namecheck.candidates': 'reads',
    'freshstart.namecheck.invisible': 'reads',
    'freshstart.runsigns.named': 'reads',
    'freshstart.runsigns.snapshot': 'reads',
    'freshstart.runsigns.substituted': 'reads',
    'freshstart.runsigns.refusal': 'reads',
    'agentguard.codeok.declared_commands': 'reads',  # the owner's declared checks, split at the joins
    'agentguard.tooloptions.runner_inner': 'reads',  # the command a launcher (`uv run`) runs, judged as typed
    'agentguard.tooloptions.loader_refusal': 'reads',  # the sentence for a tool told to load a file the task wrote
    'secretshapes.spans': 'reads',
    'secretshapes.pushed': 'reads',
    'secretshapes.history_route': 'reads',
    'secretshapes.search_route': 'reads',
    'freshstart.greps.NAMES': 'reads',
    'freshstart.greps.route': 'reads',
    # the language readers
    'readers.buildfiles.jvm_names': 'reads',
    'readers.is_read': 'reads',
    'readers.judging.WORD': 'reads',
    'readers.judging.template': 'owed',
    'readers.jvmtests.facts': 'reads',
    'readers.buildtools.JVM_TOOLS': 'reads',
    'readers.buildtools.build_tool': 'reads',
    'readers.jvmtests.judged': 'reads',
    'readers.jvmtests.plain': 'reads',
    'readers.langs.classify': 'reads',
    'readers.stdlib.STDLIB': 'reads',
    # the infrastructure package: what the wrapper's report says, a variable's name, an infra card's start line
    'hiddenproof.proof.notes': 'draws',
    'hiddenproof.proof.prove_waves': 'tool',
    'infra.card.start_line': 'draws',
    'infra.rolewords.ENVIRONMENTS': 'reads',
    'infra.reading.leaves': 'reads',
    'infra.reading.unknown': 'reads',
    'infra.reading.flat': 'reads',
    'infra.reading.policy': 'reads',
    'infra.reading.ranges': 'reads',
    'infra.reading.pairs': 'reads',
    'infra.reading.documents': 'reads',
    'infra.reading.shape': 'reads',
    'infra.reading.changed': 'reads',
    'infra.reading.computed': 'reads',
    'infra.reading.unsure': 'reads',
    'infra.reading.named': 'reads',
    'infra.reading.program': 'reads',
    'infra.rolewords.store_fix': 'draws',
    'hostos.locks.lock': 'tool',  # the one exclusive file lock (fcntl or msvcrt): a mechanism the core takes turns by
    'hostos.locks.AVAILABLE': 'reads',  # whether the computer has a file lock at all
    'hostos.procs.STOPS': 'reads',  # the signals that stop the runner on this computer
    'hostos.procs.adopt': 'tool',  # puts a child into the Job Object that ends with the runner (Windows)
    'hostos.procs.alive': 'reads',  # whether a process or its group is there
    'hostos.procs.new_group': 'tool',  # the arguments that start a child as the leader of its own group
    'hostos.procs.release': 'tool',  # lets go of a child's job
    'hostos.procs.started': 'reads',  # when a process started, on Windows
    'hostos.procs.stop': 'tool',  # ends a child's group
    'hostos.procs.timer': 'tool',  # a timer that calls back after some seconds (an alarm signal, or a watchdog thread)
    'hostos.shell.argv': 'tool',  # the argv that runs a project command line through the computer's shell
    'hostos.shell.quote': 'tool',  # words made into one command line for the shell that reads it
    'hostos.shell.guarded': 'tool',  # a hook's command line that makes a failure to start a refusal (exit 2)
    'hostos.textio.write_text': 'tool',  # writes a text file as UTF-8 with line feeds, the same bytes on every computer
    'hostos.account.gid': 'reads',  # the account's group number (0 where there is none)
    'hostos.account.uid': 'reads',  # the account's user number (0 where there is none)
    'hostos.account.owns': 'reads',  # whether a file is the account's own
    'hostos.safeopen.open_file': 'tool',  # opens a file as one file of its own: no link, no waiting on a pipe
    'hostos.safeopen.open_in': 'tool',  # the same for a name in a folder
    'hostos.procs.HANGUP': 'reads',  # the signal set-up also stops on
    'hostos.refusal.agents_refused': 'reads',  # a fact about the computer: the core refuses to start an agent by it
    'infra.probe.key': 'reads',
    'freshstart.repo.practice_stop': 'draws',  # the words of practice mode's stop: the core still decides to stop
    'setupguard.guard.MASTER_TAKEN': 'draws',  # the one sentence for a master document already in place
    'infra.probe.facts': 'reads',  # the container's own words, read from the probe's output
    'infra.probe.words': 'draws',
    'infra.probe.tmpfs_named': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'infra.probe.KIT': 'reads',  # the kit's own folder: a path the core judges mounts by
    'infra.probe.PROGRAM': 'reads',  # the one program the core runs through the wrapper
    'infra.probe.SECONDS': 'reads',  # how long the core waits for the wrapper: a slower wrapper is refused
    'infra.probe.RUNTIME_FS': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'infra.probe.OWN_FILES': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'infra.probe.OWN_POINTS': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'infra.probe.RUNTIME_STORE': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    'infra.probe.OWN_FOLDERS': 'reads',  # data (or a filter) the core judges by: an edit here changes what is refused
    # the infrastructure plan, apply and page items: a project's own commands run by the machine, and the words
    'infra.apply.once': 'tool',
    'infra.page.apply': 'tool',
    'infra.page.items': 'draws',
    'infra.page.offered': 'draws',
    'infra.run.pass_once': 'tool',
    'infra.words.APPLY_NEEDS_PLAN': 'draws',
    'infra.words.APPLY_NEEDS_STAGING': 'draws',
    'infra.words.NEEDS_BACKEND': 'draws',
    'infra.words.NEEDS_SHOW': 'draws',
    'infra.words.IN_REPO': 'draws',
    'infra.words.NOT_ON_MACHINE': 'draws',
    # what only reports
    'reporting.agentwords.sentence': 'draws',
    'reporting.beside.for_prompt': 'draws',
    'reporting.placement.sentences': 'draws',
    'reporting.beside.said': 'draws',
    'reporting.health.is_product': 'reads',
    'reporting.health.readings': 'reads',
    'reporting.health.status': 'tool',
    'management.claimwatch.first_seen': 'reads',
    'management.claimwatch.where': 'reads',
    'management.claimwords.NO_CLAIM': 'draws',
    'management.claimwords.GONE': 'draws',
    'management.claimwords.held': 'draws',
    'management.claimwords.message': 'draws',
    'reporting.haltside.clone_id': 'reads',
    'reporting.haltside.earlier_ids': 'reads',  # the ids this folder held before: said in the stop for its old claim
    'reporting.haltside.computer': 'reads',
    'reporting.haltside.runner_holds': 'draws',
    'reporting.haltside.unreadable': 'draws',
    'reporting.heartbeat.at': 'reads',
    'reporting.heartbeat.beat': 'tool',
    'reporting.heartbeat.stale_note': 'draws',
    'monitoring.ticking.HERE': 'tool',
    'monitoring.ticking.ticking': 'tool',
    'reporting.pagerender.render': 'draws',
    'reporting.pressedwords.in_words': 'draws',
    'reporting.queuewords.refusals': 'draws',
    'reporting.pagerender.write_files': 'draws',
    'reporting.pagesays._short': 'draws',
    'reporting.pagesays.adopt_findings': 'draws',
    'reporting.pagesays.adopt_matters': 'draws',
    'reporting.pagesays.plan_waits': 'draws',
    'reporting.pagesays.reviewer_rule': 'draws',
    'reporting.pagesays.approval_mark': 'draws',
    'reporting.pagesays.first_items': 'draws',
    'reporting.pagesays.machine_time': 'draws',
    'reporting.pagesays.main_failing': 'draws',
    'reporting.pagesays.progress': 'draws',
    'reporting.pagesays.risky_note': 'draws',
    'reporting.pagesays.protection_notes': 'draws',
    'reporting.pagesays.unstable_gate': 'draws',
    'reporting.pagesays.wrapper_note': 'draws',
    'reporting.report_wave.run': 'tool',
    'reporting.slotlines.report': 'draws',
    'reporting.report_wave.summaries': 'draws',
    'reporting.settingswords.items': 'owed',
    'reporting.summary.run': 'tool',
    'analysis.tick.maybe': 'tool',
    # a team's own packs
    'teampack.brief.build': 'tool',
    'teampack.closed.paths': 'reads',
    'teampack.closed.rows': 'reads',
    'teampack.glossary.KIT': 'reads',
    'teampack.glossary.MOST_LINE': 'reads',
    'teampack.glossary.MOST_LINES': 'reads',
    'teampack.glossary.entries': 'reads',
    'teampack.packcmd.run': 'tool',
    'teampack.profilecheck.pack_commands': 'reads',
    'teampack.profilecheck.pack_profile_files': 'reads',
    'teampack.reader.COMMAND_CHARS': 'reads',
    'teampack.reader.FILE_BYTES': 'reads',
    'teampack.reader.PACKS': 'reads',
    'teampack.reader.PACK_FILES': 'reads',
    'teampack.reader.PARTS': 'reads',
    'teampack.reader.ROOT': 'reads',
    'teampack.reader.counts': 'draws',
    'teampack.reader.dropped': 'reads',
    'teampack.reader.files': 'reads',
    'teampack.reader.owner_of': 'reads',
    'teampack.reader.part_of': 'reads',
    'teampack.reader.read': 'reads',
    'teampack.reader.scan': 'owed',
    'teampack.rules.CODE_ROLES': 'reads',
    'teampack.rules.SKILL_CHARS': 'reads',
    'teampack.rules.SOURCE': 'reads',
    'teampack.rules.for_task': 'draws',
    'teampack.rules.gone': 'reads',
    'teampack.rules.header': 'reads',
    'teampack.rules.listed': 'reads',
    'teampack.rules.wanted': 'reads',
    'teampack.serverpart.pack_commands': 'reads',
    'freshstart.repo.no_needs': 'draws',  # the sentence of a refusal the core makes
    'freshstart.repo.LANDER_NEEDS_HANDLING': 'draws',
    'freshstart.repo.PRACTICE_GOES_LIVE': 'draws',
    'chatstart.family.REMEDY': 'draws',  # what to do about a chat's tool that is not stated
    'freshstart.deploysigns.read_failed': 'reads',  # whether the scan carries a failed list or search of the files
    'freshstart.deploysigns.signs': 'reads',  # the files that hold a deploy sign: the core judges what they mean
    'freshstart.deploysigns.digest': 'reads',
    'freshstart.deploysigns.members': 'reads',  # {path: short hash}: what the owner's typed answers stand for
    'freshstart.deploysigns.read_tip': 'reads',  # the commit the last read of the folder was of
    'freshstart.signscan.parts': 'reads',  # whether a version is of a check over a cut scan, and the commit it read
    'freshstart.deploysigns.head': 'reads',  # the version of the owner's answer for those entries: a hash
    'freshstart.signscan.LISTED': 'reads',  # the files the last read of a folder listed
    'freshstart.signscan.shows_sign': 'reads',  # which of the paths that moved show a deploy sign now, each read
    'freshstart.signscan.fetching': 'reads',  # the read of the answer is as of now (a context, no decision)
    'freshstart.signscan.keep_branch': 'tool',  # keeps the branch the origin names where later reads find it (git)
    'freshstart.deploysigns.cut_only': 'reads',  # whether the only thing not read is what the scan's budget cut
    'freshstart.surfacenames.matches': 'reads',  # whether a path is held by a name: the core judges by it
    'freshstart.surfacenames.NAMES': 'reads',  # the usual names of the old instruction files: data the core judges by
    'freshstart.surfacenames.CHOOSE': 'draws',
    'freshstart.surfacenames.FOUND': 'draws',
    'freshstart.surfacenames.BLIND': 'draws',
    'freshstart.surfacenames.BESIDE': 'draws',
    'freshstart.surfacenames.OLDER': 'draws',
    'freshstart.surfacenames.found': 'draws',  # the sentences of a stop: what was found, what it means, what to do
    'onboarding.install.map_state': 'reads',  # whether a file is the kit's own map: the core judges by that answer
    'management.hookcanary.canary': 'tool',  # reads the run's events and writes the park reason the core then reads
    'management.selfwords.main_red': 'draws',  # the words of the machine's own urgent cards
    'management.selfwords.staging_failed': 'draws',
    'management.selfwords.rolled_back': 'draws',
    'setupguard.guard.prove_words': 'draws',  # what a server that did not start means, in the three sentences
    'management.pagewords.HONEST_LIMIT': 'draws',  # what approvals on this computer are worth, in words
    'management.pagewords.PRACTICE_LINE': 'draws',  # what practice mode does not stop, in words
    'management.pagewords.CHOICE_LABELS': 'draws',  # the label of each choice on a parked card, for the page
    'management.pagewords.NO_MACHINE': 'draws',  # the three sentences for no machine account named
    'management.pagewords.RECORDS_NOTE': 'draws',  # the page's note when the owner's records cannot be copied in
    'freshstart.words.NOT_ONE': 'draws',  # what a folder that is no project is
    'management.pagewords.HALTED': 'draws',  # title and sentence of each halt's item
    'management.pagewords.MAIN_RED': 'draws',
    'management.boxrecord.STOP': 'draws',  # the kit's sentence for what in the box's record is not a plain file
    'management.boxrecord.MAX_BYTES': 'reads',  # the size a file of the box's record is read up to
    'management.boxrecord.row': 'reads',  # a line as an object or nothing: the core judges what is in it
    'management.boxrecord.WORDS': 'draws',  # the kit's fixed sentence for each refusal, when a row is the box's
    'management.boxrecord.AS_REPORTED': 'draws',  # the mark on a sentence that is the box's report
    'freshstart.codexhook.mount': 'tool',  # the folder the box keeps the guard's record of its calls in
    'freshstart.codexhook.after': 'tool',  # the canary's sentence after a run in a container, for the run's log
    'freshstart.codexhook.write': 'tool',  # the hook's files into the run's own tool folder (hook.py decides)
    'freshstart.surfacenames.CHOOSE_MEANS': 'draws',
    'freshstart.surfacenames.CHOOSE_TODO': 'draws',
    'freshstart.surfacenames.SCOPE': 'draws',
    # reviewing (a review's blocker lines)
    # signed on the track C reviewer's reading, 3 December 2026; flow.py maps its state and decides with other facts:
    'reviewing.blockers.judge': 'reads',  # returns blocker, inherited or advisory for a review's text: the core decides
    'reviewing.blockers.reach': 'reads',  # the length of the files a blocker cites: facts the core judges by
    'reviewing.blockers.outside': 'reads',  # how many cited lines lie outside the patch: a flag for the owner, no gate
    'reviewing.blockers.KEEP': 'reads',  # how many remarks are kept
    'reviewing.followup.ASK': 'draws',  # the sentence the reviewer is asked
    'reviewing.followup.NONE': 'draws',  # the sentence of the park
    'reviewing.followup.KEPT': 'reads',  # how many heads the follow-up card keeps
    'reviewing.followup.add': 'draws',  # the follow-up card's body
    'reviewing.followup.title': 'draws',
    'reviewing.followup.line': 'draws',  # the page line
    'reviewing.ledger.read': 'reads',  # the runner's own hold and accept lines: facts the core judges by
    'reviewing.ledger.accepted_line': 'draws',  # the text of one ledger line the runner writes
    'reviewing.ledger.hold_line': 'draws',
    'reviewing.blockers.context': 'reads',  # what a judgment is held against, from the card's facts
    'management.pagewords.choice_word': 'draws',
    # signed on the track Q reviewer's reading, 2 December 2026; the core refuses on it:
    'plandecide.namelookup.resolve': 'reads',
    'plandecide.decider.spec_problems': 'reads',  # the lines of a spec's acceptance section that decide nothing
    'plandecide.decider.plan_lines': 'reads',  # (problems, notes) of a plan's acceptance lines
    'plandecide.decider.lines_on_main': 'reads',  # the acceptance lines main already holds
    'plandecide.rows.row_of': 'reads',  # the whole-table unit a PRD line is a row of
    'plandecide.namelookup.SAID': 'draws',  # the words of a note, by which way the name was found
    'reviewing.defectcard.BRAKE_EACH': 'reads',  # how many linked defect cards one card may open
    'reviewing.defectcard.BRAKE_OPEN': 'reads',  # how many are open in all before none is opened
    'reviewing.defectcard.MARK': 'reads',  # the mark a linked defect card carries: what makes it need a person's trust
    'reviewing.defectcard.key': 'reads',  # the name of a cause (the card is looked up by it)
    'reviewing.defectcard.find': 'reads',  # the card of a cause, open or closed
    'reviewing.defectcard.open_ones': 'reads',  # how many linked defect cards are open
    'reviewing.defectcard.status': 'reads',  # whether a linked defect card landed, was dropped or is open
    'reviewing.defectcard.title': 'draws',
    'reviewing.defectcard.body': 'draws',  # the card's text, the reviewer's words quoted as data
    'reviewing.defectcard.record': 'draws',  # the runner's creation comment on a defect card, with the mark
    'reviewing.defectcard.linked': 'draws',  # the comment on the card that found it
    'reviewing.defectcard.also': 'draws',  # the comment on the defect card for each card that found it
    'reviewing.goalcontract.present': 'reads',  # whether the requirement file holds the section (the owner's opt-in)
    'reviewing.goalcontract.problems': 'reads',  # what the section lacks, as lines: the core decides whether to refuse
}
ASK = set()  # a name whose class is its builder's reading, not yet signed by a reviewer, goes here
FOLDERS = sorted(d.name for d in SCRIPTS.iterdir() if (d / '__init__.py').is_file() and d.name != 'sfk')


def core_files():
    return [SCRIPTS / 'factory.py'] + sorted((SCRIPTS / 'sfk').glob('*.py'))


def is_module(dotted):
    path = SCRIPTS / dotted.replace('.', '/')
    return path.with_suffix('.py').is_file() or (path / '__init__.py').is_file()


def taken():
    """{'package.module.name': {core files that take it}}: every `from pkg import x`, `from pkg.mod import f`,
    `import pkg` and the attribute each module name is used with; a module used bare is `package.module.(module)`."""
    got = {}
    for file in core_files():
        tree = ast.parse(file.read_text())
        modules, names = {}, {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and (node.module or '').split('.')[0] in FOLDERS:
                for a in node.names:
                    full = '%s.%s' % (node.module, a.name)
                    (modules if is_module(full) else names)[a.asname or a.name] = (
                        full
                        if is_module(full)
                        else (
                            node.module,
                            a.name,
                        )
                    )
            elif isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split('.')[0] in FOLDERS:
                        modules[a.asname or a.name] = a.name
        used = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in modules:
                full = '%s.%s' % (modules[node.value.id], node.attr)
                if node.attr in definitions(full)[0]:  # a local variable of the same name is not the module
                    got.setdefault(full, set()).add(file.name)
                    used.add(node.value.id)
        for mod, name in names.values():
            got.setdefault('%s.%s' % (mod, name), set()).add(file.name)  # taken by name, used or re-exported
        for local, full in modules.items():
            if local not in used:
                got.setdefault(full + '.(module)', set()).add(file.name)
    return got


def definitions(dotted):
    """{name: lines} of what the module of `dotted` defines at its top level or imports into its namespace (a package
    gathers the names of its parts), where `dotted` is 'package.module.name'."""
    module, _, name = dotted.rpartition('.')
    path = SCRIPTS / module.replace('.', '/')
    file = path.with_suffix('.py') if path.with_suffix('.py').is_file() else path / '__init__.py'
    out = {}
    for node in ast.parse(file.read_text()).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            out[node.name] = node.end_lineno - node.lineno + 1
        elif isinstance(node, ast.Assign):
            for t in node.targets:
                for n in t.elts if isinstance(t, ast.Tuple) else [t]:
                    if isinstance(n, ast.Name):
                        out[n.id] = node.end_lineno - node.lineno + 1
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                out[a.asname or a.name] = 1
    return out, name


def owed_lines():
    """{row: lines} of the function body of each row that is owed to the core."""
    out = {}
    for row, kind in TABLE.items():
        if kind == 'owed':
            found, name = definitions(row)
            out[row] = found.get(name, 0)
    return out


class WhatTheCoreCalls(unittest.TestCase):
    def test_every_name_the_core_takes_from_a_package_beside_it_is_classified(self):
        unknown = []
        for name, where in sorted(taken().items()):
            if name.endswith('.(module)'):
                if not any(row.startswith(name[: -len('(module)')]) for row in TABLE):
                    unknown.append('%s (in %s)' % (name, ', '.join(sorted(where))))
            elif name not in TABLE:
                unknown.append('%s (in %s)' % (name, ', '.join(sorted(where))))
        self.assertEqual(
            unknown,
            [],
            'the core takes %d name(s) from a package beside it that the table in tests/test_what_the_core_calls.py '
            'does not hold: classify each one (reads, draws, tool or owed to the core) and have a reviewer sign the '
            'class' % len(unknown),
        )

    def test_every_row_of_the_table_is_a_class_and_names_something_that_exists(self):
        wrong = [r for r, k in TABLE.items() if k not in CLASSES]
        self.assertEqual(wrong, [], 'a row of the table has no class of %s' % ', '.join(CLASSES))
        gone = []
        for row in TABLE:
            found, name = definitions(row)
            if name not in found:
                gone.append(row)
        self.assertEqual(gone, [], 'the table names what no longer exists: remove the row, or move it where it went')
        self.assertEqual(sorted(ASK - set(TABLE)), [], 'a name waiting for a signature is not in the table')

    def test_the_lines_owed_to_the_core_do_not_grow(self):
        owed = owed_lines()
        total = sum(owed.values())
        print(
            '\nlines beside the core that return what the core passes on (owed to the core): %d, in %d functions'
            % (total, len(owed))
        )
        self.assertLessEqual(
            total,
            RECORDED_OWED_LINES,
            'the lines beside the core that return a verdict, a refusal or a proof grew from %d to %d: what decides '
            'belongs in the core (CONTRIBUTING, rule 5), so move the function there or make it return facts only; '
            'the largest now are %s'
            % (
                RECORDED_OWED_LINES,
                total,
                ', '.join('%s (%d)' % (r, n) for r, n in sorted(owed.items(), key=lambda x: -x[1])[:4]),
            ),
        )

    def test_the_names_that_wait_for_a_reviewers_signature_are_listed(self):
        print('\nclasses waiting for a signature: %d: %s' % (len(ASK), ', '.join(sorted(ASK))))
        self.assertEqual(sorted(x for x in ASK if x not in TABLE), [])


if __name__ == '__main__':
    unittest.main()
