# A listing behind the pull request an agent just opened no longer strands its card

On a project being adopted the factory acts only on a pull request the runner recorded opening, and it records it by
reading the card's branches right after the agent's run. GitHub's listing can be behind a pull request made a moment
before; the runner then recorded nothing, the pull request was taken for a stranger's, and the card waited for good
("task/1 was opened by someone else"). After the run the runner now reads the listing again (twice, two seconds apart)
until the new pull request shows, on an adopted project only. A test makes the listing lag and follows the card to its checks.
