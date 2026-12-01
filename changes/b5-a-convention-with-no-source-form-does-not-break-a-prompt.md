# A convention whose source has no form does not stop a prompt

A convention on main whose `from:` is not `<file>::<name>` (landed before its owner's check was registered, or edited by
hand) is still given, and is not marked; it no longer raises while a prompt is built for the paths it names. A test holds
this.
