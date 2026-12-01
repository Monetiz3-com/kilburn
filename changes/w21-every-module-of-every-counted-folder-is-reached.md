### Changed
- The reach test (`tests/test_audit_a3.py`) now covers every folder the ceilings count, once: the folders come from the
  same list as the ceilings, an import counts from any counted folder or from `factory.py`, in any form (`from F import
  M`, `from F.M import x`, `import F.M`, relative) and under any alias, and a module is reached only if the command
  line can get to it by following imports, so two modules that only name each other are found too. A module planted in
  each folder in turn, and a pair that only names each other, fail it.
