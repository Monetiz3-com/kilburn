The threat model now says that in practice mode a script the agent writes can forge an approval record on the owner's
computer (the hook refuses the plain write, not a program's), and that in real mode the approvals folder is not in the
container and the checks machine believes only a signed record. A test shows the hook allows the script write and
refuses the plain one; the threat-model test holds each limit sentence, and deleting any of them fails it.
