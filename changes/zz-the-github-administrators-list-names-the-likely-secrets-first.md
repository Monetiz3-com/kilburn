The item that tells whoever administers GitHub which tracked files look like secrets is now said by strength: files that
hold a key or token of a known shape first (rotate these first), then files with a secret written beside its name,
then credential files known only by their name (`.env`, key files), which were not opened and may hold nothing to
rotate. A folder that holds many of them is named once with its count, and five names are said at most for each kind.
