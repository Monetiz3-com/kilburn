### Added
- `factory summary`: the owner's one short message a day, at most twenty plain lines: what landed since the last one,
  how many items wait for the owner with the page address (`page_address` in the config), and what is stuck and why.
  Titles only, cleaned as the status page cleans them and also withheld when they hold a secret. It is sent once a day
  through `summary_cmd` (a command from config that reads the text on its input), and only when something landed,
  something waits, or what is stuck changed; a day with nothing new and nothing waiting sends nothing, and a failing
  command is an error that is tried again. The machine pass calls it after refreshing the page when `summary_cmd` is
  set.
