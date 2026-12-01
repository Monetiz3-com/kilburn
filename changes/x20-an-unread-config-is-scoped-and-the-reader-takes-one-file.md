A tsconfig the map cannot read now makes names unknown only under its own folder, not across the whole project, and what
the config itself says (its paths) is still followed when only its `extends` could not be. The tsconfig reader now
takes the text of one file and returns what it says; following `extends` and matching an alias against the project's
files is done by the map.
