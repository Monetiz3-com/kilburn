### Fixed
- The first-day walks answer `docker compose` with a stand-in, as they do `gh` and the model tools: a project's
  compose file made set-up start real servers, which pulled an image on Linux and failed where there is no Docker
  (GitHub's macOS runner), so the walk's result followed the machine.
