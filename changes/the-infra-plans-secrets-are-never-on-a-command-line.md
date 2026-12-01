The secrets of the infra plan's environment no longer travel on the wrapper's command line, where any user's `ps` and
`docker inspect` showed them. They are written to a file in the work folder, created mode 0600 before the first word is
written, and the command's own shell reads and removes it before the project's plan or cost command starts: that
command, and anything it starts, never finds the file, and no secret is on disk during the run. Only values that are not
secret stay on the command line. A failure is still scrubbed of every secret before it is shown.
