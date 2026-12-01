# The "run ended" note is written first, and one docstring says what it does

The runner now writes the note that a run ended before its other notes, so a failure of a later note cannot leave a finished
run looking as if it died. The words of `open_prs` now say that only an answer that cannot be read is an error.
