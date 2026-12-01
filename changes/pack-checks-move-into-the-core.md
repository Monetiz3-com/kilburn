### Changed
- The checks and proofs of a team's pack move into the core (`scripts/sfk/pack.py`): what is wrong with a pack's files
  (`problems`), the profile checks and the canary reading, and the checks of servers, skills, conventions and closed
  paths, with the proofs of profiles and servers. `scripts/teampack/` keeps the reading of the files, their limits and
  the commands a part lists.
- Renamed with the move: the profiles part's `pack_check` and `pack_prove` are `profiles_check` and `profiles_prove`,
  the servers part's are `servers_check` and `servers_prove`, and the closed paths' `pack_check` is `closed_check`;
  `teampack.reader.OWNERS` names the core for these five parts.
- A pure move: no check, proof or sentence changes. The core goes from 21,278 lines to 21,589 and the pack package
  from 999 to 684; the lines beside the core that return a verdict, a refusal or a proof fall from 419 to 176.
