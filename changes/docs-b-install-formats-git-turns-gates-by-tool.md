### Changed
- `docs/COMMANDS.md`: `install` puts every file it writes through the project's formatter (`format_cmd`), a skill formatted
  first and stamped after.
- `docs/ARCHITECTURE.md`: the kit's git commands take turns in a project's one copy, by a thread lock and, across the
  runner, the checks machine and a person's command, by a lock file in the project's git folder.
- `docs/SETTINGS.md`: the `gates` row says each gate's own acceptance tests are judged by its own test tool and a spec across
  gates of different tools is refused ("cut the task by gate").
- Each is held by a test that reads the code it describes.
