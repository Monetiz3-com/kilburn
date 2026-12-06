# Roadmap

This is a plan, as of 30 November 2026, for the versions of Kilburn after 0.9.2 (beta): what each version is for, which known issues it is planned to close, and what 1.0 needs. The maintainers keep it, and its status is planned. A version here is a target, not a promise, and no date is given: a version is released when its checks pass.

For the owner and the engineer who want to know when a known issue will be fixed: each row of [KNOWN-ISSUES.md](KNOWN-ISSUES.md) names one of the versions below, and each version lists its rows. The line-by-line plan is [the build plan](program/BUILD-PLAN-0.10.0.md).

## 0.9.0: made, not published

0.9.0 was made and reviewed but never published. 0.9.1 replaced it, and 0.9.2 replaced 0.9.1 as the first public version.

## 0.9.x: patch releases

Fixes from further simulated first days on large projects shaped like real ones, from the reports of testers, and from the first validations on real projects. Test runs on macOS join the regular checks. Planned to close: KI-3, KI-4, KI-5, KI-8, KI-9, KI-16, KI-17, KI-18, KI-19, KI-22, KI-23, KI-26, KI-21, KI-27, KI-28, KI-31, KI-37, KI-38, KI-42, KI-43, KI-45, KI-82. The interim step for the two issues about a forged pass (refuse a judge command in a path a change can edit, and read the runner's result from a file the judge cannot write) is planned here too.

## 0.9.1 (beta): made, then replaced by 0.9.2

0.9.1 is a small patch, published for a day and then withdrawn when its checks did not pass on GitHub's own machines: the tests pass on a Mac with the newest git, the words about the Keychain are right, and the public copy has no red test. It closes none of the known issues below.

A beta here means the release is complete for what it set out to do: every step of the pipeline has code and tests, and the testing goes on. What is not yet proven is on [the known issues](KNOWN-ISSUES.md), above all that no real project has run on it for long and that the guard is tested against stand-ins of the AI tools, not yet against everything each real tool does. The advice is to start on a practice project.

## 0.9.2 (beta): the first public version

0.9.2 is a small patch that becomes the first public version: the kit's own fast set passes on GitHub's hosted runners (Linux on Python 3.9 to 3.13, and macOS), where 0.9.1 had only been tested on the maintainers' computers. It also makes the runner say each line as it happens when its output goes to a chat or a log, and makes the page faster on a large project. It closes none of the known issues below.

## 0.9.3: the first patch of the known issues, and the goal checked independently

Fixes of what the fourth walk of the first day left: lines of the status page and of the status command, a few set-up and cut-over lists, and one version line. Planned to close: KI-50, KI-51, KI-53, KI-54, KI-56, KI-57, KI-58, KI-59, KI-60, KI-61, KI-62, KI-63, KI-64, KI-65, KI-66, KI-67, KI-68, KI-69, KI-70, KI-71, KI-72, KI-73, KI-74, KI-75, KI-76, KI-77, KI-78, KI-79, KI-81.

An independent final check, on the delivered version, of the goal the plan states: built in 0.9.3 for a wave whose file names a `goal_check`, run by the checks machine's own pass and shown beside the closing and beside the measure's verdict. A wave that names none is still not checked, which is what [KI-75](KNOWN-ISSUES.md) says.

## 0.9.4: what 0.9.3 left

One read-only line of the doctor for the cards that were marked done by a hand merge into another branch before 0.9.3; narrowing what the planning chat's terminal holds; finding the owner's home folder on Windows before agents run there; and sharing the lists a pass has already read from GitHub. Also planned for this version: the count of failed candidates of a goal takes in a card stopped at the limit of review verdicts, once that limit is in, and `protect --apply` checks that GitHub offers protection before it proposes the owners file. Also planned: notes on what the code means, kept beside the code map: a short note for each area and file, written by a model from the code itself, every name it cites checked against the map, marked as model-written and never taken as instructions, re-written only for the files a commit changed, and a running count of how much of the code has a current note (lines with a note, lines left, by area) on the status page; the spec writer gets the notes for its task's paths, so a technical spec written from a functional spec starts from what the code does, not only from its names. Whether the notes make specs better is measured, not assumed: the same tasks with and without them, counting specs sent back, review rounds and re-cuts. The design, with the research it follows, is [DESIGN-0.9.4-code-notes](program/DESIGN-0.9.4-code-notes.md). Also planned: the analysis leaves the files hidden from agents out of what it reads and gives. Also planned: set-up says when the project's folder belongs to another login on the same computer. Planned to close: KI-80, KI-83, KI-84, KI-85, KI-86, KI-87, KI-88, KI-89.

## 0.10.0: the next landing

Real work with two accounts through a GitHub App, so that the agents do not act under the owner's own sign-in. Partial work areas for very large repositories. The plan check reading other languages. The cost line on a GitHub-review approval. The guard's stated limits narrowed, each by the change its line in the build plan names. Planned to close: KI-2, KI-6, KI-7, KI-11, KI-20, KI-24, KI-25, KI-29, KI-32, KI-34, KI-35, KI-36, KI-40. A check that a project's own instruction files let the factory write.

## 1.0: the criteria, not a date

1.0 is released when all of these are true:

- End-to-end runs on real projects, with the real AI tools and real GitHub, have finished clean.
- The checks pass on Linux and on macOS.
- No known issue of severity **High** is open, other than the limits that are by design, each stated with its workaround.
- Two independent review rounds in a row have found nothing serious.

The limits that stay stated at 1.0, after their review against the real runs: KI-1, KI-10, KI-12, KI-13, KI-14, KI-15, KI-30, KI-33, KI-39, KI-41, KI-44.
