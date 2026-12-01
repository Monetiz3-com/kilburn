Four cards of one runner that ask for the project's claim together no longer read it into each other's way.

### Fixed
- The claim is read into one local ref (deleted, fetched, looked at). A second card's delete between another card's
  fetch and look showed "no claim", and the card was told "I could not claim this project on GitHub" and lost its turn,
  under load. The three steps are now one read, taken in turn.
