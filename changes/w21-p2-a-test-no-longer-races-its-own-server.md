A servers test no longer races the server it starts

The test that a server starts from main and not from the change marked the server ready before the start script had
written its line, so under load it read the log too early. The script now writes first and is ready after.
