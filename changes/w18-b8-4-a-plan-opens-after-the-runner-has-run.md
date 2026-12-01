After the runner had run once, `factory plan open` refused to open a second plan or a changed requirement, because it
counted the runner's own slot and record folders as changes you had made. Those folders are now ignored like the
runner's other files, so a plan can be opened at any time.
