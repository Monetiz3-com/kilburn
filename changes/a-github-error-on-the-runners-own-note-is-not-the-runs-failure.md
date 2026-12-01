# A GitHub error on the runner's own note is not the run's failure

When the runner could not post one of its own notes about a run that worked (the run's result, or that it ended), the run was
counted as failed and the card parked as if a setting were wrong. Those notes are now kept apart from the run: an error
on them leaves the run as it was. A run whose end line is missing is also no longer given back a second time when its
attempt has already been given back.
