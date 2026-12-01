Set-up now asks, in plain words, which names must never appear in anything posted (a person, a company, a client, a
project, a computer), assumes none, and keeps the answer in the list the project does not track and the privacy scan
already reads (`factory precheck --private-names NAMES`; a name is never kept twice). Before the plan is opened for
posting, `factory precheck --repeated FILE` shows the owner the capitalised names the file repeats three times or
more and its links to an old tracker or repository, and says that nothing is posted until the owner says yes; a name
already on the owner's list is refused outright, with an empty list the repeated names are still shown. The set-up and
plan-intake skills say when to ask and when to show. The refusal that stops a post which was not confirmed is a
check in the core that is still to come, and the call from set-up that asks the question for the owner is a hook in
the package that owns set-up.
