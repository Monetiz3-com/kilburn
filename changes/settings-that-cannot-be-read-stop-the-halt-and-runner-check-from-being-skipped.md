# Settings that cannot be read no longer switch the halt and runner checks off

When the settings on main are broken, the factory used to read that as "no page issue is set", so a halt held on GitHub
was dropped on a fresh clone and the one-runner check was skipped. Now only a page issue that is truly not recorded
means "the files alone decide"; unreadable settings start nothing, and the refusal says the settings are not valid.
