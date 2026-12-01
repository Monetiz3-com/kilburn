# A stand-in is one case with a number only at the end; config words are spared; the runner's files go by name

- The secret rule: a stand-in (`changeme`, `your_password_here`, `changeme123`, `xxxxxxxx`) is stand-in words in one case, at most a number at the end, no symbol. `Password1`, `password123!`, `Changeme!`, `changeme-2024`, `secretpassword`, `adminadmin` are left out as real. Base64 of a stand-in and any non-Latin value beside a secret name or in an address count as real, in both forms.
- Beside a secret name, a quoted type or mask word (`"boolean"`, `"required"`, `"REDACTED"`), an identifier (`secretName`, `MY_SECRET_NAME`) and a value that repeats the name are config, not secrets. One lowercase dictionary-like word (`dolphin`) still counts.
- Uninstall: in the runner's folders a file is the runner's by its name pattern (run folder, run id, `<role>.log`, the kit's state files), not by ending alone; an owner's `notes.log` stays.
- New test: the yes of a new home with settings naming no owner, through the real command.
