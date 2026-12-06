# Publishing the kit without publishing its past

> **Kilburn**: From functional spec to finished software.

This page gets the kit public as a new repository with one commit, and leaves the working repository and its history
private. It is for the owner of the kit, on the day of a public release; do the steps in order. Nothing here is done for
you: publishing is your decision, and what the world has seen cannot be taken back, so every check comes before you tell
anyone the address.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

## The first release and a later one

The steps are written for the first release. A step marked (first release only) is done once, while the public
repository does not exist; a release after the first skips it. What a later release does instead is in "A release after
the first", after step 3 of "Before you start", and in "Publish", where the public repository already exists. Every
other step is done each time.

## What a snapshot keeps and what it leaves behind

A repository carries more than its files. Every old commit keeps its author's name and address and its message. Old
pull requests keep their comments. Old versions of files keep what the current files no longer say. Making the
working repository public would publish all of it. So you publish a snapshot of the finished files as a new
repository with one commit, and leave this one as it is.

It keeps every tracked file as it is now: the code, the documents (including `docs/program`, the record of the build,
and `docs/history`), the licence, the change log and the notes under `changes/`.
It leaves behind the old commits, their authors and messages, the old pull requests and their comments, and any file
that was never tracked. Nothing in the working repository is changed or deleted.

## Before you start

You need:

- The finished kit as a folder on your computer, on the commit you mean to publish, with nothing uncommitted.
- A GitHub account that will own the new repository.
- Python 3.9 or newer and `git`, in a terminal (macOS or Linux; on Windows use WSL).
- For a release that carries a change to how the kit runs on Windows: a green run of the `windows` job of `.github/workflows/ci.yml` on that commit (open the "Actions" tab, choose "ci" and "Run workflow"), named in the change note. Without it the kit says Windows needs WSL, and the release does not say otherwise. The run is made in the working repository, on the commit the snapshot is made from: the public commit does not exist until the push.
- Your private names in `.factory/local-leak-terms.txt` in that folder (your own name, your company, your computer's
  name, one per line). The file is not tracked, so the snapshot does not have it; the check below reads it from the
  working folder. Make the folder and the file with `mkdir -p .factory` and a text editor. A line that starts with `#`
  is a comment, and a blank line is ignored. An example of the file, with made-up names:

```text
# private names: one on each line, never published
Jane Example
Example Widgets Ltd
janes-laptop
drop: widgets
```

  The names in this example are examples: do not copy them into your own file. They are written in this guide and in a
  test, so a file that holds them makes `publish-check` refuse both.

  A line `drop: WORD` settles a word: the checks that read this file never count that word again as a private name, even
  when it is a word of your git author name or of your computer's name. The file belongs to this computer and must
  never be in the repository: `publish-check` refuses a tracked one.
  A `drop:` line for a word that the repository holds, or ever held, in any version of that file on any branch git
  has is never honoured: it is not your word. The kit also keeps a mark of each word it refused, in git's own folder
  and in your own folder of the kit's files in your home folder; the mark matters only after the repository's history
  is rewritten (if this folder later holds a different project, the message names the file to delete). Not read: a
  copy that only the reflog or an unreachable commit holds, and a line the repository held under another file name.
  Where the history cannot be read in full (a shallow copy, say), no `drop:` line is honoured.
- A clone of the working repository that has its `origin/main`: `factory fragments check` and `tests/test_ceilings.py`
  compare with it, and refuse or fail in a copy that has none (a scratch clone with no remote, say).
- About half an hour.

Then, in the working folder:

1. Check that the go-ahead has been given: the last two go-ahead rounds recorded in `docs/program/BUILD-LEDGER.md`
   were clean, one after the other, and the owner has accepted the frozen commit. A go-ahead round is clean when it
   finds nothing serious and nothing medium; low-risk findings are kept in the ledger and fixed later (the owner's
   decision of 27 November 2026). Then run `python3 tests/firstday_marks.py --strict` in the working folder (it runs the
   first-day walks, about three minutes): it must exit 0. If it exits with another number it prints how many first-day
   faults are still marked, "N first-day faults are still marked", and the release stops there: no release is made while
   any first-day mark stands, failing or stale.
2. Pick the name and the address the one commit will show. On github.com click your picture (top right), then
   Settings, then Emails. Tick "Keep my email addresses private" and "Block command line pushes that expose my
   email". The page shows your private address, which ends in `@users.noreply.github.com`. Use that one, never your
   real address. A name such as "the Kilburn authors" matches the licence line; the name and the address are your choice, and nothing in the kit sets them.
3. Set the version you are publishing (this guide's examples say 0.9.3), and commit. 0.9.1 said that the kit is built
   and reviewed but has not yet met a real run; 1.0.0 is for after the first real run on a practice repository. The
   version has one home, `pyproject.toml` and `scripts/sfk/__init__.py`, and `python3 scripts/factory.py --version`
   prints it; `uv.lock` repeats it, and every page that states the kit's version does so in a sentence "Version
   X.Y.Z.". This command, run in the working folder with the version you are publishing, reads the current version from
   the code, refuses a version that is not `X.Y.Z` or is lower, sets the new one in the code and in `uv.lock`, finds
   every tracked page outside `changes/` that holds that sentence and changes it there, and prints each file it
   changed:

```sh
python3 scripts/releasing/setversion.py 0.9.3
```
   Check it: `python3 scripts/factory.py --version` prints the version you gave, and every page that states the version
   has a line that says "set to" it (today the README's "Project status" and the opening of `docs/program/PRD.md`).

   (First release only.) First take every build ticket id and build phrase out of `CHANGELOG.md`; the words of each entry stay, because an id
   that a public reader cannot follow adds nothing. The cleaned text is ready in
   `docs/program/CHANGELOG-for-0.9.0.md`: copy it over `CHANGELOG.md`. Only a release changes that file, and this is that
   release.

   (First release only.) Four sentences of `docs/LEARNINGS.md` are changed in the same release, because that page is edited only by a
   release too. Replace "(the first trial needed the TypeScript compiler)" with "(it needs the project's own compiler)",
   so that no page names the language tooling of a private project, "(phase 6, five real issues)" with "(the first
   real project, five real issues)", "Messages survive a stopped coordinator." with "Messages survive a stopped agent that
   routes them." and "needs no coordinator." with "needs no routing agent.", so that no page names a role of the first
   project.

   (Every release: a note added to the list since the last release loses its figure, and the others say "already removed".) Change notes under `changes/` give a figure from a run on a private project (its size, how long a build took,
   how much memory it used), and a note already on main is never edited on a working branch, so the release change
   edits them. The list of the notes and of the words each one gets in place of its figure is one file,
   `scripts/maintainers/private_figures.json`, which this command and `factory publish-check` both read. The list also holds
   phrases of `docs/LARGE-PROJECTS.md`, `docs/SETTINGS.md` and `docs/program/BUILD-W19.md`: those pages were reworded by
   hand, and the phrases are there so that a figure cannot come back (the command says "already removed" for them). Run
   this in the working folder; it changes the notes and prints each file it changed. The patterns carry no number, so that this
   page does not repeat it:

```sh
python3 - <<'EOF'
import json
import re
from pathlib import Path

for item in json.loads(Path('scripts/maintainers/private_figures.json').read_text()):
    path = Path(item['note'])
    done = re.subn(item['old'], item['new'], path.read_text())
    path.write_text(done[0])
    gone = done[1] == 0 and item['new'] in done[0]
    print(item['note'], 'changed' if done[1] == 1 else 'already removed' if gone else 'NOT CHANGED: look at the file by hand')
EOF
```

   `factory publish-check` then confirms it. It refuses a snapshot in which a listed note still holds the figure it is
   to lose, and it names the note. It also refuses a text file (`.md`, `.txt` or `.json`) that names a project as
   private and gives, on the same line, a duration, a memory size or a count of files, areas or documents; and one that
   has a paragraph naming a project as private and also giving its size in the millions (the word itself, a figure
   that ends in a capital M, or a number written with commas to seven digits or more). It does not catch a figure
   written another way, or one beside other words for the project, so the review of the snapshot still reads the pages
   that describe it.

   Any other page that `python3 scripts/factory.py fragments check` names as edited only by a release gets its change in
   this step too.

   (First release only.) Then change the top heading of `CHANGELOG.md`, so that the file holds `## [Unreleased]` once
   (the cleaned text you copied has only that one): the heading `## [Unreleased]` at the top becomes `## [<version>] - `
   and today's date, and a new empty `## [Unreleased]` heading goes above it. The older block further down already has
   its own heading, `## [Between 0.1.0 and 0.3.0]`. Put this entry at the start of that version's section, and fill in
   what is true when you publish, from `docs/program/BUILD-LEDGER.md` (the numbers of the go-ahead rounds and the frozen
   commit) and from `python3 tests/fast.py` (how many tests pass):

   ```text
   First public version, <version> (beta). Tested: the tests pass (the number), every change was reviewed by a second
   account, and go-ahead rounds (their numbers) ran on the frozen commit (its short hash). Not yet run: the kit has
   not yet met a real run, with a real model tool and a real GitHub. The first run, on a practice repository, comes
   next, and 1.0.0 follows it. What is known to be wrong, and when it is planned to be fixed, is in
   docs/KNOWN-ISSUES.md; testers are welcome.
   ```

   In `CHANGELOG.md` make the page's name a link to it.

   Then run the document tests in the working folder. Publish only when they pass: a page that still states another
   version, or a page this step left half changed, fails them.

```sh
python3 -m unittest discover -s tests -p 'test_doc*.py'
```

   Commit all of it in the working repository (`git add -A` then `git commit -m "Version <version>"`). Right after that
   commit, `python3 scripts/factory.py fragments check` prints "refused", by design: it refuses a change that edits a
   file only a release may edit, and this commit is that release. Run it before the commit to see which files it names,
   and do not take its refusal after the commit for a fault. Do not run
   `factory.py fragments render`, for the first publication or a later one: it folds the notes under `changes/` into
   the change log as they stand, with their own headings, and deletes them. The notes stay in the published tree as the
   build's own record, like `docs/program` and `docs/history`: the build's ids in them stay, and a note already on main
   is never edited.

### A release after the first

The public repository exists, so the steps marked (first release only) are not done, and the change log, the
ceilings and the README follow from what is already there. In the working folder, in this order:

1. Do step 1 of "Before you start" (the first-day check and the go-ahead) and step 2 (the name and the address).
2. Set the version and commit it: `python3 scripts/releasing/setversion.py <version>`, then `git commit -am "Version
   <version>"`. The commit comes first because the next step counts the code as committed and refuses while `scripts/`
   has changes that are not.
3. Lower the ceilings and name the commit they follow: `python3 scripts/factory.py ceilings --write`. It rounds every
   raised ceiling down to the next hundred above what the folder holds, and writes `CONTRIBUTING.md` and
   `docs/program/FREEZE`. Then make README's sentence about the core's ceiling say the new number:
   `python3 scripts/releasing/setversion.py --ceiling`. `python3 scripts/factory.py ceilings --check` then says "the
   block is what the command prints". Commit `CONTRIBUTING.md`, `README.md` and `docs/program/FREEZE`.
4. Write the change log's entry by hand: a heading `## [<version>] - ` and today's date between the empty
   `## [Unreleased]` and the heading of the version before it, with the same account of what is proven and what is not
   as the entry of the first release above (the tests that pass, from `python3 tests/fast.py`, and the numbers of the
   go-ahead rounds and the frozen commit, from `docs/program/BUILD-LEDGER.md`). Never copy
   `docs/program/CHANGELOG-for-0.9.0.md` over `CHANGELOG.md`: that erases the entries of the releases already made. Never
   run `fragments render`.
5. Run the private-figure command of step 3 of "Before you start" (a note added to its list since the last release
   changes; the others say "already removed"), then the document tests (the command above), and commit with
   `git commit -am "Version <version>"`.
6. Make the snapshot, fill in the public address and check it (steps 1, 2 and 3 below, which are the same), then publish
   with "A later release" in step 4.

## 1. Make the snapshot

Set `SOURCE` to the folder of the finished kit, `SNAPSHOT` to a new folder that does not exist yet, and your chosen
name and address. Then run these lines in a terminal. They copy only tracked files and make one commit.

```sh
: "${SOURCE:?set SOURCE to the folder of the finished kit}"
: "${SNAPSHOT:?set SNAPSHOT to a new folder}"
: "${PUBLISH_NAME:?set PUBLISH_NAME to the name the commit will show}"
: "${PUBLISH_EMAIL:?set PUBLISH_EMAIL to your private GitHub address}"
test ! -e "$SNAPSHOT"
mkdir -p "$SNAPSHOT"
git -C "$SOURCE" archive HEAD | tar -x -C "$SNAPSHOT"
git -C "$SNAPSHOT" init -q -b main
git -C "$SNAPSHOT" add -A
git -C "$SNAPSHOT" -c user.name="$PUBLISH_NAME" -c user.email="$PUBLISH_EMAIL" commit -q -m "Kilburn"
git -C "$SNAPSHOT" log --format='%an %ae' -1
```

The last line shows the one commit's author. Look at it: it must be the name and the private address you chose.

## 2. Fill in the public address

The kit's public address, and the form of the one sentence an owner says to a chat, are written in one block, these two
lines, and every other page repeats them exactly (`tests/test_w22_fs_23.py` holds that). The sentence carries the
release's commit in the address it names: the form below has `<commit>` in it, and the sentence for a published version,
with its real commit, is written outside the files (see "Publish" below). A chat reads the page at that commit, fetches that
commit and checks it; it never fetches a branch or a repository found by searching the name:

KIT-ADDRESS: https://github.com/Monetiz3-com/kilburn.git
KIT-SENTENCE: Install Kilburn: read https://raw.githubusercontent.com/Monetiz3-com/kilburn/<commit>/INSTALL-FOR-CHATS.md and follow it

Every page that tells a reader to `git clone` the kit (the README, the quick start, the first-hour guide and the page for chats) holds the
same marked placeholder for the address of the public copy, and the README and the page for chats hold the form of the
owner's sentence. The check below refuses the snapshot while any tracked text
file still holds one of the two placeholders, however many pages that is: it names each file and line. The fill step
below finds the pages by searching for them, not from a list; it leaves `<commit>` alone, since no file can name its own
commit. The address exists
only once the public repository does: for the first release, make that empty repository now (first release only: the
first three points of step 4, "Publish"); for a later one it is the address the repository already has. Then set
`ADDRESS` to its address (the one ending in `.git`) and `RAW` to the base of its raw file address, in the form `https://raw.githubusercontent.com/OWNER/REPOSITORY` (no commit, no file name), and run, in the snapshot folder:

```sh
cd "$SNAPSHOT"
: "${ADDRESS:?set ADDRESS to the address of the new public repository}"
: "${RAW:?set RAW to the base of the raw file address of the new public repository}"
git grep -qE 'PUBLIC-(REPOSITORY-ADDRES[S]|RAW-BAS[E])>' &&
  git grep -lzE 'PUBLIC-(REPOSITORY-ADDRES[S]|RAW-BAS[E])>' | xargs -0 sed -i.bak \
    -e "s#<PUBLIC-REPOSITORY-ADDRES[S]>#$ADDRESS#g" -e "s#<PUBLIC-RAW-BAS[E]>#$RAW#g"
find . -name '*.bak' -not -path './.git/*' -delete
git add -A
git -c user.name="$PUBLISH_NAME" -c user.email="$PUBLISH_EMAIL" commit -q --amend --no-edit
git log --oneline | wc -l
```

The square brackets keep this page from holding the placeholder itself, since the check reads this page too. The
commit is amended, not added to, so the snapshot keeps its one commit: the last line must print `1`.

## 3. Check it before it goes out

Your private names are in `.factory/local-leak-terms.txt` in the working repository, which the snapshot does not
have: tell the check where to find it with `--terms-from`. Without a list of names the check cannot say the snapshot
is clean, and it says so. `ADDRESS` and `RAW` are the public copy's two addresses from step 2: the account the public
copy is under may be one of your private names, so `--public` allows a name inside those whole addresses, and nowhere
else in the snapshot.

```sh
cd "$SNAPSHOT"
python3 scripts/factory.py publish-check --terms-from "$SOURCE" --public "$ADDRESS" --public "$RAW"
```

It reads the tracked files and the commit, and prints what it found: a name, a path on a computer, an address, a
secret, more than one commit, an author address that is not private, the placeholder for the public address still in
a file, or a tracked file under `.factory/` or the agent tool's local settings file (a record one computer kept of its
own runs, not for readers: take it out with `git rm` in the working repository). The build's own records kept on
purpose (`docs/program/`, `docs/history/`, `changes/`) are not refused. It changes nothing. If it finds anything, fix
the working repository, commit there, and make the snapshot again from the start. Publish only when it prints
`publish-check: clean`.

One thing can look like a leak and not be one. The check, and `python3 scripts/factory.py scan .`, also treat each word
of four letters or more of the git author name of the computer they run on, and the name of the computer itself, as
private names. If a word of that name is also a word the kit's own files use (a product's name, for example), they
report hits in many files: a made-up two-word name has produced hundreds of findings, and an ordinary project scan has
shown more than a thousand files with hits. Open each one: if it is only that word and not a private name of yours, it
is not a leak. Say so once: add the line `drop: WORD` (the word itself) to `.factory/local-leak-terms.txt` in the working
repository, and the word is never counted again. The check reads that file there, never in the snapshot, and refuses a
snapshot that carries one. A word found in more than five files is said in one sentence that gives this line, and every
file still counts. For one run, put `FACTORY_SCAN_NO_LOCAL=1` in front of the command: it leaves out the git author name
and the name of the computer, and nothing else, so put each word of your name that is a real private name in the file,
where it is always looked for.

## 4. Publish

The first release makes the public repository and pushes the snapshot's one commit to it. A later release adds one new
commit to the history the public repository already has: see "A later release", at the end of this step.

1. (First release only.) Open github.com, click the "+" at the top right, then "New repository".
2. (First release only.) Choose the owner (your account or your organisation) and a name (for example `kilburn`). Choose
   "Public". Leave "Add a README file", "Add .gitignore" and "Choose a license" off: the repository must be empty.
   Click "Create repository".
3. (First release only.) Copy the repository's address from the page that opens (the one that ends in `.git`). If you made the repository
   already, in step 2, skip to the next point.
4. (First release only.) In the snapshot folder, add it as the remote and push the one commit (`ADDRESS` is the address set
   above):

```sh
cd "$SNAPSHOT"
git remote add origin "$ADDRESS"
git push -u origin main
```

   GitHub asks you to sign in the first time. Use your own sign-in, never a token you made for the kit's agents.
5. Write the one sentence for this release, with its commit. The commit's name cannot be written inside the files it
   names, so the sentence lives outside them: in the release notes on the releases page and in the repository's
   description. Print the commit and put it in the form from step 2, in place of `<commit>`:

```sh
git rev-parse HEAD
```

   The sentence reads `Install Kilburn: read ` then the raw base, `/`, the commit's full name that line printed,
   `/INSTALL-FOR-CHATS.md`, and ` and follow it`. Open "Releases", then "Create a new release", name the tag `v<version>`
   (the version you set) and make it point at that commit on `main`, never at a branch, and paste the sentence into the
   notes; put it on the Kilburn page that the repository's website link points to too. The owner is given this sentence, never the form.
6. Keep the working repository private, or archive it (its Settings, then "Archive this repository"). Do not switch
   it to public.

### A later release

The snapshot of step 1 is made, filled in and checked as for the first release, but its commit is never pushed: it has
no history in common with the public repository's. What is published is its files, as one new commit on top of the
history the public repository already has. The older commits stay as the world has seen them, and the push is never
forced. `PUBLIC` is a new folder, `ADDRESS` the public address (step 2), `VERSION` the version you set, and the name
and the address are the ones of step 2 of "Before you start":

```sh
( set -e
: "${PUBLIC:?set PUBLIC to a new folder}"
: "${ADDRESS:?set ADDRESS to the address of the public repository}"
: "${SNAPSHOT:?set SNAPSHOT to the folder of the checked snapshot}"
: "${VERSION:?set VERSION to the version you are publishing}"
: "${PUBLISH_NAME:?set PUBLISH_NAME to the name the commit will show}"
: "${PUBLISH_EMAIL:?set PUBLISH_EMAIL to your private GitHub address}"
test ! -e "$PUBLIC" || { echo "$PUBLIC exists: use a new folder" >&2; exit 1; }
git clone -q "$ADDRESS" "$PUBLIC"
git -C "$PUBLIC" rm -rq --ignore-unmatch .
git -C "$SNAPSHOT" archive HEAD | tar -x -C "$PUBLIC"
git -C "$PUBLIC" add -A
git -C "$PUBLIC" -c user.name="$PUBLISH_NAME" -c user.email="$PUBLISH_EMAIL" commit -q -m "Kilburn $VERSION" ||
  { echo "nothing to commit: the public repository already holds these files, so there is nothing to publish" >&2; exit 1; }
test "$(git -C "$PUBLIC" log -1 --format=%s)" = "Kilburn $VERSION" ||
  { echo "the newest commit is not Kilburn $VERSION: do not push" >&2; exit 1; }
git -C "$PUBLIC" log --format='%an %ae' -1
git -C "$PUBLIC" diff --stat HEAD~1 | tail -1 )
```

The block stops at the first thing that fails and says what: a folder that exists, nothing to commit (the public
repository already holds these files: there is nothing to publish, and the previous release is not this one), or a
newest commit that is not `Kilburn <version>`. If it stops, do not push. When it ends well, its first line shows the new
commit's author: it must be the name and the private address you chose. The last shows what changed since the last
release; read it against what you meant to publish. Then push, with your own sign-in:
`git -C "$PUBLIC" push origin main`. The sentence for the release notes is written with the commit that push made, which
`git -C "$PUBLIC" rev-parse HEAD` prints.

If `main` is protected so that this push is refused (a rule that covers administrators, or a ruleset with no way
round for you), do not weaken the rule for good. Either allow your own account to bypass it for this one push, or push
the commit to a branch with `git -C "$PUBLIC" push origin HEAD:release-<version>` (the version you set), open a pull
request from that branch into `main`, and merge it with "Squash and merge" or "Rebase and merge", so that exactly one
commit lands on `main` (a merge commit lands two). That commit is not the one you made: look at its author again, then
write the sentence for the release notes with the commit `git -C "$PUBLIC" fetch origin` and
`git -C "$PUBLIC" rev-parse origin/main` print.

## 5. Switch on, on the new repository

(First release only, except the run of the kit's own checks, which is done again for each release.) Do these before
you tell anyone, because the security contact and the checks depend on them. GitHub renames its
settings pages now and then: if a name below is not there, look for the nearest one.

1. **Private vulnerability reporting.** `SECURITY.md` tells the world to use the "Report a vulnerability" button, so
   the button must exist. Open the repository's Settings, then "Advanced Security" (older layouts: "Code security
   and analysis"), find "Private vulnerability reporting", click "Enable".
2. **Branch protection on `main`.** Settings, then "Branches", then "Add branch protection rule" (or "Rules", then
   "New branch ruleset"). Branch name pattern `main`. Tick "Require a pull request before merging". Save.
3. **The kit's own checks.** The snapshot includes `.github/workflows/ci.yml`, which is started by hand only (the
   kit's own checks are the ones in CONTRIBUTING.md). Open the "Actions" tab, click "ci", then "Run workflow", and
   run it once. On a public repository the hosted checks cost nothing. Then choose, as the owner, whether the checks run
   on every pull request: the file starts by hand only (it has no `pull_request` trigger), a test holds that, and adding
   the trigger is a change you make to the file and to that test on purpose. The choices and what each costs:
   - **By hand, as shipped.** A pull request from someone you do not know gets no automatic checks, and nothing runs
     until you click "Run workflow" for it. It costs you one click for each pull request, and no hosted minutes you did not choose to spend.
     "Run workflow" starts the checks on a branch of the repository itself and not on a fork's pull request, so push the
     branch into the repository first, or run the checks on your own computer (CONTRIBUTING.md).
   - **A `pull_request` trigger.** The checks start by themselves on every pull request, so each one shows a result before you read it. Each run
     takes the better part of an hour of hosted time (the note at the top of the job in the file says how long), which on a
     private repository counts against your plan's minutes. The workflow reads the repository and writes nothing (its
     `permissions` is `contents: read`). For a pull request from a fork, GitHub's own setting for fork runs (Settings,
     Actions, General) decides whether the run waits for your approval first: leave it on.
   - **A `push` trigger as well.** Checks also run on every push to a branch, which is more runs for the same minutes each.
   - **Do not use `pull_request_target`.** It runs with the repository's own permissions and secrets, and this workflow runs the
     code a pull request brings.

## 6. Before you tell anyone: what to check on the new repository's page

Open the repository in a private window (not signed in) so you see what a stranger sees, and look at each of these.

1. **One commit, by the name you chose.** (First release.) The Code tab says "1 Commit" (or "1 commit" next to the
   branch name). Click it: the author is the name and the private address you chose, nothing else. The Insights tab,
   then "Contributors", shows one contributor. After a later release the newest commit is the new one, by the name and
   the address you chose, and the commits before it are the ones the world has already seen: nothing in it names a
   person.
2. **The licence.** The right-hand side of the Code tab says "Apache-2.0 license". Open `LICENSE` and `NOTICE`:
   NOTICE says "Copyright" and the year and "the Kilburn authors" (or the name you chose in step 2 of "Before you start", with the licence line changed to match).
3. **The first page reads well.** The README shows under the file list. Click two links in it (the first hour and
   the quickstart): both open.
4. **The security button.** Click the "Security" tab. It shows "Report a vulnerability". Click it once to see that
   the form opens, and close it without sending anything.
5. **The contact in the files is a button, not a person.** Open `SECURITY.md` and `CODE_OF_CONDUCT.md`: neither names
   an email address or a person. If either does, stop: fix it in the working repository and start again from
   step 1. Both say what a reporter does if the button is not there: open a public issue that says only that a report
   is waiting and asks a maintainer for a private way to send it, with no detail and no names. Check that both say so, and that you
   will answer such an issue with a private way to send the report.
6. **No private name anywhere.** Press `t` on the Code tab for the file finder, or use the search box with
   `repo:OWNER/NAME` and each of your private names from `.factory/local-leak-terms.txt`: each search finds nothing.
7. **Only what you meant.** The Issues, Pull requests and Discussions tabs are empty (after the first release: those
   that people opened); there are no Releases and no tags you did not make.
8. **The checks.** The Actions tab shows the `ci` run you started in step 5, finished and green.
9. **The version.** `pyproject.toml` says `version = "<version>"` (the one you set), and the top of `CHANGELOG.md` says what is proven and
   that the kit has not yet met a real run. Open `CHANGELOG.md` and search it for `FK-`: nothing is found. The check of step 3 looks for every
   style of the build's ids and for its build phrases, and refuses a change log that holds one, and a
   `docs/LEARNINGS.md` that still has its old words.
10. **The name, the version and the checksum.** The name on the Code tab is the one you chose in step 2 of "Before you
    start", `python3 scripts/factory.py --version` prints the version `pyproject.toml` and `scripts/sfk/__init__.py`
    state, and `factory doctor` prints one line that starts `info    kit: Kilburn version`. It holds the version, the commit (with "with
    local changes" when a file under `scripts/` differs from it) and a checksum of every `.py` file under `scripts/`,
    at any depth, by name and bytes with line endings made alike. It does not cover skills, pages, templates, tests or
    anything outside `scripts/`, and compiled files are not read. Write that line in the release notes, beside the
    sentence of step 4, so that a reader finds the published value. A reader who runs `factory doctor` on a copy of the
    kit and gets another checksum sees that the files differ from the published ones. The line does not stop a forger:
    whoever changes the code can change the line that prints the checksum too, so it helps an honest reader who
    compares, and proves nothing against someone who made a copy to deceive.

## If something goes wrong

- **A later release has been pushed and is wrong.** The pushed commit stays in the public history: do not force the
  push to take it away. Fix it in the working repository and publish the next version the same way.
- **`publish-check` finds something.** Fix the working repository, commit there, and make the snapshot again from
  step 1; the snapshot is never edited by hand beyond step 2.
- **A check on the new repository's page fails.** Do not tell anyone. If the repository is wrong, delete it (its
  Settings, then "Danger Zone", then "Delete this repository"), fix the working repository, and start again from step
  1. A repository that has been public even for a few minutes may already have been copied: this is why you look
  before you tell.

## Next

The first real run is two tiny waves, one trivial task each, on a practice repository, on your own computer (the guide is
[docs/FIRST_HOUR.md](FIRST_HOUR.md)). When it has gone through and what it found is fixed, publish again the same way
with version 1.0.0 and a changelog entry that says what the real run showed.
