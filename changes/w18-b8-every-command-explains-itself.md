`factory.py --help` and each command's `--help` now say in one plain sentence what the command, each option and each
argument is for; before, about twenty had nothing, including set-up, doctor, run, status and protect, and `protect
--apply` said nothing at all. The top line no longer says the runner stops at a person's merge: it moves cards to the
owner's approval and the checks machine lands them. A test walks the parser the command line uses and fails on any
command, option or argument without a sentence.
