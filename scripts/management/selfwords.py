"""The words of the machine's own urgent cards (`sfk/selfreport.py` opens them): for each, the card's title, its body
and what it is done when. The card's key, which makes one card per failure, is the core's. It words what the core
already decided; it opens nothing."""


def main_red(start, sha, why):
    """Main failed its own tests twice: `start` is the first version of the failure, `sha` the one that failed again."""
    return (
        'Main fails its own tests (version %s)' % start[:12],
        'Main fails its own tests, twice in a row, at version %s: %s. Nothing can be trusted to land until it passes.'
        % (sha[:12], why),
        ['main passes its own tests again'],
    )


def staging_failed(start, sha, why):
    """Staging failed twice on a version: `start` is the first of the run that fails."""
    return (
        'Staging fails (version %s)' % start[:12],
        'Staging failed twice in a row at version %s: %s. Nothing else can land until a version passes it.'
        % (sha[:12], why),
        ['the version passes its check in staging'],
    )


def rolled_back(sha, why):
    """A release was rolled back."""
    return (
        'Production was rolled back (version %s)' % sha[:12],
        'Version %s was released and then rolled back: %s. Production runs the earlier version.' % (sha[:12], why),
        ['the version released again passes its check in staging and in production'],
    )
