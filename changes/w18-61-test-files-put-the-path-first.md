# Test files put `scripts/` on the path first, and a fast check holds it

After adoption moved into `scripts/adoption/`, the import sorter could put `from adoption import ...` above `import
_paths` in a test file, and the file then failed when imported alone. The sorter now keeps `_paths` in a section of its
own (pyproject.toml), after the standard library and before everything else, so it cannot be reordered below a kit
import; and a fast check reads every test file (no imports) and fails for any that imports from `scripts/` before the
path is set (by `_paths`, by a `sys.path.insert`, or through a test module that does). The check catches a planted
re-ordering of one file, which also fails when imported alone.
