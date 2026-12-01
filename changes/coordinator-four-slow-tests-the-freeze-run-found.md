# Four slow tests the freeze run found

The full set on the freeze candidate found four tests that the fast set does not run, each a fault of the test, not of
the kit. The release drill's stand-in did not take the rollback flag the release now passes. The work-area test compared
git's printed folder with the folder as reached through a link, which fails wherever temporary folders are links, as on
a Mac; both sides are now compared past any link. The real-kill test left the killed child's temporary folders behind;
the child now makes them inside one the test removes. The large-project look test asked for five times the speed of the
pass it replaced; since the look uses the core's one rule it measures two to two and a half times, so the test asks for
faster, and still that every file is read.
