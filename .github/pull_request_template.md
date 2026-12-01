## What failed

<The coordination failure this change answers. Link an issue if there is one.>

## Change

- Register row(s): <id>
- Negative control: `test_file.Class.test_method`
- Positive control: `test_file.Class.test_method`

## Checklist

- [ ] One behaviour in this PR
- [ ] `python -m unittest discover -s tests -p 'test_*.py'` passes
- [ ] `ruff format --check scripts tests && ruff check scripts tests` passes
- [ ] `REGISTER.md.sha256` updated if the register changed
- [ ] No personal names, local paths, hostnames, session ids or secrets
