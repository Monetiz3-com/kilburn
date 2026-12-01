The new glob matcher read a ** inside a name (**.sql, src**, **auth**) as staying inside one name, where the regular
expression it replaced let it cross folders: an owner's risk path written that way would have gone unmatched. It now has
the old meaning exactly (a test compares it with the old expression over every glob and path of a generated set), and the
code reader's matcher walks the same way, with the four cases in the shared table.
