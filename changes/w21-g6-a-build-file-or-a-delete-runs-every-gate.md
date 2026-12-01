A change that deletes or renames a file, or that touches a file that builds, installs, configures or tests the project
(a manifest, a lock file, a build or test configuration, the kit's own settings), now runs every gate whatever the code
map says, as it does where the map cannot tell or a file is in no gate's folders.
