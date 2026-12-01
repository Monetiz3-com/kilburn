### Fixed
- A link in a published document to a heading that does not exist now fails a test
  (`test_every_link_to_a_heading_finds_that_heading`): the link test checked only that the file existed, so
  `docs/FAQ.md`'s link to a README heading that is gone passed. That link now points to "The steps".
