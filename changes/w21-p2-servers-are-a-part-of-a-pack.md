A pack change that adds a server lands only with its proof

The `servers` part of a pack now has its owner: the pack check says what is wrong with a recipe in plain words, the
owner is shown each start, ready and stop command in full, and a pack change that adds or changes a server lands only
when that server starts, is ready and stops once on the proposed head. A server that does not start is refused with its
name, its exit and its last lines.
