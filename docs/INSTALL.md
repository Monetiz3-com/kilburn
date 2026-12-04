# Install the flow skills into a model tool

> **Kilburn**: From functional spec to finished software, built and checked by two AI models.

This page gets each model tool Kilburn's skills for its step, and a short map of them. It is for anyone whose project is
already set up and who runs a model tool in it.

## Before you start

- Set-up is finished and its settings pull request is merged ([the quick start](QUICKSTART.md)). Set-up itself needs `gh`
  signed in and a repository on GitHub for this project.
- The model tools need not be installed yet: install writes the skill files whether or not a tool is there, and each tool
  reads them the next time it runs. Kilburn does not install the model tools themselves: get each from its maker's own
  site and sign in, as [the first hour](FIRST_HOUR.md)'s first step says.
- You are in your project's folder, and `$KIT` is the kit's folder.

In this page `factory COMMAND` is short for `python3 $KIT/scripts/factory.py COMMAND`, run in your project's folder;
`$KIT` is the folder the kit was cloned into.

## 1. Install into each tool

```bash
python3 $KIT/scripts/factory.py install --tool claude-code
python3 $KIT/scripts/factory.py install --tool codex
```

You should see `install claude-code: … written, … kept` and the same for `codex`. Before it writes outside the project it
says so first ("Install writes the skills into …, which is outside this project"). If you follow the first hour, the
planning chat runs this install for you after the merge (its Part 2 lists what the chat runs, for doing it by hand);
running it yourself comes to the same thing.

`factory install --tool NAME` copies the kit's flow skills into the folder a model tool reads them from, and writes a
short map (at most one hundred lines, between `<!-- factory-kit:begin -->` and `<!-- factory-kit:end -->`) into the tool's
instruction file. It changes nothing outside those markers, replaces only a skill file it wrote itself (and only an
edited one with `--force`), and never deletes a file. The map and the skills do not hold this computer's path of the
kit: they give one command line that reads it from `.factory/kit` (`K=$(cat .factory/kit); python3 "$K"/scripts/factory.py
COMMAND`, with a stop in words when the file is missing or empty), and install writes the path into that one file, which
git ignores from the moment it is written (in the project's own `.git/info/exclude`, so before set-up has written a
`.gitignore`), as it does the skills folder it writes inside the project. If a rule of the project's own `.gitignore`
un-ignores the file, install says so in one sentence and what to add; the kit's own scan before a post still refuses a
change that carries the path. On another clone the file is missing and the line says to run
`factory install --tool NAME` there. The agents the factory starts do not use the file: their work areas are separate
work trees, and the launch gives them `$FACTORY_KIT`. Run it after set-up, never before: on a project that already has its
own instruction file, nothing in that file is changed unless the project's recorded opening decision says so, whatever
settings file exists.

### What it writes, and where

| Tool | Skills folder (default) | Instruction file |
|---|---|---|
| `claude-code` | `.claude/skills/<name>/SKILL.md` in the project | `CLAUDE.md` |
| `codex` | `$CODEX_HOME/skills/<name>/SKILL.md`, which is `~/.codex/skills/<name>/` when `CODEX_HOME` is not set | `AGENTS.md` |

**In the project.** For Claude Code, the skills go into `.claude/skills/`, unless the project already has its own
instruction file (then see below), with a short map of them between the `factory-kit` markers in `CLAUDE.md`; for Codex,
the map goes into `AGENTS.md`. Install commits nothing, and set-up adds the kit's own skill folders by name
(`.claude/skills/factory-flow-*/`) to the project's `.gitignore`, so `git status` shows only `CLAUDE.md` and `AGENTS.md`,
which are yours to commit or not.

**Outside the project.** For Codex, install always writes the skills as eighteen folders named `factory-flow-...` into
`~/.codex/skills` in your home folder, which every project on this computer reads; other skills there are left alone. For
Claude Code it writes them into the shared `~/.claude/skills` only when the project already has its own instruction file.
Every folder Kilburn writes there is named `factory-flow-...`, which is how to find them: to take them out, delete the
folders whose names start with `factory-flow-` and the block between the `factory-kit` markers in the instruction file.

Set `install_targets` in `.factory/config.json` to change a row, for example `{"codex": {"skills_dir": ".codex/skills",
"instructions": "AGENTS.md"}}` for a project-level folder.

## 2. Check them

In the same folder:

```bash
python3 $KIT/scripts/factory.py doctor
```

You should see no skill reported missing or out of date for either tool. `factory doctor` says, for each tool installed,
which skills are missing or out of date, reports an older set of the kit's skills in any folder a tool reads, and names
skills another project put in the shared folder, and a skill of your own that has the name of one of the kit's, for
every tool. That check reads only `<folder>/<name>/SKILL.md` (a skill nested deeper is not looked at), and it calls a
skill of yours with another name a near match only when four long words of its description are also in a kit skill's, so a
skill reworded enough passes. A skill is the kit's own current copy only when its whole text equals what this kit writes for it now: the stamp on its last line marks what the kit wrote and is not proof of where a file came from. Any other text under a stamp that still matches it is reported as out of date and `factory install --tool NAME` replaces it with the kit's text; a stamp that does not match its text is an edited copy, reported, and `factory install --tool NAME --force` replaces it. If one is missing or out of date, run step 1 again.

## If something goes wrong

- **"Set-up has not been run in this folder."** Run set-up first. The refusal names `--before-set-up`, which installs
  anyway, and that writes into a folder shared by every project (your home folder), so add it only if you mean it.
- **A skill is refused.** That skill lacks a `name` or a `description` in its front matter. A file install left alone is
  named with the reason.
- **A project check was already failing before install began.** Install names it and prints its counts only after the
  checks pass.
- **A tool does not find the skills.** The folder and file names above were checked on 25 November 2026 against the second
  tool's public source (a skill is a folder holding a `SKILL.md` with a `name` and a `description` in its front matter,
  and the folder in your home folder is `$CODEX_HOME/skills/<name>/`, or `~/.codex/skills/<name>/` when `CODEX_HOME` is unset; the
  agent gets `CODEX_HOME` as set, so it looks where install put them). A project-level `.codex/skills` folder, the name
  of the second tool's instruction file as used here, and the first tool's folder and file names as used here are not
  confirmed: they come from reading its documentation. The item "Where each tool keeps its skills" in
  [REAL-RUN.md](REAL-RUN.md) says what to look at and what you would see if one is wrong. If one is wrong, set
  `install_targets` and nothing else changes.

## Next

- [The first hour](FIRST_HOUR.md) walks a practice project from set-up to a first landed change.
- [COMMANDS.md](COMMANDS.md) lists every `factory` command, `install` and `doctor` included.
