# The page says what a runner rebuilt on a computer that kept nothing

When a runner starts on a computer that has none of what it kept for the project, where a runner had run before, the page
says so for a day: that the halts, the runner id and the working copies were rebuilt from GitHub, and that nothing else
changed. The detection is in the runner's own start (the core); the sentence is in `scripts/circling/`.

Not built, on purpose: `factory drill` only lists what this computer keeps; it does not clone the project and run a pass to
rehearse the loss. The walk test with the local folder deleted before each pass is the proof.
