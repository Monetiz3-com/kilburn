The command guard now spells out each brace group and refuses a dot-file pattern whose fixed start could begin a
credential file name (`.env.p*`, `.env.?roduction`, `{.env,x}`), using the one list of credential dot-files that the
file-name rule is built from. A monitor or classifier command that runs a model tool through `sh -c` or `env` is now
treated as that model tool.
