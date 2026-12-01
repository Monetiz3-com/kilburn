# Settings on main that cannot be read stop `protect` and `doctor`; the local file never stands in

`lander_on_main` fell back to the local setting on any error, so a settings file on main that was cut short let
`factory protect` go on to its dry run on the strength of the local file. It now falls back only when main holds no
settings yet; settings that are there and cannot be read are an error ("the settings on main cannot be read: ..."). `protect`
stops with it, and `doctor` prints it as a problem, skips the protection check and names `settings on main` among
what is wrong. Tests through `factory.main(['protect'])` and `['doctor'])` in `tests/test_w14_protect_cli.py`; putting the
fallback back fails both.
