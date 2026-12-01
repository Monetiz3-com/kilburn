The signing tests (which use the real openssl, never a stand-in that would prove nothing) are skipped, with the reason said,
where openssl is not installed, and the last line of the fast set then says SIGNING NOT TESTED in capitals. `factory doctor`
says plainly when openssl is missing and a signing key is named: no signed approval can be checked, so none is believed;
a signed record is refused for that reason and not as a signature that does not match.
`factory demo` signs the approvals it walks through with openssl and crashed without it; it now refuses in plain words.
