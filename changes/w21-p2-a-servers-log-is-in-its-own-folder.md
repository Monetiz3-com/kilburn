A server's log in a container is in a folder of its own

The start script of an agent's container wrote each server's output to a fixed name in `/tmp`, shared by every run on
one computer and open to be planted by another user. It now makes a folder for itself (`mktemp -d`, under `TMPDIR`) and
removes it when a server does not start.
