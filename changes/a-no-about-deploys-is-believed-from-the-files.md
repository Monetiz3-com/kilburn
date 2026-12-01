### Changed
- The answer "nothing goes live when something is merged" is no longer believed from the settings file. The line that said
  who gave it (`deploy_goes_live_by`) is kept as said and read by nothing. A bare `no` is a problem where the check, run
  again on the project's own files, finds a workflow, a script or a named deploy file that can put it live, unless the
  owner's typed answer is on record under their mark for those files as they are now; a changed workflow or script
  voids the record. With no such files `no` stands as before.
- The look for those files (`freshstart/deploysigns.py`, first version) lists the workflows, build files, scripts and
  named deploy files that hold a sign.
