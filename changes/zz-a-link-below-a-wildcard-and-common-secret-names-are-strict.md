In set-up's question about a project's own tool settings, a read rule with a wildcard (`Read(docs/**)`) is now strict
when a tracked link under its fixed front leads out of the project, and a rule that names, or could name through a
wildcard, a file that commonly holds a secret (`.npmrc`, `*.env`, `prod.env`, `*.tfvars`, `secrets.yml`, `secrets*`,
`database.yml`, `wp-config.php`) or sits in a folder named `secrets`, `keys`, `certs`, `.secrets`, `private`,
`credentials`, `vault`, `ssl` or `tls` is strict. The names are the guard's own list, with a short addition in
`freshstart/ownsettings.py` for the ones it does not hold.
