Practice mode's standing line is now pinned by what it means, in doctor and on the page: it says an agent is not stopped
from reading a sign-in on the machine or approving its own work, and that practice mode is for a practice repository
only. A softer rewording now fails a test. The command guard also refuses a `~user` pattern naming another user's
sign-in, and the secrets file named by a pattern (`.e*`, `.en?`, `.[e]nv`) or by split quotes (`.e""nv`).
