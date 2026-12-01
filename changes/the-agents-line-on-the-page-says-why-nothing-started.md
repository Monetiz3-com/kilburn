# The agents line on the page says why nothing started

When a runner's pass starts no agent, the agents line on the page now says why, in the words the owner already reads
elsewhere: the team is stopped, another runner holds the project, a model side waits on a usage limit, or one failure that
came up on several cards holds new builds. When any agent starts in the pass the line says nothing of a stop. The runner
keeps the reason in its own mark with the number of agents; nothing new is added to the page.

One reason is not on the page, since the page has nowhere to keep it: when the halts cannot be read at all (GitHub, or the
settings on main), the runner cannot write its mark either, and says it in its own lines.

Not built, on purpose: a signature for a reviewer's finding (it would be made from model text, and the loop is already
ended by `max_review_rounds`, counted for each side of the card and held by `test_flow`'s attempts tests), and a hold on a
project where no card reaches a new stage for some hours (no stage-change time is kept, and a hold on honest slow work is the
risk; a real run must show how long honest work stays in one stage first).
