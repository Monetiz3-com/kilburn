A spec manifest that left out "wave_task" landed, and a later change of the requirement it served then passed plan check
unseen. The merge job now refuses the spec of a card the queue opened for a wave task unless its task.json names that task.
