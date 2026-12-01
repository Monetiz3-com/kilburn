The look below a folder for repositories now answers "not looked through" when it reaches its bound (5,000 folders or
two seconds) or cannot read a folder, and set-up and install refuse such a folder in words ("this folder holds more
than I look through: run set-up inside the project's own folder") instead of telling the owner to run `git init`
there. Only folders are counted, not files, and folders are read in one order, so the answer does not depend on how
the computer lists them. The page for the first hour says the warning is asked once for a project and kept in its
settings, and the settings page says a settings file copied from another project skips the question.
