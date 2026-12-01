### Added
- A new project starts green: set-up asks the language (Python or TypeScript) and writes a starter, one source file and
  one passing test, with the command that runs it (`templates/starter/`). It never overwrites a file of the project.
- Set-up proves the gate before the first card (`gates.prove_gate`): the test command must pass on the project as it
  is, and must fail when set-up breaks the code on purpose in a scratch copy. If either is not so, set-up says which
  in plain words and stops. The project is not changed by the proof.

### Changed
- In runner mode the gate tests main alone once per main version (as the checks machine does). A red main is posted as
  "not run: main red" on the card's test check, never as a failure, so it uses no attempt; the check is looked at again
  when main moves.
- The proof works for a project whose tests need installed packages: the dependency folders (`node_modules`, `.venv`,
  `venv`) are linked into the scratch copies, never copied and never broken.
- A main that stays red is not silent: the page's first roadblock reads "main is failing its own tests since <time>",
  in runner mode as in machine mode.
- The TypeScript starter has not been run here (there is no node in this container); only its files and command are
  tested. The Python starter's gate is proved for real.
- The page's "main is failing" item counts only a status posted by the runner's or the machine's account.
