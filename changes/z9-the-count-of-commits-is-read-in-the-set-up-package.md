The one count of a repository's commits over every ref (a shallow clone counting as having history) is now read in the
set-up package and no longer in the core; `init` and the practice default both call it. What they say and decide is
unchanged.
