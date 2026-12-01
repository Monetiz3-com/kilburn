Install no longer writes this computer's path of the kit into files a project tracks. The map in the instruction files
and every installed skill now give one command line that reads the path from `.factory/kit` and stops in words ("run
factory install --tool NAME in this folder first") when the file is missing or empty. Install writes the path into that
one file, which git ignores from the moment it is written (the project's own `.git/info/exclude`, before set-up has
written a `.gitignore`), together with the skills folder it writes inside the project; if a rule of the project's own
`.gitignore` un-ignores the file, install says so in one sentence. A pull request that carries the map is no longer
refused by the kit's own scan for a path and a private word. The agents the factory starts are given `$FACTORY_KIT`, not
the file. `factory fresh uninstall` lists the file.
