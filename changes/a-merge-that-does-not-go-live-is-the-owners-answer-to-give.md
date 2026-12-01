The answer to "does a merge to the main branch build or go live by itself?" is now a setting with three values (yes,
no, or not sure, which counts as yes) and a second setting that records who gave it: the owner typing it, an answers file,
or the look that found no signs of a deploy. A settings file that says no with an answers file behind it is refused in
one line by every command that reads the settings, so a deploy question cannot be waved through by a file. A folder that
is not a git repository is now named for what it holds: empty (a new project), only notes or pages, or the files of an
existing project, for which nothing is written until git is started; and a clone of the project says that it is one.
