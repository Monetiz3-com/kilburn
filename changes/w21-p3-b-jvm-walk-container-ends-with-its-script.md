The jvm walk's stand-in `docker` now ends a container when the script that started it ends, as the grade's container
does, and the walk no longer expects a `stop`: a pack's server proof runs in one container, whose end is the server's end.
