# A failed read of the open pull requests is "cannot tell", not an error

Comparing a card with the pull requests people have open is a note and never a hold. A read of the open pull requests, or
of what one of them changes, that fails after its retries (a server error, a rate limit) now gives no note, instead of
failing the card's launch or the page. A test with a raising stand-in holds this.
