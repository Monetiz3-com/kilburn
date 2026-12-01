`factory hand-over` writes its two files, and the status page's files (`page_dir` and `--out`), through the same safe write
as every other file the kit puts into the project: a `docs/conversations` folder or a page file that is a link out of the
project, or a file with a second name, is refused with a sentence and nothing is written outside. The settings file that
turns into a link while set-up runs is refused too.
