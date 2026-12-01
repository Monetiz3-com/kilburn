### Changed
- README and `docs/QUICKSTART.md` describe the demo's third walk (a mature project with a JVM build, two gates, a traced
  functional specification, a design part held to the map, the stub rule and a team pack with a server).
- `docs/FIRST_HOUR.md` says doctor's test request costs a few words of the subscription and gives one of three answers.
- `docs/REAL-RUN.md` stops promising what tests now show: doctor's answers (items 1 and 41), the vitest and jest
  profiles (item 6), the case rules on a Mac (item 35), the page's word for a card closed by hand (item 43); item 48
  adds a build under `project/` with no root build file, and item 49 is a gate over a very large repository against its
  time limit. The README's summary names the new count.
- `THREAT_MODEL.md`: a gate's server runs on the checks machine outside the tests' container, with its network, as the
  user that holds the merge token, in a clean environment; a pack change's proof runs behind the tests' wrapper (as
  the owner's user in practice mode) before the owner is asked.
- `THREAT_MODEL.md`'s server bullet says approval of the team's own command of a server from main, not of every server.
