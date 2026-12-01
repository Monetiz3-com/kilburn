### Changed
- The scan for what can put a project live fetches the origin only in set-up, in doctor and when the owner's "no" is
  recorded. Every other command reads the last fetch and says "not read: the origin was last fetched on <date>" when it
  is more than a day old, which counts as a sign. The scan's reader is back in the package that holds its lists.
- The refusal to start the plan check, when two families are required and the chat's tool is not stated, says what to
  run (`factory precheck --tool claude` or `codex`) and what it records; doctor can ask for the same sentence.
- The refusal to run on a shared build server reads `SYSTEM_TEAMFOUNDATIONCOLLECTIONURI` as well.
