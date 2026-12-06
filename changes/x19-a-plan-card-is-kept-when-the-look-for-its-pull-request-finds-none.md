### Fixed
- When `factory plan open` could not confirm that its pull request was made (the call failed), and the look for the pull
  request found none, it closed the card. A list of pull requests can be behind the one just made, so "none" is not "not
  made": the card is now kept in that case too, your files are put back as you left them, and the next run takes the pull
  request on, or makes it for the same card. The message gives the cause.
