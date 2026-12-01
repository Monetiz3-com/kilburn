# `fresh uninstall` keeps an owner's file among the sign-in copies, and never offers a `.factory/` it cannot remove

- In `.factory/signin/` (and a run's own `.factory/signin/`) only the files the kit writes (each tool's sign-in file and its stand-in state files, in `signin/NAME/`) are the runner's; any other file there is the owner's, stays, and is named.
- `.factory/` is listed as removable only when nothing of the owner's (or that the kit never removes: records, tracked files, a work area with unsaved work) is left in it; otherwise a "kept: .factory/ holds N files ... (names)" line says what stays, instead of an undo that ends in "Directory not empty".
- A long removal says `Still removing: N of M files of: ...` every few seconds.
