Set-up ran the project's formatter from the folder of each file it wrote, so a formatter given by a path inside the
repository (for example a script under tools) was not found, and every file was left unformatted with a line saying the
formatter did not handle it. Set-up now runs it from the project's root, as every other part of the kit does (plan,
lessons, install, adopt).
