# Lines in a language the map does not know are said apart from documents and data

The top of `factory map show` counted the lines of a file whose language the map does not know among "documents and
data", so a project written mostly in such a language read as a project of documents. They are now their own number:
"About N lines in languages the map does not know", and the documents and data count leaves them out. A project with
none says nothing of it. `tests/test_w22_map_unknown_language.py` goes through the real command and fails when either
the sentence or the subtraction is taken out.
