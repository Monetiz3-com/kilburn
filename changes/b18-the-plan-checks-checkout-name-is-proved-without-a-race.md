The plan check's checkout names (one of its own for each pass, never a fixed one) are held by a test that does not
depend on timing: two checks of one project are made to run at once, and git's records must show two checkouts named
for their passes. The test with six processes stays as a smoke test.
