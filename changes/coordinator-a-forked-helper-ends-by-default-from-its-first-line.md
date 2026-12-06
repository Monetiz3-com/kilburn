# A helper the kit forks ends by default from its first line

A helper process that the kit forks (the code map's readers, the look's readers) used to hold the kit's stop handler
until its pool's first step reset it. That handler runs only between lines of Python, so a helper still blocked inside
the language's own code when its pool ended was not ended by the terminate signal, and the pool waited on it for ever.
Under heavy load this hung about 3 runs in 2,000 of a test that starts five pools. Each forked child now takes the
default ending at once, before anything of its own runs; the kit itself keeps its handler.

A stop sent to a new helper in the instant before it drops the kit's handler is no longer lost either: the fork holds
the stop signals back until the child has the default ending, and then lets them through, so a helper told to end
ends. Under heavy load, 640 runs of five pools each ended every time.
