### Changed
- After builder 11's walk of the pages on main as a stranger, in `README.md` and `docs/FAQ.md`:
  - The FAQ no longer says there is no help for a very large codebase: the code map and `factory map find` and
    `factory map show` are built; a model-written description and search by meaning are planned.
  - The status page names each choice in words, with buttons where the page has an address for them, or else the one
    command to copy on the computer that runs the factory.
  - "What it needs" lists what set-up needs, as the first hour does: the two tools on subscriptions, two agent
    accounts with their own e-mail addresses and tokens, a GitHub organisation you administer, and the computer.
  - The demo takes a few minutes and may print nothing for a minute near its end; every `factory ...` command means
    `python3 scripts/factory.py ...`, run from the kit's folder.
  - The relay, the guard and the approval folder are explained at first use.
  - "Do you need Docker?" gets one answer per way of running: no for practice, no for real work on this computer, yes
    for real work in a container, its default.
  - The go-ahead rounds point to the ledger's section that lists them and the two-rounds rule.
- `README.md`: `factory ...` means `python3 $KIT/scripts/factory.py ...`, run in your project's folder, with `KIT` the folder the kit was cloned into, as the guides use it.
