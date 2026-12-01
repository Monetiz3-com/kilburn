# Tests that need two spellings say why on a Mac

Seven tests write two file names that differ only by letter case, which a Mac's disk cannot hold, so they failed there
instead of testing anything. Where the temporary folder's disk keeps one of the two names, they now say so and are
skipped; everywhere else they run as before. The merge job's refusal of such a pair is unchanged.
