# W22 infrastructure: the plan, and the owner's approval of that exact plan

The checks machine plans each pull request of the factory that changes the project's infrastructure files, once for each
head and with read-only credentials, and says on the pull request what the plan does in plain words. The page shows
those words with one approval for that exact plan. When the plan changes, the old approval is not used, the page says
the plan changed since you looked, and offers the new plan. An approval only records that the owner accepted that plan;
nothing is applied by it.
