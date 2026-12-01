### Changed
- The queue does not open a task whose paths overlap a live card's, and says which card it waits for. A task with no
  paths is refused with the rest of its wave file.
- With `owner_items_max` (five) items waiting for the owner the queue opens nothing more and the page says so.
- A dependency closed by hand is named as the reason its dependents wait, with a plain choice. After
  `hold_deadline_hours` a task held by a closed card is listed for the owner on the page again.
- The owner's own `hold` decision keeps a card from landing and out of the owner's list until `hold_deadline_hours`
  pass; after that the hold no longer applies and the card is a page item again.
- An owner who holds a card and then approves it lands it at once: a later approval replaces an earlier hold of the same
  version (a hold after an approval is still two answers, which a person decides).
