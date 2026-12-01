Where the checks run on the runner, the stopped page is now written before the runner looks for the page issue, so a
settings file on main that is cut short (not valid JSON) also gives "The factory is stopped" with the reason, falling
back on the local page issue as the machine's pass does.
