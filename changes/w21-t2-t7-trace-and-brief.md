A functional spec's requirements are traced to the code. `docs/plan/trace.json` gives each requirement the files it
touches, each with a line copied from the file, or the words "nothing exists for this yet" with what was searched
for. `factory plan check` refuses a file that is not on main, a line that is not in it, a line too short or too long
to prove anything or one that holds a key, and a task whose files lie outside its requirement's trace without a reason
(`outside_trace`) or a `creates` line. The owner's plan screen says how many requirements are traced and how many are
new, and that a copied line proves the file is real, not that it is the right one. `factory plan brief` prints, in one
bounded text, what the planner reads before cutting tasks: the requirements, the trace, the map's top level, the areas
the trace names, the notes and lessons for them and the team's own glossary, all read from main. The glossary
(`glossary.md` in a pack) is one `term: sentence` per line, at most 200 lines.
