# Your first day, and the days after

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

This page is for the owner who has Claude Code or Codex and has not set Kilburn up yet: it gives the exact lines to say in a new conversation in each tool, the lines to come back the next day, and what to do with two projects on one computer.

## Before you start

You need one of the two tools, installed and signed in, and a *terminal*: the window where you type a command and press Enter. Claude Code and Codex both run inside it. A plain Claude or ChatGPT page is not either tool: it has no folder and no terminal for the kit to work in.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder; `$KIT` is the folder the kit was cloned into.

A *conversation* is one chat with the tool, from the moment you open it until you close it. A *new* conversation remembers nothing of an earlier one. A *folder* is a place on your computer that holds files; an *empty* folder holds none.

## 1. Open a new conversation in an empty folder

Make a new empty folder for the conversation, outside the project. Open a terminal in it, then start the tool:

- Claude Code: type `claude` and press Enter.
- Codex: type `codex` and press Enter.

A conversation that already knows an earlier set-up may follow what it remembers, and a conversation opened inside the project reads the project's own files before it reads Kilburn's. So start fresh, each time you set up or come back.

## 2. Say the first line

In either tool, say the one sentence that the release notes of the version you were sent give you. It starts with `Install Kilburn: read ` and ends with `/INSTALL-FOR-CHATS.md and follow it`, and between the two is the address of the page written for chats, at the commit of that version:

```text
Install Kilburn: read ADDRESS-OF-THE-PAGE-AT-THAT-COMMIT/INSTALL-FOR-CHATS.md and follow it
```

The chat reads [the page written for chats](../INSTALL-FOR-CHATS.md) and follows it. That page tells the chat to ask you, before anything else, whether this is a brand-new conversation, and to stop and ask for a new one if it is not. It also tells the chat to say that it is not guarded and that what it says is no approval: an approval is your own act, typed or pressed by you.

If your project already has its own way of working, the chat asks you its two questions in the conversation, one at a time: whether a new private repository may be made for this project (yes, no or not sure), and whether anything outside the repository, such as a hosting service or a server, makes a merge go live (yes, no or not sure). It writes both answers into an answers file (the keys are `new_repo` and `outside_wiring`), so that nothing is assumed in silence, and runs `factory fresh --look --answers FILE`: the look reads the project, says "What I found" and what Kilburn would do, and writes nothing. If the folder is empty and you say it is a new project, the chat also writes `project: new` into that file; it writes that only from your own word, never from a guess, because an origin that shows no branch cannot be told from one that hides its branches, and your word is what makes the folder new. The chat does not run it without that file, because the look asks its question at a terminal and a chat has none. `factory fresh --yes` carries the plan out; it is yours to type at your own terminal, and the chat gives you the exact line.

## 3. Come back the next day

Set-up writes a short note for tomorrow in your project, and `factory comeback` writes it again and prints the first line for the next conversation. The note says when it was written, so every run of set-up or of `factory comeback` writes it again, even with the same answers; it is kept out of git, so nothing of the project changes by it. It is yours to run: the chat gives you the exact line to type at your own terminal. The kit refuses it only inside an agent's run, and it runs from a plain shell with no terminal too, so the note is a reminder and no record: anyone who can write files in the project can write it.

The note is one file in the project's `.factory/work/handover` folder, named after the project's folder. It holds the mode, the call made at set-up, which tool the chat said it was, what you do next and any plan files not yet committed. It holds no message of any chat. The line to say in a new conversation, in an empty folder, has this form:

```text
Open a new chat in an empty folder and say: "Read NOTE, then read KIT/skills/flow/owner.md, and go on from there. The project is at PROJECT."
```

NOTE, KIT and PROJECT are the full paths that `factory comeback` prints. The chat does not remember yesterday: the note and the project's own files are all it has.

## 4. Two projects on one computer

Keep one copy of the kit and give each project its own folder. Open a new conversation for each project, in its own empty folder, and give it that project's path to read; never one conversation for both. Each project keeps its own note, in its own `.factory` folder. The folder of skills in your home folder is shared by every conversation on the computer, so installing the kit for the second project changes it for the first; [INSTALL.md](INSTALL.md) says what install does to it. Practice mode keeps its approvals in one folder that the kit does not tell two projects apart in: use a different one for each ([PRACTICE.md](PRACTICE.md)).

## 5. What the guard covers

The guard covers the factory's agents, not chats you open yourself. A chat you open in a folder is a chat of your own: its words are no approval, and the files in its folder may change what it does. [THREAT_MODEL.md](../THREAT_MODEL.md) says who is typing and what the guard does not stop.

## 6. Which tools will do the work, and what if one may not run

A day's work has seven jobs: write the plan (the chat you are in does that), criticise it and check it, write the spec, review the spec, build, check the build, and review the change. Two tools do them by default: Claude Code builds and Codex reviews. Before it writes anything, set-up asks the rules that already exist whether each job has a tool that may run here, and says so in its own words. A tool may run when the guard for it has been shown working on a real run, or when the project's agents run in a container, or when nothing the project can reach is a cloud or a server. And the plan's critique and check go to the other model family than the chat's, unless you allowed one family on both sides.

When a job has no tool that may run, set-up stops with the job, the reason and each way out that would really make every job run, and writes nothing. Doctor prints the same as a problem, and a card that was stopped this way shows the reason and the same ways out (and "retry"), not "drop", "simpler" and "more", which would not help. The ways out are only those that work for your state, and the ones that give up least come first. A container, where the guard is the container (real work, then Enter where set-up asks where the agents run, and the container program and an image when it asks; set-up keeps what is named). Real work, where the agents run on this computer with your account's reach. One tool for both: you name the same tool for who builds and who reviews and say yes to one family, and you lose the second pair of eyes, because the model family that wrote the work then checks it. Last, and only if it is true: your own typed record that no command of this project can change or delete anything in a cloud account or on a server, and that a merge puts nothing live. If that is wrong, a tool whose guard has not been shown could do it and nothing here would stop it; the record is bound to the exact text of the files that look like a deploy, and it is void when any of them changes. A chat that runs set-up from an answers file reads the same choices to you as a question. On a practice project whose files can put it live, set-up's earlier stop for that and this one come in the same message, and each way printed clears both.

## If something goes wrong

- **The chat says it remembers an earlier set-up, or is inside the project.** Close it and open a new conversation in a new empty folder, as in step 1.
- **You lost the line for tomorrow.** Run `factory comeback` again in the project's folder, at your own terminal.
- **The chat asks you to type a line.** Some lines are yours to type at your own terminal. The chat gives you the exact line and waits.
- **The chat shows "Words and links to say yes to" when it opens a plan.** They are the words and links in the plan that look like names. Read them; the line `factory names --yes DIGEST` (DIGEST is the short code the chat gives you) is yours to type at your own terminal, and you type `yes` when the kit asks. [Your first hour](FIRST_HOUR.md) says more.

- **The look names a few files as what can put the project live, and "and some more that only mention one".** It reads workflows and build files first, then code, then documents, logs and data, and names the strongest three: files that run a deploying command. A file under `.factory/packs/` counts as the kit's own only while it is plain JSON data; a workflow that pipes such a file into a shell is not seen. A job on a timer is called harmless only when its files show it cannot write; otherwise it is named as one the kit could not show harmless.
- **Set-up says "This is not a GitHub address."** It asks whether `origin` is the address you mean for every address it finds, and says that for an address that is not GitHub's, because the kit works with pull requests and protections on GitHub only.
- **The look says "no hosted workflow comes along".** In a new home, an engineer adds what the new home needs; the old project's hosted workflows are not copied.
- **An agent is refused a cloud or cluster command** (`terraform apply`, `kubectl delete`, `helm install`): an agent may only read with those programs. [INFRA.md](INFRA.md#what-an-agent-may-run-of-the-cloud-and-cluster-programs) lists what it may run.
- **Set-up asks you to type "I understand this has not run for real"** before it goes on with real work: type it in your own words at your terminal; a yes from an answers file does not count.
- **An agent is refused `npm run provision` (or `db:migrate`, `format`, `clean`).** It runs by name the scripts the project's checks call, the steps of a workflow that runs on pull requests, the plain `lint`, `typecheck`, `format:check`, `test*` and `build` scripts (while they hold no release word), and the ones its task's plan names; for any other it runs the tool directly. The owner's engineer can list one more in `agent_scripts_ok` or strike one in `agent_scripts_no`, and `doctor` says how many an agent runs and which it does not.
- **An agent is refused a command such as `npm test`.** If that file only tests, the owner can list it in the settings (`deploy_files_ok`).
- **Set-up says "I could not read the project's files this time, so I do not know whether your answer still holds: run doctor".** Run `factory doctor`; then answer again at your own terminal.

## Next

- [Your first hour](FIRST_HOUR.md): one practice card, from nothing to landed.
- [Installing the skills](INSTALL.md): where the kit's skills go for each tool.
- [The front page](../README.md): what Kilburn is.
