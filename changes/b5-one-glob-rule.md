The command guard's pattern rule is now one rule with no list of names: an argument with a pattern character is refused
when a part of its path starts with a dot, when it names another user's home, or when it could name a folder agents may
not read, and the refusal says to name the file. This replaces the per-name pattern cases and the list of sign-in
files, and it is shorter. Plain names are judged by the one credential rule as before.
