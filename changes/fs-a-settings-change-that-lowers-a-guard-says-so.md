A settings change that lowers a guard says so. The list of settings that can turn a guard off or widen what runs now
holds the run mode, the hook mode, the project's checks and required checks, the wave size, the limits, the deploy
answers, the agent deny list, the sign-in folders and the settings that allow or skip something; the owner's page shows
each under "Turns a guard off or widens what runs", and a number that drops or a list that empties is said as
"(lowers)". The list is kept beside the settings table in `projectasks/guardkeys.py`, and a test fails for a setting in
neither it nor the list of settings that cannot lower a guard, so a new setting is decided when it is added.
