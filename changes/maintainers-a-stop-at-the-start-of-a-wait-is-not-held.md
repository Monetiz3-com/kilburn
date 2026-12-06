### Fixed
- A stop signal (Ctrl-C, a stop from the system) or an error that came in the instant before the kit began to wait for
  a project command or for an agent's turn was held until that command or turn ended by itself, so a stop could wait
  as long as the command ran. Seen once on a hosted runner as a check that hung, and made certain by delaying the
  system's wait. A wait with no time limit now looks at the command at most every twentieth of a second, between
  pauses a signal cuts short, so a signal is acted on at once. A test holds that neither wait blocks.
