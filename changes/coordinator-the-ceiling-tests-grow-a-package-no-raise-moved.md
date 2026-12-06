# The release-commit ceiling tests grow a package whose ceiling no raise moved

Two tests of the release commit grew the reporting package and expected the ceiling it states to bind. Once the owner
raised that package's ceiling on main for 0.9.2, the line it is held to moved and the tests stopped holding what they
name. They now grow a package whose ceiling neither the tree nor main has raised, and say so if none is left.
