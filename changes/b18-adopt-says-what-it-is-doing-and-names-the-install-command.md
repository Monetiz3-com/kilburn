Adoption says what it is doing before its two long steps (reading main's history and documents, then running the
project's tests twice) instead of printing everything at the end. When the tests fail on a fresh copy of main
because a program is not installed, it says to name the install command (`grade_setup_cmd`, for example `npm ci`):
set-up proves the tests with installed packages linked in, a fresh copy has none.
