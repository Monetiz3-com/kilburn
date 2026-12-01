The drawing of the status page (the body posted on the page issue and the page file) moved out of the core into
`scripts/reporting/`. What the page computes (every card, what waits for the owner, the owner load) stays in the core,
because the queue and the owner's records are checked against it; the drawing decides nothing. A test holds that no
deciding module imports the drawing. The page says and does what it did.
