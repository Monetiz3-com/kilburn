The plan check now holds each task against the code that is really there. On an adopted project (setting `map`: `auto`
by default, `on` or `off` by choice) it asks the code reader for the map of main's head and refuses a task whose path
matches no file, naming the closest folder. It also counts the lines of existing code a task covers and the areas it
touches and prints them ("task A covers 4,290 lines of existing code in 2 areas"). A task may be refused above
`map_task_lines` lines; the default is 0, which refuses nothing until the number is measured on a large project. Both
settings are read from main, never from the change being judged. With the map off, or the reader missing, nothing
changes.
