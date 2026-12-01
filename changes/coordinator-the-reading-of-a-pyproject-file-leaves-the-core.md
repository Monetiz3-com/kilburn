# The reading of a pyproject file leaves the core

The reader of a `pyproject.toml`'s dependency specs (no TOML library, refusing a form it does not fully understand) moves
from `scripts/sfk/limits.py` into `scripts/depspecs/pyproject.py`, unchanged. The wave limit, and what it does with a
file that cannot be read, stay in the core.
