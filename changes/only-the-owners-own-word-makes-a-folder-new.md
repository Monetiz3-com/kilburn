### Fixed
- The owner's word that a folder is new reaches the deploy scan as its own flag (the answers file's `project`, or
  set-up's own answer), never from the default or the settings file: an origin that holds a deploying workflow but shows
  no branch is no longer read as a new project because `project` defaults to new.
- A folder is new only when it holds no file at all besides git's own folder (ignored or not, in any folder, a tool
  folder or the kit's settings file included) and no commit; otherwise the scan names the first few files that made it
  not-new.
- Beside an old name, or one within two edits of it, the refusal says an older version of the kit wrote it and suggests
  no current setting. The dated copy of the old settings file is the old file byte for byte, a byte-order mark included.
  A settings name that is long and random (hex, a UUID, base64, digits through letters), or has a cloud key's shape
  joined to other words by separators, is not said. The first-day guide says when the chat writes `project: new`.
