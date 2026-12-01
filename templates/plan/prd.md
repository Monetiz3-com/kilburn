# Master PRD

## Requirements

One line per requirement, between the two markers (the factory reads nothing outside them). The id is stable: retire a
requirement by writing `(retired)` after its id, never delete it.

<!-- factory-requirements:begin -->
- R-1: <describe what the user gets, in a sentence a test can decide>
<!-- factory-requirements:end -->

## Architecture

<describe the parts, the data and where it runs, in a few lines>

## Outside services

<name each outside service the product depends on and what it is for; write None. when there are none>

## Monthly cost

<what the owner pays each month to run the product, one line each; write None. when there is none>

## Needed from you

<each thing only the owner can do, and by when: `- what: by <date>`; write None. when there is none>

## Later

Requirements no task serves yet, each with the reason it waits: `- R-2: <why it waits>`. Write None. when there are none.

## Open questions
- TBD: <name each open question; write None. when there are none>
