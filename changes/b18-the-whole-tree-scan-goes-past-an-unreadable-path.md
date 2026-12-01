The whole-tree scan no longer stops at one path it cannot read (a link to nowhere, a file it has no permission for).
It goes on, prints what it found, and names the paths it could not read. A scan that guards something going out
still refuses on an unreadable file.

A file or a folder without permission is named too, and a scan that found nothing but could not read everything says
so in its last line ("with hits in what could be read; N paths were not scanned") and ends with code 2, not 0.
