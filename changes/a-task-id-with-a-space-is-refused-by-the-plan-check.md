`factory plan check` now refuses a task id with a space in it. The card the queue opens carries the id on a line that
is read back as one word, so such an id used to open a new card on every pass.
