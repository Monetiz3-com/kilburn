### Added
- The end of the ladder. When a side runs out of attempts, the same job now runs once with the other model family
  (`other_family` in the config names which `models` entry that is) before the card parks. That run is one attempt on
  top of the limit. If it also fails, the card parks with one comment that puts three choices in plain words, each with
  its consequence: drop it for now, accept a simpler version, or allow more effort.
- `factory release-card ISSUE --choice drop|simpler|more` records the choice. `more` adds three attempts, once per
  card; `drop` closes the card as dropped and lists the cards that depended on it; `simpler` sends it back to the spec
  stage with a note. A card whose manifest `depends` on a parked or dropped card waits and uses no attempts.
