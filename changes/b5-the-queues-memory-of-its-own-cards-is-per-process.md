# The queue's memory of the cards it just opened covers one process, not two

The queue counts the cards its own process opened in the last ten minutes, so a listing that is behind cannot make it open
a task twice. That protects the machine's loop (it runs the queue after each landing with the same connection to GitHub). It
does not cross processes: `factory queue` typed by hand is its own process, so a manual run and the machine's queue pass a few
seconds apart, with the issues listing still behind, could still make a second card for a task. It needs a landing within
seconds of a manual run. Closing it would take a durable read by the card's marker (a search on its `Wave task:` line, or a
record kept in `.factory`); it is not built.
