### Added
- `factory page --out DIR` writes `page.json` and one `index.html` that needs nothing from the network. In this order:
  waiting for you, in progress, waiting (each with its reason), landed, last release. An item is under "waiting for
  you" only when its exact version is known (the head a card waits on, or the state of a parked card), and `page.json`
  carries them as `waiting: [{item, version, values, title, sentence}]` for the approval function and the reader. Each
  button posts the item, version and value to `approve_url` (an https address in the config); without one the page says
  where to approve. Text that came from a card is cleaned as the issue page cleans it and then escaped, so it shows as
  text. The same facts give the same bytes, and a file is rewritten only when its bytes change.
