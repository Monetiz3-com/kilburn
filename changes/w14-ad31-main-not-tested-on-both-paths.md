"main was not tested" is now read from the account that tests main: the machine's, or the runner's where the checks run
on the runner. It matches the "not tested:" part of the mark and takes the rest as the reason, so a long first line cut
by GitHub at 140 characters is still said.
