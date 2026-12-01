### Fixed
- The tests that stop the runner and look for a surviving agent counted a process that had ended and only waited for the
  computer's first process to collect it as a survivor, so their verdict depended on how soon that happened. They now
  look for a process that is running.
