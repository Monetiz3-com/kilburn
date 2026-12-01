### Fixed
- A roll back reads production before it runs the project's rollback command, and runs nothing when production no longer holds the released version. After such a refusal the owner is offered only hold, with the words for what can be done, and the refusal is recognised by reading production again, not by git's English words. A leading `./` no longer hides an overlap of two cards' paths.
