"""What a file is, from its name: its language, whether it is code, a document or data, and the folders and headers
that mark code nobody wrote by hand. One table; the readers (`pyread`, `rules`) say how far each language is read."""

import os

from sfk.common import LOCK_FILES

# extension -> (language, kind): kind is "code", "doc" or "data"
EXT = {}
for _name, _kind, _exts in (
    ('Python', 'code', 'py pyi pyw'),
    ('JavaScript', 'code', 'js jsx mjs cjs'),
    ('TypeScript', 'code', 'ts tsx mts cts'),
    ('Go', 'code', 'go'),
    ('Java', 'code', 'java'),
    ('Kotlin', 'code', 'kt kts'),
    ('Rust', 'code', 'rs'),
    ('C', 'code', 'c h'),
    ('C++', 'code', 'cc cpp cxx hpp hh hxx'),
    ('C#', 'code', 'cs'),
    ('Ruby', 'code', 'rb rake'),
    ('PHP', 'code', 'php'),
    ('Swift', 'code', 'swift'),
    ('Scala', 'code', 'scala'),
    ('Scala worksheet', 'code', 'sc'),
    ('sbt', 'code', 'sbt'),
    ('Jupyter notebook', 'code', 'ipynb'),
    ('Shell', 'code', 'sh bash zsh'),
    ('SQL', 'code', 'sql'),
    ('HiveQL', 'code', 'hql'),
    ('Lua', 'code', 'lua'),
    ('Dart', 'code', 'dart'),
    ('Elixir', 'code', 'ex exs'),
    ('R', 'code', 'r'),
    ('Perl', 'code', 'pl pm'),
    ('Objective-C', 'code', 'm mm'),
    ('ANTLR', 'code', 'g4'),
    ('Protocol Buffers', 'code', 'proto'),
    ('GraphQL', 'code', 'graphql gql'),
    ('Vue', 'code', 'vue'),
    ('Svelte', 'code', 'svelte'),
    ('HTML', 'doc', 'html htm'),
    ('CSS', 'doc', 'css scss sass less'),
    ('Markdown', 'doc', 'md markdown rst txt adoc'),
    ('JSON', 'data', 'json jsonc'),
    ('YAML', 'data', 'yml yaml'),
    ('TOML', 'data', 'toml'),
    ('XML', 'data', 'xml xsd xsl'),
    ('CSV', 'data', 'csv tsv'),
):
    for _e in _exts.split():
        EXT[_e] = (_name, _kind)
NAMES = {'Dockerfile': ('Dockerfile', 'code'), 'Makefile': ('Makefile', 'code'), 'makefile': ('Makefile', 'code')}
BINARY = set(
    'png jpg jpeg gif ico bmp webp svg pdf zip gz tgz bz2 xz 7z jar war class pyc so dll dylib exe bin woff woff2 ttf '
    'otf eot mp3 mp4 mov avi wav ogg wasm sqlite db parquet pb onnx'.split()
)
MANIFESTS = {
    'pyproject.toml', 'setup.py', 'setup.cfg', 'package.json', 'go.mod', 'Cargo.toml', 'pom.xml', 'build.gradle',
    'build.gradle.kts', 'build.sbt', 'CMakeLists.txt', 'composer.json', 'Gemfile', 'BUILD', 'BUILD.bazel',
}  # fmt: skip
MANIFEST_EXT = ('.csproj', '.fsproj')
WORKSPACE_FILES = {
    'package.json',
    'pnpm-workspace.yaml',
    'Cargo.toml',
    'go.work',
    'pom.xml',
    'settings.gradle',
    'settings.gradle.kts',
    'build.sbt',
}
ALWAYS_SKIPPED = {
    'node_modules',
    'vendor',
    'third_party',
    'bower_components',
    'site-packages',
    '__pycache__',
    '.venv',
    'venv',
}
SKIPPED_UNLESS_MANIFEST = {'dist', 'build'}


def classify(path):
    """(language, kind) of a path; ("", "binary") for what is not text by its name, ("Other", "data") when unknown."""
    base = os.path.basename(path)
    if base in NAMES:
        return NAMES[base]
    if base in LOCK_FILES:  # what a package tool writes: data, never source
        return ('Lock file', 'data')
    ext = base.rpartition('.')[2].lower() if '.' in base else ''
    if ext in EXT:
        return EXT[ext]
    return ('', 'binary') if ext in BINARY else ('Other', 'data')


def is_manifest(path):
    base = os.path.basename(path)
    return base in MANIFESTS or base.endswith(MANIFEST_EXT)


def join(*parts):
    p = os.path.normpath(os.path.join(*parts)).replace(os.sep, '/')
    return '' if p == '.' else p


SRC_ROOTS = {'src', 'lib', 'python', 'source', 'app'}  # folders a Python project's packages sit in
PROJECT_FILES = ('pyproject.toml', 'setup.py', 'setup.cfg')  # a folder with one of these is a Python project's root
JS_EXT = (
    '',
    '.ts',
    '.tsx',
    '.d.ts',
    '.js',
    '.jsx',
    '.mjs',
    '.cjs',
    '.vue',
    '.svelte',
    '.json',
)  # a JS import may omit these
JS_SOURCE = {'.js': ('.ts', '.tsx'), '.jsx': ('.tsx',), '.mjs': ('.mts',), '.cjs': ('.cts',)}  # `./x.js` names x.ts
