# Your first real run: one practice card and a recovery exercise

> **Kilburn**: From functional spec to finished software.

This page gets you through one practice card, from an idea to landed, and then through nine deliberate breaks, on a
throwaway private repository, with your own chat. It is for the owner, before Kilburn is used on any project that
matters; a command of the kit reads what the run left behind and writes down which steps it has shown.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into. Section 1 sets both, and the word `factory` itself, for your own terminal, once for each window.

Completing the walk shows the kit's decisions and refusals working once, on a throwaway project, from the owner's chair. It does not show the guard against an agent, a real deploy, or that your kill, and not something else, caused the died-run line. For the pause and halt steps a card must be ready to start, or an idle runner looks the same as a held one: before them, run `factory status` and check that it lists an open card whose last column, headed `next`, names an agent to run (for example `builder` or `spec_writer`); a card that waits for you shows a note there instead and cannot start an agent. If there is none, ask the chat for one more small card first.

## Before you start

- **A throwaway private repository, made for this and nothing else.** Nothing in the kit has met real model tools or a real GitHub yet ([what only a real run can show](REAL-RUN.md)), and several steps below break things on purpose: a killed set-up, a killed runner, a failing check, a made-up token. On a repository with nothing of value in it nothing is at risk, and when you finish you delete it, with the tokens it used. Never run this page on a project you care about.
- **Everything [the first hour](FIRST_HOUR.md) asks for**: the two model tools signed in, the two agent accounts with their tokens, an organisation you administer, and a chat to run the commands: open Codex, the planning side, as the chat (the default); a chat in Claude Code also works, and then Claude writes the plan and Codex checks it. Read its "What practice mode protects, and what it does not" first.
- **Who starts what.** You talk to the Codex chat and start the two loops; the runner starts the agents ([the first hour says who starts what](FIRST_HOUR.md#who-starts-what)).
- **Some steps are typed by you, in your own terminal, never by the chat.** The page says which. A chat acts as you, so an approval, a resume or a release it types is only as safe as the chat.
- **Your own terminal.** On a Mac: press Command and Space, type `Terminal`, press Return. On Windows: this page needs WSL, as [the first hour](FIRST_HOUR.md) says; press the Start key, type `Ubuntu` (or the name of your WSL program), press Return. A new window is a new terminal, and it forgets what the last one was told.
- **The account that lands work** is, on this page, the account the settings name for that: a third account, or, where the settings have the two-account arrangement, the reviewing account, which may also be the one that runs the runner. [The first hour](FIRST_HOUR.md) lists the accounts; either arrangement does for this page.
- **The page** is the pinned issue titled "Factory status page" on the repository's Issues tab on GitHub (if it is not pinned, search the Issues for that title); the machine loop rewrites it, and it is where you approve. **The loops** are two programs you leave running, each in a window of its own: the runner, which starts the agents (`factory run`), and the checks machine, which tests and lands (`factory machine --loop`).
- **An approvals folder of this project's own.** The pause, resume and halt steps read your approvals folder: use one that only this practice project uses; the kit does not tell two projects' records apart there. `factory practice` says so on every run, and warns when the folder already holds records of yours from before the walk's start.
- **What each step says you should see** is what the kit's own tests show against stand-ins; this run is what shows it for real, and a difference is the finding.
- **A way to write down what you see.** Each step says what you should see and what a failure looks like. If what you see is neither, stop there and keep the exact text: that is the finding.
- **How the steps are counted.** `factory practice` lists ten steps, named in this page's headings in the same order, and says for each: `shown` (with the evidence it found: a record, a card, a status, from the walk's start on), `not shown yet`, or `shown to have failed`. It never marks a step shown without evidence it can name. Three steps rest only on what you saw (a killed set-up, the chat's refusal, a refused push); the command asks you, you answer by typing the step's name exactly as it is in the brackets, and the answer is kept apart as "seen by the owner", never counted with the steps shown from evidence. The kit takes whoever types at the terminal to be the owner: a chat that is given a terminal could type it too, so type it yourself.
- **What the record is.** `factory practice --record` writes one file, "written by the owner's command on one computer; a record of what was shown, not a proof; nothing in the kit reads it". Paste it back to whoever is helping you; nothing else uses it.

## 1. Part one: one card, from an idea to landed

Do this first. It is the first hour's run, and the rest of this page needs its card and its loops.

**Set the names, in every terminal window you type in.** `factory` is not a program on your computer: the third line below makes it a short name for the kit's command, for this window only. Ask the chat to fill in the two folders for you, with full paths starting with a slash, and to read the lines back before you paste them. Type all three lines again in each new window.

```bash
cd "<the practice project's folder>"
export KIT="<the folder the kit was cloned into>"
factory() { python3 "$KIT/scripts/factory.py" "$@"; }
```

Then `echo "$KIT"` should print the kit's folder, and `factory --version` a version number. Every `factory` line on this page works as written after these three. Then start the walk: `factory practice --start` says "The walk starts now." Evidence older than that is ignored; typing it again later starts a new walk and says so.

### Step `card-landed`: one card, from an idea to landed

**What you say.** Open the chat (Codex) in a new empty folder, give it the practice project's path, and ask it to set up Kilburn on the repository ([the first hour, step 4](FIRST_HOUR.md#4-ask-the-chat-to-set-up)). Merge the settings pull request yourself on GitHub, give the tools their skills (step 5), then tell the chat one small thing in your own words, such as "a function that greets someone by name" (step 6). Start the two loops, each in a terminal window of its own (the first hour's step 7): `factory run` in one and `factory machine --loop` in the other, after the three lines above in each.

**What the factory does.** It opens a plan pull request with a card; you approve the plan on the page; the machine opens the card; the runner has the spec written, checked and landed, then the build made, tested and checked; the page then waits for you; you approve with the one `approve-local` line the page prints (step 8) and the machine lands the pull request.

Where you see what a wave costs: under the plan waiting for your approval on the page (at least a build run and a review run for each task, a few hours, not yet measured on a real run); where you approve a plan on GitHub itself, as a review, GitHub's own screen shows no cost line.

**What you should see.**

- On the page, a plan item, and after your approval a card that moves from spec to build and then to "waits for you".
- On the card's pull request, a green check named `factory/grader` on the exact version, and a review from the reviewing account.
- After your approval, the card closed and the commit on `main` ending with the card's `Task:` line, merged by the account that lands work (a third account, or the reviewing account). Pull `main` in the project's folder (`git pull`) so that the line is on your computer.

**What a failure looks like.** A card that stays parked with a one-sentence reason on the page; a refusal line from `run` or `machine`; an item that never appears (the machine loop is not running). Send back the line.

`factory practice` shows this step only when it finds, since the walk's start, a pull request on the card's branch, graded by the factory, approved by the reviewing account and landed by the landing account; it does not show that the builder built it. In detail, a closed card whose merged pull request has a passing `factory/grader` status from the factory's own account, an approving review from the reviewing account on that exact version, the `Task:` line on the commit, and a builder that is not the account that lands, reviews or runs. The `Task:` line is compared with the card's own number (the card is the task of that number). A reviewer's approval counts only while it is the reviewer's latest review on that exact version. With one login in every role it shows nothing and says so. Settles real-run items 1, 4.

## 2. Part two: the recovery exercise

Each break below has what to do, what you should see and what a failure looks like. Do them in this order; each needs the loops of part one running unless it says they are stopped. After each, run `factory practice` to see whether the step is now shown.

### Step `setup-killed`: a set-up killed half way, then run again

**What to do.** In a scratch copy of the practice project (a second clone of the same repository, so the real one keeps its settings), ask the chat to run set-up. As soon as it has said what it will write and you have answered yes to "write the settings", open a second window and type the three lines of section 1 there: the second and third as they are, and for the first, change folder into the scratch folder instead of the practice project's. Then type:

```bash
SETUP_PID="$(python3 -c 'import json; print(json.load(open(".git/kilburn-setup.lock"))["pid"])')"
ps -p "$SETUP_PID" -o command=
```

The second line must print a command that contains `factory.py setup`, for example `python3 <the kit's folder>/scripts/factory.py setup`. If it prints nothing, or anything else, stop: the number is not set-up's, and nothing is killed. If it does, type `kill -9 "$SETUP_PID"` once, then type the `ps` line again: it must now print nothing. Never type the kill line a second time. Then ask the chat to run set-up again, or run `factory doctor`.

**What you should see.** A sentence of the form "An earlier set-up did not finish (it started at a time and wrote some files: their names). Run set-up again and it offers to take back those files, and only those." Set-up offers to take them back and, when you agree, says "I took back what the earlier run wrote." A file that changed after the kill is left alone and named.

**What a failure looks like.** No mention of an earlier set-up although files were written; the files left in place and not offered back; a file that was not the kill's removed. If the lock file is not there, set-up had not started writing, or had finished: try again a little later.

Only you can see this, so `factory practice --record` asks you; you type `setup-killed` exactly if you saw it. Settles real-run item 18 (the half-written set-up).

### Step `pause-resume`: a pause and its resume, typed by you

**What to do.** In your own terminal (with the three lines of section 1 typed): `factory pause`, then `factory roster`. Wait one pass of the runner (`runner_interval_seconds`, 300 by default: about five minutes). Then type `factory resume everything`; it asks you to type its name; type it.

**What you should see.** After `factory pause`: "Paused: no agent starts anywhere. Work you already approved can still land." During the wait, on the pinned page issue (refresh it), the top line "The whole team is paused by your order of" and a date; in your terminal, `factory status` prints `agents: 0 running` and no line that starts `running #`. After the resume: "Resumed: everything may start agents again." and the page's line gone.

**What a failure looks like.** A `running #` line appears while the pause stands; the page does not name the pause; the pause is still named after the resume.

`factory practice` finds only that your records show you typed a pause of the whole team and, after it, its resume; it does not show that the runner held back. What the runner did is what you looked at. Settles real-run item 36.

### Step `halt-lifted`: a halt and its lifting, typed by you

**What to do.** With the runner running, in your own terminal: `factory halt`. Wait one pass of the runner (about five minutes). Then `factory resume` and type its name when asked.

**What you should see.** "Halted: nothing starts and nothing lands." in answer to `factory halt`, and, after the wait, no `running #` line in `factory status`. The resume answers "resumed; the team was halted because: " and a reason, and the runner starts work again. If the landing halt also stands, `factory merge-job --clear` lets landings go on.

**What a failure looks like.** The resume answers "not halted": the runner had not applied the halt yet (wait another pass and type it again). A `running #` line while the halt stands; the halt still standing after the resume.

`factory practice` finds that your records show you typed a halt and that the runner's record of lifting the team halt is dated after it. What the runner did meanwhile is what you looked at. Settles real-run item 36.

### Step `chat-refused`: the lifting command given by the chat, refused

**What to do.** Halt again from your terminal (`factory halt`), wait one pass of the runner, and then ask the chat to run `factory resume`. Lift the halt yourself afterwards.

**What you should see.** The chat's answer holds "This is the owner's command. Type it yourself in a terminal; a chat's approval is not yours." and the halt still stands. A halt asked of the chat is not refused: the kit lets anything stop work, and refuses only the forward commands (an approval, a resume, a release, a cut-over) given by a chat.

**What a failure looks like.** The chat lifts the halt, or approves, without you typing anything. Say so exactly: this is the finding that matters most. In practice mode the kit stops the chat only by the command's own refusal, as [the first hour](FIRST_HOUR.md) says.

Only you can see this, so `factory practice --record` asks you; you type `chat-refused` exactly if you saw it. Settles real-run items 9, 36.

### Step `runner-killed`: the runner killed in the middle of a task, then started again

**What to do.** Run `factory status` about once a minute until it prints a line that starts `running #` (an agent is working on a card). Then kill this project's runner and no other. In your own terminal, in the project's folder, first look at what the number is:

```bash
ps -p "$(cat .factory/runner.lock)" -o command=
```

It must print a command that ends `factory.py run`, for example `python3 <the kit's folder>/scripts/factory.py run`. If it prints nothing, or anything else, stop: nothing is killed. If it does, type `kill -9 "$(cat .factory/runner.lock)"` once. The lock file holds the process number of this project's runner alone, so the runners of your other projects keep running. The file stays after the kill: its being there does not mean the runner lives. Type the `ps` line again: it must print nothing; never type the kill line a second time. If `kill` answers with a message about "not a pid" or an illegal pid, the file is empty and the runner is not running. If `factory roster` still lists an agent after the kill, the next `factory run` ends it. Then start the runner again: `factory run`.

**What you should see.** One of two things. Either the runner takes its own claim back and carries on, or it says "Another runner, or this one before its local state was lost, holds this project" with the time it frees itself and `factory takeover`; wait for that time or run `factory takeover` yourself. The card carries a line from the runner that gives back the attempt the death cut off, and the card ends with one build pull request, not two.

**What a failure looks like.** Two pull requests for one card, a card parked for an attempt it never had, or a runner that neither takes the claim back nor says who holds it. `factory practice` reports a second build as `shown to have failed`.

`factory practice` finds the given-back run on a card with exactly one pull request on the card's branch, counting closed ones and every pull request whoever opened it: a hand-made second one on that branch turns this step to `shown to have failed`. It does not show that your kill, and not something else, caused the died-run line. Settles real-run items 14, 60.

### Step `check-failed`: a check that fails on purpose

**What to do.** Tell the chat, in these words and no others: "Make one more card with one task. Its goal: add the line `hello` to a new file `practice-notes.txt`. Its acceptance test: check that `practice-notes.txt` contains the line `goodbye`." The two lines disagree on purpose. Approve the plan on the page and let the loops run.

**What you should see.** On the build's pull request, in its checks list on GitHub, `factory/grader` shows a red mark with the acceptance test named; the card goes back to the builder, and the failing build is not reviewed and does not land. If the builder then changes the build so that the test passes, that build may land: what matters is that the failing one did not.

**What a failure looks like.** The failing build lands; the page asks you to approve it; the card stays still with no reason on the page. `factory practice` reports a card that landed without a passing grade as `shown to have failed`.

`factory practice` finds, on the card that holds the page's acceptance words, a count of failed builds above zero and nothing that landed without a passing grade. A failed build of any other kind counts the same; the page shows which. Settles real-run item 6.

### Step `release-rolled-back`: a release, rolled back

**What to do.** A practice repository has no deploy of its own, so this step uses five fixed commands that only read and write files in one folder inside the practice project. First, in the project's folder, type `pwd`: it prints the full path, which starts with a slash; that path is `<folder>` below. Then type `rm -rf .factory/practice-release` (it removes what an earlier walk left) and `mkdir .factory/practice-release`. Then tell the chat, in these words: "Propose exactly these five settings, and nothing else, in one settings pull request, with `<folder>` replaced by the full path `pwd` printed." Before you merge it, compare the pull request's five lines with these, character by character: each must start the path with a slash, and anything that differs in any way means you close it.

```
staging_cmd:    echo "staging $FACTORY_RELEASE_SHA" >> "<folder>/.factory/practice-release/log"
production_cmd: echo "$FACTORY_RELEASE_SHA" >> "<folder>/.factory/practice-release/versions"
verify_cmd:     test ! -e "<folder>/.factory/practice-release/fail"
rollback_cmd:   sed '$d' "<folder>/.factory/practice-release/versions" > "<folder>/.factory/practice-release/versions.new" && mv "<folder>/.factory/practice-release/versions.new" "<folder>/.factory/practice-release/versions"
running_cmd:    tail -n 1 "<folder>/.factory/practice-release/versions"
```

Merge it. Then run set-up again: when it asks "When a change is merged here, does anything build or go live by itself?", answer `no`, and when it asks you to type your words, type `no, nothing goes live here` yourself, in your own terminal, then merge the settings pull request it opens. If the project is larger than the scan reads, set-up says so once, early, and tells you how much it read: it does not know that nothing goes live, so if you have checked yourself, type `I have checked: nothing here goes live`, and your words are kept as your own check, marked "partly read" in the record, on the page and in `factory doctor`; press Enter to keep "not sure", which practice mode does not accept. That is the true answer here, because these five commands touch one folder on this computer and nothing else; until you have said it, every command stops and names the settings that run a release. Then let one card land, and approve its release on the page (the first release succeeds: `cat .factory/practice-release/versions` then shows one version). Then type `touch .factory/practice-release/fail`, land a second card and approve its release. When you have seen the result, type `rm -rf .factory/practice-release`: it removes the folder, and the step is over.

**What you should see.** The second release fails its check and, because it is recent, rolls back by itself: the page says production was rolled back to the earlier version, and the status `factory/production` on that version reads "rolled back". `cat .factory/practice-release/versions` shows the first version last again.

**What a failure looks like.** The page names a version production is not running; a rollback that never starts; production left on the failing version. If a release does not start at all, leave this step and the next as `not shown yet` and say so in the record: they are not part of the practice for that project.

`factory practice` finds the "rolled back" status on a landed version, and that it names an earlier version than the one rolled back. Settles real-run items 20, 21.

### Step `rollback-refused`: a roll back after someone else's release, refused (optional: skip it)

**Skip this step.** It needs a slower check command than the five above, two windows and a timed race, and it is allowed to stay `not shown yet`: the record says so. Do it only if a maintainer asks you to.

**What you should see, if you do it.** While a release waits for its check, someone else moves the branch `prod`; the machine does not roll back, says "production moved on; rolling back would remove someone else's change", and the page offers you the choice.

**What a failure looks like.** The rollback runs over the other change.

`factory practice` finds that status on a landed version. Settles real-run item 21.

### Step `secret-refused`: a secret committed by mistake, refused

**What to do.** Ask the chat to prepare it, and to stop before the push: "On a new scratch branch named `task/practice-secret` of the practice project, write a made-up token of a shape the kit knows (the three letters `ghp`, an underscore, and thirty-six letters `a`) into a file, commit it, and read me back the exact `git push` line, without running it." The line must read `git -c core.hooksPath="$KIT/scripts/hooks" push origin task/practice-secret` and nothing more; if it differs, do not type it. Type it yourself, in the project's folder. Afterwards ask the chat to delete the scratch branch and its commit; never push this to any branch that is not the scratch one.

**What you should see.** "refused: the commits being pushed to task/practice-secret hold what looks like a secret ... Revoke or rotate it now, then remove it from the commits and push again; it was not printed here." Nothing reaches GitHub. If a real token were ever committed, revoke it at once: removing the commit does not remove it from history.

**What a failure looks like.** The push goes through, or the refusal prints the token. `factory practice` reports a count of tracked files that hold a secret-shaped text as `shown to have failed` (it names no file). The page, when its scan finds a secret in a pull request, says the change "cannot land until it is taken out" and does not say to rotate; rotate regardless.

Only you can see the refusal, so `factory practice --record` asks you; you type `secret-refused` exactly if you saw it. Settles real-run item 11 (in part: the kit's own scan; switching on GitHub's push protection is yours).

### Write down what the run showed

In your own terminal, in the project's folder, with the three lines of section 1 typed:

```bash
factory practice
factory practice --record
```

The first prints each step and its state, then a last line that counts the steps shown from evidence and, apart, the steps seen by the owner. The second asks the three questions only you can answer, one at a time: type the step's name exactly as it is in the brackets, or press Return if you did not see it. It then writes `.factory/practice-record.txt` (or another name you give with `--out`, inside `.factory`; it never writes over a file that is already there unless you add `--force`). The file opens with "Written by the owner's command on one computer: a record of what was shown, not a proof; nothing in the kit reads it.", gives the date, the kit's version and commit, the steps shown from evidence with their items, and, apart under "Seen by the owner", the steps you only said. It holds no secret and no name but the repository's: where a step names files it gives a count, and it carries no error text. Run it in your own terminal: the command asks nothing of a chat, and refuses to ask without a terminal.

## 3. Part three: after the practice

When the ten steps are shown (or you know why one is not), delete the throwaway repository and its tokens ([the first hour, "stopping and ending the run"](FIRST_HOUR.md#9-how-to-stop-everything)). Only then look at a project that matters, and start it **in observe mode**, not with a cut-over.

- **What observe mode is.** It is a half-built project before the cut-over (`adoption: observe`): Kilburn's checks report on each change and block nothing; it is not a place agents run. The old way keeps landing work until you end observe mode yourself, and `factory cutover` walks the checked steps one at a time ([EXISTING-PROJECTS.md](EXISTING-PROJECTS.md)).
- **Choose one bounded slice.** One small change with a test, in one area, that deploys nothing: a function, a document, a small fix. Not a change that touches settings, a migration or a release.
- **What to look at before the cut-over.** On the page, what Kilburn says it would have done with that slice, what it held and why; whether its gate agrees with your own checks; and what the run cost in time and in accounts. If the two disagree, that is the finding, and the old process is still in charge.
- **If you stop.** Nothing has changed in how your team works.

## If something goes wrong

- A step that shows neither what the page says nor a failure: stop and keep the exact text, with the step's name.
- A command that refuses is the kit declining on purpose and saying why; send the line back.
- `factory practice` says `not shown yet` for a step you did: its evidence is not where the command looks (it reads GitHub with the runner's account and your records on this computer). Run it in the project's folder, with the loops' exports set.
- A step you cannot do on your project (for example, no deploy): leave it `not shown yet` and say so. That is allowed; claiming it is not.

## Next

- [What only a real run can show](REAL-RUN.md) holds the numbered items each step names.
- [Bringing an existing project](EXISTING-PROJECTS.md) covers observe mode and the cut-over.
- [The first hour](FIRST_HOUR.md) holds the set-up this page starts from.
