The analysis is off by default and bounded when on. Three settings, read from main only: `analysis` (`off` or `on`),
`analysis_runs_per_day` (the checker's runs counted with the writer's: the run past the limit is not started) and
`analysis_paragraphs_per_landing` (what one refresh rewrites; the rest wait and show as stale). A refresh takes the areas
most imported first and only those with no description or a stale one; what waits is kept, and `factory analysis status`
says how many areas wait and whether the day's runs are used. Tested on three hundred areas with a cap of forty. The core
holds the settings' rows only.
