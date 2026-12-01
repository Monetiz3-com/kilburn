# Audit fixes: set-up asks for the owner's key and a free label, the as-is file marks evidence, loop tests have limits

- Set-up on the machine path asks for the owner's public key, writes it as `approval_public_key`, and refuses to finish
  without a file that exists outside the repository.
- Set-up picks another card label (and creates that one) when open issues already carry the factory's label, and says so.
- The as-is file (`adopt`) lists each check with its evidence class (real, scripted, pinned-open, none), and names the
  first wave: the factory's own open pull requests, smallest first.
- Every test that runs a loop to its own end has a pass limit and fails with a message; one test lists the loop tests.
- New tests through the real entries: a risky manifest on main starts the risky builder's model through the runner; the
  measured gate limit from `adopt` through a machine pass; a record that landed a version cannot land it again.
