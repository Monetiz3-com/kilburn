The list of files whose change runs every gate was gone through as a class: every file a JVM, Node or Python tool
reads to decide how it builds or tests. It now also holds the tool-version files (`.tool-versions`, `.nvmrc`,
`.node-version`, `.python-version`, `.java-version`, `.sdkmanrc`), the npm and yarn settings (`.npmrc`, `.yarnrc`,
`.yarnrc.yml`, the `.yarn/` folder, `lerna.json`, `nx.json`, `turbo.json`), the other build and test configurations
(`vite`, `webpack`, `rollup` and `babel` configs, `.babelrc`, `.mocharc*`) and Python's `noxfile.py`, `.coveragerc`,
`constraints*.txt` and `environment.yml`. The page's main-protection roadblock now reads the merge status of only the
newest twenty open pull requests, and says when the list was cut.
