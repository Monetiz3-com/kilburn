### Fixed
- A roll back pushes the earlier version with a lease on the version the release put on production; if someone else moved production in between, it moves nothing and puts the choice to the owner instead of dropping their change.
