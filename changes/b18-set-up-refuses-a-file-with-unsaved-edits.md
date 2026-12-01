Set-up no longer builds the settings pull request from a file you have edited and not saved to git: if a file it has
to add lines to (`.gitignore`, the README) holds unsaved changes, it says so in plain words before it writes
anything, and asks you to save them with git or set them aside first. Before, those lines went to GitHub as if
set-up had written them.
