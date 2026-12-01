The layout of the reviewer's evidence moved beside the other prompt text

`evidence.render`, which lays the gathered evidence out as the text a reviewer is given, is now
`scripts/prompting/layout.py`; the reading of the evidence (`gather`), the failures outside the factory's own checks
and the retry items stay in the core. The text is the same byte for byte: a test holds a full and a bare set of
evidence against the text they always produced. The core is 32 lines shorter.
