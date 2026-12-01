# An import through a tsconfig `baseUrl` is a file of the project

A bare import such as `components/btn` in a project whose tsconfig sets `baseUrl` to `src` names the file
`src/components/btn.ts`, but the map filed it as a library, so `reach` missed the importer. After the `paths` aliases, the
nearest config's `baseUrl` is tried, as the compiler does; a name that is no file there (`react`) stays a library, and
without a `baseUrl` nothing changes. `tests/test_w22_map_baseurl.py` holds the three cases (the base path, the nearest
config, no base path) and each rule was shown failing when taken out.
