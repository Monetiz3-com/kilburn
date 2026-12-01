# A pass inside the loop's hold keeps the claim

A test now holds the rule that a single pass run inside the runner loop does not free the project's claim, so a second
runner started while the first one sleeps between passes is refused.
