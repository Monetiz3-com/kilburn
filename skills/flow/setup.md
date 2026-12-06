---
name: factory-flow-setup
description: Run the set-up conversation with the owner, one question at a time, then write settings and prove the test gate. Use once per project, before planning.
---

# Set up the factory
Every `factory` command here is run as `python3 $KIT/scripts/factory.py COMMAND`, in the project's path (go there with `cd` first); `$KIT` is the kit's folder.
First ask: is this a brand-new conversation, opened in an empty folder with the project's path given to read? If not, stop and ask for one. The kit's skills outrank rules you remember.
## When
Step 0. You are the primary side; the owner answers. You start from the owner's computer with the kit installed and one repository, new or existing. You finish with settings on main and a
test gate that is proven to catch a fault.
## Do
Before the first question, in this order: **Say it first.** Say in three plain sentences what you will do, that this chat is not guarded and its words are not an approval, and wait for yes (step 2
has the words for accounts and the terminal). **Check the conversation.** As above. **Fetch the kit.** Only then, at the release version in the owner's sentence (for example 0.9.3); `git describe
--tags --exact-match` must name it. With no tag at HEAD (a branch build), check the commit in the sentence instead: `git rev-parse HEAD` must match; stop if not. **Check the computer.** `factory
precheck` in the folder you started in. **Say which tool you are.** A project whose settings do not say which tool this chat is has every plan check refused: say which tool this chat is: answer the
set-up question for it (or give `tool` as claude or codex in the answers file) and run set-up again so the settings hold it as chat_family; `factory precheck --tool claude` or `--tool codex` only
shows what the kit says of that tool and records nothing; or allow one family on both sides. **Ask where the project is.** Run each later `factory` in it. **Read the set-up skill.** This page.

1. Fix the scope to one product and one repository, and say both back to the owner. Check this computer has git, the GitHub command line tool, both model tools and every tool a guard calls.
2. Ask the owner only the owner's questions, one at a time, each with a default and its consequence in plain words, then wait. With the first questions say at once: practice mode needs two accounts at
   least, three is stronger (`$KIT/docs/TWO-ACCOUNTS.md`; `factory demo` is the path that needs none; one account in every role is refused by design); approving needs a terminal window on your
   computer; with none, practice mode is not left and real work does not begin. In order: the repository (new or existing: read it, ask if unclear); the account that lands work, FIRST: never the
   owner's own sign-in, never the builder's or the reviewer's; with none, say real work waits and offer to stop, never practice as the safe choice, and "whatever is safe" is never practice on a real
   project; the builder and reviewer logins (two accounts; an unknown login stops and names the account to create, never invented); the name the owner approves under (never empty or an agent's
   account; suggest one if it has a space); then real or practice with where the agents run, together, one sentence of consequence for each; print the mode as a numbered line: "mode: practice (you did
   not choose)". Never ask the owner a technical question: answer the rest from the repository or leave the default, shown in the summary: test and format commands, service commands, model families
   (one family on both sides: say what is lost, go on only on the owner's yes), builders at once (2), the limits, where the checks run, the runner login. If the project shows signs of a deploy, the
   owner's "no" to "does a merge go live by itself" is typed, never a file. With two accounts, say the summary in `$KIT/docs/TWO-ACCOUNTS.md`.
3. Say where work runs and ask to confirm: models plan and build here (owner's subscriptions); tests, merging, deploys run here (`checks_on` runner) or on a checks machine (`checks_on` machine).
4. Set-up first, then install, once the owner says the settings pull request is merged: pull `main`, run `factory protect --apply`, then `factory install --tool NAME` for each tool; `factory
   doctor` checks it. Observe mode (`lander` old): `protect` refuses until step 8 of `factory cutover`. Run each tool once and confirm it answers; in Claude Code the owner restarts the chat.
5. Ask for each outside service (hosting, a database): purpose, environment (staging or production) and the name of the secret it needs. Tell the owner to create a read-only key in the service's own
   settings page and save it under that name in the secret store of the machine that runs the checks. Record only name and place; "not run" until the owner says passed or failed.
6. Ask the staging, verify and production commands (`main` is staging; `prod` moves only forward to a verified version) and the risky paths (sign-in, secrets, payments, migrations, deploys). Ask
   which names must never appear in anything posted (a name, a company, a client) and keep them: `factory precheck --private-names NAMES`.
7. Run `factory precheck --template`: it names the one place for the answers file (outside the project, no secret in it) and lists every key. Write each answer there as it is given, show the owner
   every answer in plain words with the exact text that will be written, and ask yes or no ("write it" defaults to no; "yes pls" is yes; ask once more in plain words, keep the answers given). The
   owner types their own words (where agents run, the mode, each yes to write or publish, the deploy answer, the old-file choices, "go on") at a terminal: a file or a pipe is refused, and a chat with
   no terminal hands the owner the line to type. Only on a yes hand the owner `factory setup --answers FILE` to run: it proves the gate first and, if that is refused, leaves no file behind; otherwise
   it opens the settings pull request, makes the labels and the first page and takes its own files out of the working copy. Read them out. Never merge it yourself.
   Delete the answers file when `factory setup` ends, finished or refused.
8. On existing code, ask both (new private repository? deploy outside the repository?), write `new_repo` and `outside_wiring` in the answers file; run `factory fresh --look --answers FILE`; the
   yes is the owner's `factory fresh --yes`. Find the project's test, build and start commands. Run each on main, record each that passes, with its command, as the must-keep-working set and each that
   fails as "broken today". The project starts in observe mode: its own checks stay in charge; the factory lands only its own files; set-up undoes itself if a project check turns red.
9. Set-up writes a starter for a new project and proves the gate: tests pass, then fail on a planted fault. If it refuses, say its words. Then run `factory doctor`; fix every PROBLEM line.

## Never
- Ask for a token or password, or write one into the repository or a log; use or store one the owner offers: say it is now exposed and must be revoked, then use the documented sign-in.
- Ask two questions at once, or one with no default or consequence.
- Merge the settings pull request: hand the owner the line.
- Run an owner's command (`approve-local`, `resume`, `release-card`, `cutover`, `merge-job`, `choose`, `setup`, `takeover`, `handover`, `comeback`, `drill`, `adopt`, `names --yes DIGEST`, `pause`,
  `first`, `other`, `halt`; `model`, `pace` with a word; `map` with `ask`; `oldplan` with `take` or `evidence`, `fresh --yes`, `fresh uninstall --undo`, `install --take-over`,
  `practice --start`): hand the owner the line; of each say to the owner "this is yours to type at your own terminal; the chat gives you the exact line".
- Put a model, a sign-in or a model key on the checks machine, or trust a gate that never failed on a planted fault.

## Done when
- `.factory/config.json` on main holds every answer, and the owner's approval of the settings pull request is recorded on GitHub on its head version.
- `factory doctor` prints no PROBLEM line, and the gate reads passed on main and failed on the planted fault, each recorded on GitHub with its version.
- Each outside service has purpose, environment, secret name, place and a result (passed, failed, not run); on existing code the must-keep-working set has one passing command per item.

## If stuck
A missing tool: name it and how to install it. The owner does not know an answer: take the default and mark it as an assumption. A check fails three times: give the owner a plain choice.

## Why
- A guard once failed on every turn because its tool was missing. So check each tool where it runs.
- A chat is kept in logs. So a secret goes only into the secret store. The chat never runs the owner's commands: it prints the exact line for the owner and waits.
