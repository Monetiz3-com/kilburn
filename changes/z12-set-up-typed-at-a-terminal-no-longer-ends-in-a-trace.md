`factory setup` typed at a terminal with no answers file ended in a trace after the question about reaching a cloud
account, because the check that an answers file says whether the project is new or existing was made when there was no
file. The check is now made only when a file was given. It was not caught because every test of that check gave a file;
a test now calls set-up the way the command line does, with no file, and a person's replies.
