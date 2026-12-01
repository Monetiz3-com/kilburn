`protect --apply` now refuses before it writes anything when none of the typed owners is an account GitHub vouches for
(it says which names, and to give them write access or name yourself), and when reading who has write access fails it
counts none as vouched, where it used to write every typed name. With two accounts, account two may be the owner's own
login in practice mode (the question for the reviewer no longer refuses it for being the lander, which it becomes); with
the same login for two roles and no two-account answer it is refused after that answer. In real work with two accounts
account two lands, so the owner's own sign-in is refused for it, in words that also say practice mode allows it. Tests
now hold each of these through the real command, and a typed "no" over files that were not read (a scan cut by its
budget, a failed search or list, an origin not reached) is held by a test, with a walk of the answer before the settings
land, after, and after a deploy file changes.

The two-account page, the set-up summary line and the README now say the same: with two accounts, account two may be the
owner's own login in practice mode (the reviewing agent and the lander then act as the owner, and practice mode is a net
for mistakes), and real work needs an account two the owner does not sign in with, because the machine holds its sign-in.
In real work set-up now refuses the owner's own sign-in for any account an agent or the machine holds (builder,
reviewer, second reviewer, lander), checked after the two-account answer has made account two the lander and the
runner, which it used to miss.

Set-up no longer drops a container the owner named: a settings file on main that names `sandbox.runtime` and
`sandbox.image` but was not written by set-up keeps both (where the agents run is still never taken from it), and real
work with no container named now asks for the runtime and the image after the owner presses Enter at the question where
the agents run, writes them, and the arrangement stop points there.

The second walk of the first day, in set-up's lane: the typed words (the repository is the one named, "I understand this
has not run for real", two accounts) given in a run stand for the run and are not asked again when the owner asks to be
asked about one line, and Enter at one that is asked again keeps the earlier answer; the words about an answers file or a
chat appear only in a run that has one. Set-up asks for the GitHub login the owner approves under, says why (the owners
file that protects the kit names it and GitHub honors it only for a login with write access), and offers the login this
computer is signed in as; it no longer calls a made-up name safe. When set-up refuses before it wrote anything the
answers file is kept (it holds no secret) so one answer can be corrected and the command run again; it is deleted when
set-up ends, or at once when it holds what looks like a secret, and the refusal says which. The doctor at the end of
set-up names the merge when the settings on main are an older file with a key the kit does not know. The same answers
change nothing: files already as they would be written are not written or said to be, a run that measures a quicker test
run never lowers the time allowed for the tests (a change is said), and the guards left empty are said once with the final
count. The tests of the older install that read its settings stay on the status page as a duty in the settings until they
are retired or updated.

From the sixteenth review: the rule that no account an agent or the merge job acts as is an owner's own sign-in in real work
is now judged where the settings are (`config_problems`), so doctor, the gates and a switch from practice to real refuse
it, not only set-up. A container image the settings name that is not on this computer is said by set-up and doctor, with
what to build, and nothing is written. The scan for deploy signs says it is still reading every two seconds where a person
waits, and `FACTORY_SCAN_BYTES` may lower what it reads, so a walk can cut it. A typed "no" over a scan that was cut or a
search or a list that failed is refused and tested through the real command, and the walks of the first day treat a long
silence after a whole line as a fault. When one owner among two is a name GitHub does not vouch for, `protect`, doctor and
the status page name the stranger and say the owners file leaves it out. The table of accounts no longer says the
settings will be refused when your own login lands the work in practice mode.

From review 23: the rule that the machine never holds an owner's own sign-in reads `@name` and `name` as one login, on both
sides. A value that looks like a secret is never said back (set-up names the key and says the value is not shown, where it
used to say "found ..., now ..."). The duty to retire the older install's tests closes by itself when no tracked file of
the project reads the older settings. An `owners` that is one piece of text is refused plainly and not read letter by
letter. An image name that starts with a dash, holds a space or a control character, or is empty is refused before it
reaches the container program or a printed line, and a program that does not answer in time is said so and not told as
a missing image. A git that fails to list the files in the analysis question gives a plain line, not a Traceback. A project
larger than one scan reads says so, and says the scan may only be lowered; the words for one stranger and for several
agree in number. The page says the note for tomorrow is written again by every run.

Set-up keeps what the owner recorded of the sandbox on every rewrite: a named container (runtime, image and every other key of
it) is kept whichever file it was in, and where it runs (a container, or this computer) is kept when main holds it, never
taken from a file that main does not hold; a recorded choice of this computer is not asked again, and real work with no
container asks for the runtime and the image in plain words. The page says when the runner will not start the plan's check
because the family that wrote the plan would judge it, and the runner, the guard of a job and the page ask one function
for what `require_two_families` allows.

An answers file that holds a list of text for a list of names (`old_agent_accounts`, `frozen_docs`, `owners`, the commands
that must stay green) is read as that list: it used to be stored as one piece of text that looked like the list, so the
old agent's accounts matched no login. A value of another kind (a table, a list that holds more than text) is refused in
plain words naming the key, before anything is written.

A list in the answers file is taken as the list it is: an item that holds the separator the question reads (a comma or a
semicolon: a path such as `docs/{a,b}/**`, a command such as `cd sub; make test`) is refused in words and not split in
two, a number or true where a list of names is asked is refused like a table, a list for a key that takes one command
(`test_cmd` and the other keys that end in `_cmd`) is refused in words, and a name given twice is one name. The cut-over
compares the old automation's logins stripped, without a leading `@` and in lower case, on both sides, and the settings
check refuses an entry of `old_agent_accounts` that is no login and an item of a command list that is not text.

A project whose text is larger than the deploy scan reads no longer has its typed "no, nothing goes live here" quietly
turned into "not sure". Set-up asks once, early, before the long questions, how much it read (N of M files) and offers
the owner's own check: typing `I have checked: nothing here goes live` is recorded as the owner's vouch, marked "partly
read" in the record, in `factory doctor` and on the page; Enter keeps "not sure" and practice mode then stops naming
only ways that work (no question that is never asked). FIRST_HOUR, PRACTICE and EXISTING-PROJECTS say it.

The owner's own check over a cut scan stays true through the merge of set-up's settings pull request: the version it is
recorded under is the files that hold a deploy sign (names and text) and nothing else. The totals of the read ("read 5 of
6", which grow when set-up's own files join), the kit's own files (`.factory/`, `.claude/`, `.codex/`, `.agents/`,
`plan/`) and the places not read are no part of it, so a new unread file does not void the check, while a new or
changed deploy file does, and doctor then says "what deploys here has changed since you answered: answer again". A
single-text answer given as a one-item list is refused with "give the text".
