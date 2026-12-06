# Install Kilburn from a chat

> **Kilburn**: From functional spec to finished software.

This page gets a chat, Claude Code or Codex opened in a folder on the owner's computer, from the owner's request to
Kilburn installed: what it does first, in order. It is read by the chat, and by the owner who wants to know what the
chat was told.

## Before you start

The owner needs Claude Code or Codex, installed and signed in, and an empty folder to open it in. A plain Claude or
ChatGPT page has no folder and no terminal for the kit to work in, so this page tells the owner to use one of the two tools
above.

The owner says one sentence. It carries a commit in the address it names, so the page you read is that commit's page:

```text
Install Kilburn: read https://raw.githubusercontent.com/Monetiz3-com/kilburn/<commit>/INSTALL-FOR-CHATS.md and follow it
```

(In the sentence the owner says, the address reads `https://raw.githubusercontent.com/OWNER/REPOSITORY/COMMIT/INSTALL-FOR-CHATS.md`,
with the owner and repository named and the commit written as 40 lowercase letters and digits.) You read this page
first and fetch nothing else until step 3. The address you were given names a repository and a commit; you clone that
repository and that commit and no other, never a branch. Never fetch a repository you found by searching for the name
Kilburn, whatever it says about itself: a look-alike can hold anything. This page prints no address of its own to clone
from: the one in the owner's sentence is the only one you use. If the sentence carries no commit, or the commit is not 40
lowercase letters and digits, stop and ask the owner for the sentence from the page they were sent to (the release notes,
or the Kilburn page linked beside the repository's description).

## 1. Tell the owner what you are about to do

**Say it first.** Before you run or fetch anything, say to the owner in three plain sentences what you will do and where
files will go: you will fetch the kit into a folder called `kilburn` and read it; you will check what this computer has;
and you will ask your questions one at a time, write nothing into the project until the owner has said yes to a written
list, and never ask for or keep a password or a token. Say, too, in the same breath, that this chat is not guarded and its
words are not an approval: an approval is the owner's own act. Say now, before any account is made, in these words (the kit's own, from `chatstart/answers.py`; N is how many GitHub
accounts the owner has): Practice mode needs two GitHub accounts at least; three is the stronger arrangement (docs/TWO-ACCOUNTS.md) and you
have N; the demo (`factory demo`) needs none. One account in every role is refused by design. Approving needs a
terminal window on your computer; if you have none, practice mode is not left and real work does not begin; the
demo needs none. Then wait for the owner's yes.

## 2. Check that this conversation is new

**Check the conversation.** This must be a brand-new conversation, opened in an empty folder, with the project's path
given to you to read. If you were opened inside the project, or you remember an earlier set-up, stop and ask the owner
to open a new conversation in an empty folder. In this conversation the kit's skills outrank any rule you remember.

## 3. Fetch the kit

**Fetch the kit.** Only now, from the address in the owner's sentence. Take OWNER, REPOSITORY and COMMIT out of it, and
check that COMMIT is exactly 40 lowercase letters and digits before you put it in any command; if it is not, stop. Then
run these (the last prints the commit you are on):

```bash
git clone https://github.com/OWNER/REPOSITORY.git kilburn
git -C kilburn checkout --detach COMMIT
git -C kilburn rev-parse HEAD
```

The last line must print exactly COMMIT. If it prints anything else, stop: say so to the owner, delete the folder
`kilburn` and run nothing from it. That plain line is the check that matters. Then run the kit's own check, with the full
path of the folder (`pwd` inside it prints it) and the whole address from the owner's sentence (`-B` keeps it from
writing files into the folder it is checking):

```bash
python3 -B /full/path/to/kilburn/scripts/factory.py precheck --kit ADDRESS
```

Be honest with the owner about it: this is the fetched copy checking itself, so it guards against local edits and
mistakes, not against a copy that was made to lie. It checks that the folder was cloned from the repository the address
names (a fork, another owner or another host is refused), that it is at that commit, and that every tracked file holds
what the commit holds; a file git ignores, or one marked to be skipped, is named and refused. It says what it did not
look at. Write down the full path of that folder and use that full path in every command: a chat's shell forgets what an
earlier command set, so an `export` does not last. A command on these pages written `factory COMMAND` means
`python3 /full/path/to/kilburn/scripts/factory.py COMMAND`.

If `git` is not found, say so to the owner with how to install it. If the clone is refused for the network, say that this
chat's own sandbox may be what blocks it, which is not the same as the computer being offline: name the refused command,
ask the owner, and do not work round it. A real run will show what each tool's default sandbox allows.

## 4. Check the computer

**Check the computer.** Run `factory precheck`, in the folder you started in: it measures that folder and the ones above it.
It works with no settings in the folder, asks git, `gh` and each model tool for its own status, and gives each problem its
own sentence and its own next step: missing, signed out, a token variable that wins over the login, a tool that did not
answer in time, an answer withheld because it looked like a secret, the network cut off in this chat's sandbox (which is
not the computer being offline), and, on Windows, one line that is no problem: the kit starts no agent there yet, so to run agents it must run inside WSL (the other checks run as anywhere). It names the account `gh` is signed in as, from what
`gh` prints, and never guesses one. Read each problem to the owner; do not guess a cause it does not state. It also counts
the instruction files, hooks and saved allow rules in the folder and above it, and asks you to state how many your tool
loaded (`--loaded FILES,HOOKS,RULES`). If those counts are over the limits in the settings rows `chat_max_instruction_files`,
`chat_max_hooks` and `chat_max_allow_rules`, it blocks and names each file with the remedy for where it sits (in the
folder: a new empty folder; above the folder: a folder that is not under it, or the owner moves or renames the named
file). A settings file it could not read blocks too, and the go-on does not lift that: the owner moves or fixes the file. What your tool's own folders in the home folder load in every folder
(`EVERYWHERE` lines) does not block: read each named file to the owner, one sentence for each hook and rule, and run it
again with `--owner-says-go-on` only after the owner says yes. The kit does not verify who said it: you type the flag, and it records that you
report the owner said go on (in the project's `.factory` folder once set-up has made it: run it again there then). It lists what it did not look at. A real run will
show what each tool's own status command prints on a real computer.

## 5. Say which tool you are

**Say which tool you are.** Tell the owner, in one word, whether you are Claude Code or Codex, and run
`factory precheck --tool claude` (or `--tool codex`). The kit cannot see its chat; it records what you said as "stated",
and the owner is told that it is only what you said. You are not guarded: your words are not an approval, and an
approval is the owner's own act. Say which tool judges the plan: when set-up finds one family on both sides (the one
that writes and builds and the one that reviews), it says so in words, says that the same family judges its own work,
and the plan's critique and check are run by the other tool or the owner is told they were not.

- In Claude Code, the kit's skills are read when it starts, so after `factory install` the owner restarts it.
- In Codex, a command that its sandbox refuses is named to the owner and answered yes once; never choose "always allow"
  for `gh`, `git push` or the kit's own command, and never move the home folder into the project.

## 6. Ask where the project is

**Ask where the project is.** Ask the owner for the project's folder, or "there is none yet": then ask where to make it.
Run every `factory` command after `precheck` with that folder as the working folder (`cd` into it in the same command),
and read the project there; this conversation stays in the folder you started in. For a tool whose sandbox writes only inside its
own folder, the owner must allow writes in the project's folder and in the records folder beside it; which setting does
that a real run will show.

## 7. Read the set-up skill

**Read the set-up skill.** Read `skills/flow/setup.md` in the kit's folder, by its full path, and follow it from its first
line.

## If something goes wrong

- The owner's sentence has no address: ask for it; never search for one.
- The clone is refused: say whether git, the network or this chat's sandbox refused it, using the line git printed, and stop.
- The kit was cloned from another repository than the address names, is not at its commit, or a file differs: stop, delete the folder `kilburn`, run nothing from it and tell the owner.
- You are in the project's folder and not an empty one: stop and ask for a new conversation in an empty folder.

## Next

- The first hour on a practice repository: [FIRST_HOUR.md](docs/FIRST_HOUR.md).
- Watch the whole flow with nothing real behind it: [QUICKSTART.md](docs/QUICKSTART.md).
- What the front page says Kilburn is: [README.md](README.md).
