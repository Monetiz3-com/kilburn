# What a new developer meets: the commands the pages and skills name

- There is no program called `factory`; the command is `python3 $KIT/scripts/factory.py COMMAND`. Every
  reader-facing page that writes `factory COMMAND` now gives the full form or says once, before its first use, that
  `factory` is short for it (nineteen pages did not), and a test holds that for every such page.
- Each skill that writes a `factory` command says the same, and so does the short map that `install` writes into the
  instruction file. That map also names the folder where the skills are (`.claude/skills`, `~/.codex/skills`), not
  only its last word `skills`, which is no folder of the project.
- The first lines of `scripts/factory.py` kept a list of commands by hand and it had gone stale (seventeen were
  missing). They now send the reader to `--help`, which is the program's own table, and to docs/COMMANDS.md; the core
  gives forty lines back. A test checks every `factory COMMAND` that the scripts name in their own words against the
  table (`factory halt` was named before it existed).
- The set-up skill and the plan-intake skill list every command the guard keeps from an agent (eleven, and `model`
  and `pace` with a word), and a test holds the lists to the guard's own table, so the two cannot drift apart again.
- The set-up skill says what the first hour promises: after the owner merges the settings pull request, pull `main`,
  set the branch protection (`protect --apply`), then install the skills. The quick start and the README name the
  `protect --apply` step too.
- A skill may now be 62 lines, not 60: one line says what `factory` is, one lists the owner's commands.
