### Changed
- The pack-checks move, as its reviewer asked: the core's pack module no longer gives two helpers a second name. For
  the parts whose checks are in the core, `teampack.reader.owner_of` takes the commands from the module beside the
  reader that lists them (an owner that lists its own is still used).
- `CONVENTION_LINES`, the limit that only the conventions check refuses by, moves into the core beside that check.

### Removed
- `teampack.closed.pack_commands`: nothing reached it since the closed part's check moved, and it returned nothing.
