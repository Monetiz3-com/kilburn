A new package, `scripts/analysis/`, holds the analysis of a project's code that a model will write: one record per area
under `.factory/state/analysis/` (never landed, rebuildable), each paragraph tied to the files it lists by git's own
content ids. `factory analysis status` counts it against the map's areas with no model: areas described, paragraphs fresh
and stale. A paragraph is stale when a file it lists changed; a file renamed with its content kept stays fresh; a half
written record is not counted. This change holds the store and the command only: nothing writes a record yet, and
nothing that decides reads the analysis.
