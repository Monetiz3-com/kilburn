### Added
- The built-in secret scan catches four more common shapes: a Google cloud API key, a password (or secret, key or
  token) held in a quoted JSON field or assignment, a signed web token, and a plain `api_key = "..."` line. Values read
  from elsewhere, empty or placeholder values, names in capitals and short values are not caught.
- `doctor` says which scanner is in use, and on the machine that lands work it recommends installing a stronger
  outside scanner when only the built-in patterns are there.
- A passphrase or a long client secret under the password, secret or client-secret names is caught with no digit in it
  when it is twelve characters or more; a key or token still needs a digit.

### Changed
- A card's title on the page is held to the built-in secret patterns too, not only to names and paths.

### Tests
- `tests/test_attacks_secrets.py` holds H10's attacks: each shape in a file, a diff and a card title, and seven near
  misses that pass.
