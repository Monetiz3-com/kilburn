`factory install` now puts every file it writes (each skill and the map in the instruction file) through the project's
formatter, as every other file the kit writes into a project already does, so the project's own checks do not turn red on
it. A skill is formatted first and stamped after, so it is still current on the next run and doctor does not call it
edited or out of date.
