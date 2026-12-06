# Design and failing tests for rerunning the tests in a fresh copy

- A design for the partial step on trusting the project's own test programs: Kilburn reruns the tests in a fresh copy
  with the project's own test settings left out where the runner allows, and believes only a report file it reads
  itself; the judge command's report is compared with that rerun; the plan the owner approves is read by a show command
  that runs from main as merged, and an empty plan for a change that edits infrastructure files is refused.
- Three tests that fail today for the reason they name (each marked as an expected failure) and three controls that pass.
- Nothing changes in what the kit does yet. What stays open is written in the design for the known-issues page.
