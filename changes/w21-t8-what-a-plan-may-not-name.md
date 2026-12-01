The plan check holds each task to the code more closely. A task that names far more lines of code than it says it
changes (more than `task_size_ratio` times its size, and over 2,000 lines) is refused, naming the largest path. A task
that names more areas than `task_areas_max` (3 by default) is refused with the areas counted. A requirement whose trace
touches an area that no task serving it names is refused, unless the trace says why in `unserved`. A team may close
paths to tasks with a `closed.json` in a pack (a module it froze, an old module kept beside its replacement); the plan
check refuses a task that names one, with the team's reason. Naming generated, data or lock files is not done yet.
