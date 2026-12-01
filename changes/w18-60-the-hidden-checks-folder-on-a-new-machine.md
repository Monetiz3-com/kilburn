# The hidden checks folder exists on a new checks machine

A named hidden checks folder that is missing still stops every behaviour or fix grade (a deleted folder must never read
as a pass), and that stop was invisible: a machine on which no one had run `hidden sync` never graded a build and the
owner saw only "not run". Now the cloud template makes the folder, empty and closed to other users, each time the machine
starts; `factory hidden init` makes it by hand on a machine made another way; `doctor` says in one line whether the
folder is there and how many checks it holds; and the page says once, in plain words and with the one command, what to do
(it never prints the folder's path, which the page withholds).
