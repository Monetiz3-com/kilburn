# An amendment to the W23 design: testing whether a design is reusable on another case

> **Kilburn**: From functional spec to finished software.

This is a record of 2 December 2026, a proposed amendment for the owner of the W23 design. Its status is proposed. The design pages themselves are not changed here: each has one owner, who decides whether to take this in. It answers the outside audit's item A1, which cites the design's lines on the spike (R6) and on the decision (R7).

Testing reuse on a second case is added to the research design. It is built when that research step is built; for 0.9.2 it is this amendment plus one test case.

## What the amendment asks

The audit's item, as it was given: "A1. Test whether a design is reusable on another case. Extend W23-R6 with one field for the assumption that determines task decomposition. Where reuse is the claim, preselect a second case, record code or mapping changes it required, and have the independent reader try a contrary case. Feed the result into W23-R7's existing decision record. Acceptance: one fixture favors the shared method, another favors the conventional method once setup and marginal work are counted, and a routine task can skip the experiment. Deliver with W23 research, without creating a new dispatcher."

In six parts. For the first and third parts, [the earlier amendment](AMENDMENT-W23-R6-R7.md) already stands; this record adds the second part, the rule in the fourth for a record that names no second case, the fifth and the sixth.

1. **One new field on R6.** The spike card gains one field naming the assumption that determines how the task is decomposed: how the work was cut, and what that cut takes for granted.
2. **A second case, chosen before the result is seen.** Where reuse is the claim, the card names a second case in advance, and records the code or mapping changes that case required. A reuse claim must be shown on a second, independent case before it counts. The second case is one that was not used to choose the piece (added here: these two sentences are not the audit's).
3. **A contrary case for the reader.** The independent reader tries a contrary case, one where the shared piece would not fit.
4. **The result goes to R7.** What the spike found is fed into R7's existing decision record, under its evidence line. A research record that claims reuse and names no second case does not count the reuse: the decision stands without it, and the plan does not rest on it (added here: this sentence is not the audit's).
5. **Acceptance.** Two fixtures: one favours the shared method and another favours the conventional method, once setup and marginal work are counted. A routine task may skip the experiment.
6. **No new dispatcher.** It is delivered with the W23 research step, and creates no new dispatcher.

## Why

A reuse claim made from one case is a belief. The first case was chosen because the piece fits it, so it cannot test the piece. The planning and spec skills already ask for a second use and a boundary case of any plan that rests on reuse; this amendment asks the same of the research that is meant to inform the plan. [The earlier amendment on the spike's decomposition assumption](AMENDMENT-W23-R6-R7.md) asks for the field and the contrary case; this one adds the second case chosen in advance, the two fixtures and the way to skip it.

## What is held now

One test pins the sentence above and each of the six parts, so that a later edit of this record that drops one is refused. Nothing in the code reads the research record yet, because the research step is not built.
