# A file that starts with a byte-order mark is read

A Python file that started with a UTF-8 byte-order mark was not read by the language's reader (the mark is not Python's
syntax), so it was read by simple rules and its imports were lost silently; the JSON of a notebook with a mark fails to load
the same way. Every reader now decodes with `utf-8-sig`, which drops the mark and nothing else. Held through the real command: the file's names and imports are found, `map reach` lists it as an
importer, and a TypeScript file with a mark keeps its import (`tests/test_w22_map_bom.py`; the Python tests fail without the fix).
