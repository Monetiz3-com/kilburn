A change handed to the old queue is said once: the machine no longer rewrites two alternating statuses on every
pass, so `machine --loop` can go idle. And a change the owner approved but whose own observation says it would have
failed is no longer handed to the old queue again (the label was put back after the old queue took it off).
