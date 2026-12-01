"""How `factory publish-check` reads a tracked file: a text file it cannot read as plain UTF-8 is a finding, never a
skip (what cannot be read cannot be called clean), and the placeholder for the public address is the text to find."""

PLACEHOLDER = '<PUBLIC-' + 'REPOSITORY-ADDRESS>'  # in two parts: this file is published too
TEXT_NAMES = tuple('.md .txt .json .jsonl .py .toml .yml .yaml .sh .html .ts .js .cfg'.split()) + ('',)


def read_text(path):
    """The text of the Path `path`, to be searched whatever its name. A file off the list with NUL bytes (UTF-16 or
    UTF-32 with or without a byte-order mark, or one stray NUL) is searched with them taken out: the placeholder is
    ASCII, and no encoding of it hides it. None for a file that is text by its name (or has none) and holds a NUL byte
    or bytes that are not UTF-8: text in another encoding, which is refused."""
    data, named = path.read_bytes(), path.suffix.lower() in TEXT_NAMES
    try:
        return (
            data.decode('utf-8')
            if b'\0' not in data
            else None
            if named
            else data.replace(b'\0', b'').decode('utf-8', 'replace')
        )
    except UnicodeDecodeError:
        return None if named else data.decode('utf-8', 'replace')
