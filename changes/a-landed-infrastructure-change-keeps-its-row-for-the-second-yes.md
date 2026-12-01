# A landed infrastructure change keeps its row for the second yes

### Fixed
- After an infrastructure change landed on the first yes alone, the page stopped offering the second yes while staging
  stayed blocked on it, so the owner had no row to press. The page now lists every infrastructure change whose apply
  still waits for a yes, landed or not, worded "This change has landed; its apply waits for your second yes", until the
  yes is recorded. The demo's infrastructure step gives the second yes after the change has landed, through the owner's
  own command, and fails when the row is missing.
