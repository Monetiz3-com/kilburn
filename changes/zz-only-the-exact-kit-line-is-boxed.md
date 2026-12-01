The page boxes a command only when it is exactly the line the kit builds for the owner to type (`python3 $KIT/scripts/
factory.py approve-local --item … --version … --value …`); a line that only looks like it (another path, a command
substitution, text after the value) stays inline and plain.
