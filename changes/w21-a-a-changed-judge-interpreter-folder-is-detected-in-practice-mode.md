# A changed judge interpreter folder is detected wherever no wrapper stands round the grade

Where no container wrapper is set (practice mode, and real mode with the checks on this computer), the account that runs the checks can write the site-packages of the interpreter the
judge uses, so a command of the change can leave a `.pth` file there that the judge still reads. The grade now lists
that folder (each entry's name and size, a `.pth` file's text) after the set-up and again before the judge, refuses a
build whose listing changed, and refuses a later grade that starts from a listing an earlier one found changed (a retry
would otherwise take the changed folder as its start). This is a detection, not a boundary, and `THREAT_MODEL.md` says
what it does not see.

The retry matters: a failed grade is run again, and without the memory the second grade took the folder with the
`.pth` file already in it as its start and landed the build (shown by the test before the fix).
