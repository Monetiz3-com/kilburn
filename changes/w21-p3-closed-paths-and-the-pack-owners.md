A pack may now close paths: a `closed.json` in a pack names files or folders the team has frozen, each with a reason in
plain words. A task's change that touches a closed path is refused by the merge job with that reason; the list is read
from main, never from the change, and a pack change is not held by it. The pack reader's part list names the part
`closed` and reads `closed.json` as it reads the glossary.
