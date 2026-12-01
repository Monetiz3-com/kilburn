# The tests pass on a Mac with the newest git

A run on a Mac with the newest git found tests that held the older git's habits: the newer one makes the origin's own
HEAD on a fetch (a test that removed the origin's branches then removed the branch it named), names a new repository's
first branch "main" (an origin meant to show no branch still showed its HEAD), and writes nothing to the shared folder
on `git bisect start`. Six tests of what doctor and the page say about sign-ins now say they are not on a Mac, where a
sign-in kept in the Keychain has words of its own, and a socket test accepts the Mac's way of saying a closed
connection. Found and fixed on that Mac.
