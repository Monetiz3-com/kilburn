# A pass that ends frees its claim, and a lost local state is named

A single pass of the runner now frees its claim on the project when it ends, so deleting a clone's local state
between two clean passes no longer locks the project against itself. The loop still keeps its claim between passes.
When a runner that was really running dies and its local state is lost, the refusal says so: it may be another
runner or this one before its local state was lost, and `factory takeover` frees the project at once.
