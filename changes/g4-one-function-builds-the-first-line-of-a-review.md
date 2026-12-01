The first line of a review (`Factory check: <role>` or `Factory review: <role>`, then ` family=<family>` when the run is
launched on a family) is built by one function, `review_first_line`, and the prompt of every reviewing role, the guard that
holds the agent to it and the relay that writes it all take it from there. Before, the prompts and the flow skills
dictated the line without the family while the guard required it, so a model that did as it was told was refused on the
first card and the team halted; only the stand-ins, which added the family themselves, got through. The prompt is built
with the family of the run that is launched (the other family's, at the end of the ladder), the flow skills no longer
dictate a line of their own, and the walks' stand-ins post the line the prompt gives, as it gives it.
