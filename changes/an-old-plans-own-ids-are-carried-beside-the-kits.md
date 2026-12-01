# An old plan's own ids are carried beside the kit's

An old plan whose own id pattern matches the kit's ids (`R-3` would mean two things) is now refused with one sentence before any
id is made. An old id written as a link, `[PAY-2](address)`, is read as the id like one after a checkbox, and the link is not
left behind in the requirement's text. The old id stays beside the new one as `(was PAY-2)`, a mark of its own.

The owner's id pattern is run in a child process with a five-second limit and a length limit; a pattern that is too slow, starts with a flag or is not a pattern stops the conversion with a sentence and nothing is stored. The collision with the kit's ids is found after case folding and width folding. An id inside a link's address, an image and a reference link are left as they were.
