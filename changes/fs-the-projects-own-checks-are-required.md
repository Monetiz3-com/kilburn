The names of a project's own required checks go in `project_required_checks`, and `protect` and the cut-over require
them as well as the kit's: the kit's list of checks it requires on main now holds them, so a check the project's
protection already had is not read as an old one and is not dropped. Set-up has two readers to pre-fill from
(`projectasks/projectchecks.py`): the check commands the project's package scripts, make targets and CI files name, and
the check names its main branch's protection already requires, read from GitHub, each with the sentence to ask or say.
