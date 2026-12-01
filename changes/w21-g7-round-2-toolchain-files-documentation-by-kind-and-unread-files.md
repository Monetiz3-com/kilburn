The scoped acceptance run also runs everything for the build files of other ecosystems (sbt, gradle wrappers and
properties, version catalogs, maven settings, the bundler and linter configs), exempts documentation by kind (Markdown,
text, images, licences) and no longer by folder (docs/openapi.yaml and docs/conf.py run everything), and runs everything
for a data, template or unread-language file inside a task's paths: only code the reader follows imports of is
reached through those imports.
