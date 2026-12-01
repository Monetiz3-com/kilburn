A secret in a pull request's title became the subject of the squash commit on main while the scan, which reads only added
lines, said clean. The merge job now scans the title with the same rules and refuses the pull request before it is
graded. The rest of the squash message is the job's own fixed text, and the branch's own commit messages are not kept.
