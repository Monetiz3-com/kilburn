### Added
- `cloud/approve_handler.py`: the approval function the owner's button calls. One standard-library file with one
  entry, `handle(event, store, page)`: it takes the identity the sign-in gateway verified (and refuses a request with
  none), and writes one approval record only for an identity on its allowed list, an item that `page.json` lists as
  waiting at exactly that version, and a value the item offers. It answers in one plain sentence, writes a second press
  once, and holds no GitHub credential. Not run in a real account: the cloud binding (`handle_http`, the identity
  header name and the allowed list) is a thin wrapper with named settings to check on first use.
