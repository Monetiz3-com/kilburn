"""hostos.textio: the kit's text files are UTF-8 with `\\n` line ends on every computer: the same bytes on Windows as
anywhere (a record, a digest of it), whatever the computer's code page. `Path.write_text` has no `newline` before Python
3.10 (3.9 is the oldest supported), so a write goes through `open`; a read has universal newlines (CRLF as `\\n`)."""

ENCODING = 'utf-8'


def write_text(path, text, append=False, errors=None):
    """Write `text` as UTF-8 with `\\n` line ends (added to the file with `append`); returns the characters written, as
    `Path.write_text` does."""
    with open(path, 'a' if append else 'w', encoding=ENCODING, errors=errors, newline='\n') as f:
        return f.write(text)
