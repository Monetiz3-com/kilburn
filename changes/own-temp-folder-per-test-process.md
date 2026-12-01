### Fixed
- Every process of the fast set now has a temporary folder of its own under the shared scratch folder, so a test that counts the files in its temporary folder no longer sees another process's live files (the old `test_adapters` flake). What a process leaves behind is still reported, with its folder's name.
