With `accept_scope: affected` (or several gates) everything now runs on main's tip on a schedule: the checks machine's
own pass runs every landed acceptance command (`full_run_hours`, default 24, and again when main moved after a
failure, and before a release) and posts `factory/full` on that commit; a release is not offered or promoted until the
full run passed on its exact commit. A failing full run is among the page's first items and names the landed change
most likely to have broken it; the page says in one sentence which scope is in force and when the last full run
passed, and doctor says the same of the scope.
