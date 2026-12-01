If you edited the settings file by hand and left it unreadable, `factory doctor` said only that it was not valid JSON,
and set-up refused too, so there was no way forward. Now the message tells you to run `factory setup`, and set-up puts
the unreadable settings aside (they stay in the project's `.factory` folder, named `config.json.broken`) and asks its
questions again.
