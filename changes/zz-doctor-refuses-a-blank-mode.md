`doctor` now refuses a settings file whose `mode` is blank (or neither `practice` nor `real`), with one problem line that
says to run set-up again and answer `practice` or `real`, and a blank mode no longer relaxes the rule that bars the
owner's own login from landing work: only `practice` does. Set-up always writes the mode, so only a hand-edited
settings file was affected.
