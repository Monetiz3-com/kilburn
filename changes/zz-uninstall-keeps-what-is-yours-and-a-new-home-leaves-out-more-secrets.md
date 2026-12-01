`fresh uninstall` now removes a file only when its bytes are exactly what the kit wrote (the kit's own text now, the
settings' stamp, or the digest the kit recorded when it wrote the file), a folder only when nothing is left in it, and
a work area only when git says nothing in it is unsaved. A kit skill folder goes only when its own file was the only
one in it; a rules file or the note for tomorrow with your lines added, a file git tracks, an owner's file in `.factory`
and a work area with unsaved work or commits not sent are kept and named, each group with a count in the list; the
kit's lines in `.git/info/exclude` come out alone, the rest of the file as it was, and only when the kit recorded
adding them. No item ends in a traceback. A new home's yes now also needs the records place to be a folder inside
`.factory-records` (not that folder itself), with no records of another project in it, and not writable by other
accounts. A new home leaves out more secrets: a secret's name beside a literal value without quotes (`NAME: value`),
after a declaration, in a call, a connection string, a flag, a user and password or a tag, and the names `.jks`,
`.keystore`, `.p8`, `.der` and `.pfx`; the look says how to put a file that is not a secret back.
What the kit wrote is recorded in `.git/kit-made.json` (said in the list set-up prints before it writes).
