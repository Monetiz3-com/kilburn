# A plan or lessons pull request opened with a lost reply is kept, not opened twice

When opening a plan, lessons, notes or pack change, the pull request can be made and its reply lost. The open used to close
the card and tell the owner to run it again, which opened a second card and a second pull request while the first stayed
open. It now looks for an open pull request on the change's branch before giving up, and carries on with it (the card is
not closed, and says which pull request it is for). A change that was not opened is still closed with its files left as
they were. Tests hold both.
