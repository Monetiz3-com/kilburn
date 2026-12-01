# The owner's approval records that cannot be copied in are said on the page

The owner's press reaches the machine by the `approval_sync` command. When it failed, the machine pass failed closed (the
approval did not count, which is right) but only said so in its own output: the page showed "Roadblocks: none" while the
owner's approval sat unread. The page now says "The owner's approval records could not be read", what it means (an approval
already given does not count until they can be read) and what to do. Tests drive the machine pass with a copy command that
fails, one that brings a record cut short, and one that succeeds and brings nothing yet: each lands nothing, and the pass
after the command works lands the change once and the page note is gone.
