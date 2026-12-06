### Added
- `factory publish-check --public ADDRESS` allows a private name inside the public copy's whole address or raw file
  base, and only there: the account the public copy is under may be one of the owner's private names, and the filled
  address could otherwise never pass. The same name anywhere else, or in a longer address, is still refused, and
  anything that is not a GitHub address is refused as the value. The publishing guide's check step passes the two
  addresses from the fill step.
