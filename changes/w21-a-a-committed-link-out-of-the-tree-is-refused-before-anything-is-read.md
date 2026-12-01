# A committed link out of the tree is refused before anything is read

A change can commit a symbolic link (git mode 120000) whose target is a host file, and every later read of that path
would follow it. The merge job now reads the links the change adds or changes from git's own objects, right after it
makes the tree and before any command runs or any file is read: a target that is absolute or climbs out of the link's
folder refuses the change, naming the path of the link and never the target's text. A link that stays inside the tree
lands as it did.
