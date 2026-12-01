A plan that renames a document the owner froze is refused like an edit or a delete: the check looks at a change without
rename detection, so the old name shows as deleted, and `plan open` reads a staged rename as both of its names.
