"""A Jupyter notebook (`.ipynb`) read by its cells: the code cells are code in the notebook's kernel language, the other
cells (markdown, raw) are documents, and the kernel's reader (Python, Scala) reads the code cells joined. Lines of a
name or an import are counted in that joined code, not in the file. Nothing in the notebook is run and its saved
outputs (often large pictures) are never looked at."""

import json

from . import scala  # noqa: F401  (registers the Scala reader)
from .analyse import READERS

MAX_CELLS = 5000
KERNELS = {'python': 'Python', 'python3': 'Python', 'scala': 'Scala', 'r': 'R', 'julia': 'Julia', 'sql': 'SQL'}


def source(cell):
    src = cell.get('source') if isinstance(cell, dict) else None
    if isinstance(src, list):
        src = ''.join(x for x in src if isinstance(x, str))
    return src if isinstance(src, str) else ''


def cells_of(nb):
    cells = nb.get('cells')
    if cells is None and isinstance(nb.get('worksheets'), list) and nb['worksheets']:  # the old format
        cells = nb['worksheets'][0].get('cells') if isinstance(nb['worksheets'][0], dict) else None
    return [c for c in cells if isinstance(c, dict)][:MAX_CELLS] if isinstance(cells, list) else []


def kernel_of(nb):
    meta = nb.get('metadata') if isinstance(nb.get('metadata'), dict) else {}
    for key in ('kernelspec', 'language_info'):
        part = meta.get(key) if isinstance(meta.get(key), dict) else {}
        for field in ('language', 'name'):
            name = part.get(field)
            if isinstance(name, str) and name.lower() in KERNELS:
                return KERNELS[name.lower()]
    return ''


def count(text):
    return len(text.splitlines())


def read(data):
    try:
        nb = json.loads(data.decode('utf-8-sig', 'replace'))
    except (ValueError, RecursionError):
        return {'error': 'not a notebook'}
    if not isinstance(nb, dict):
        return {'error': 'not a notebook'}
    code, doc, joined = 0, 0, []
    for cell in cells_of(nb):
        text = source(cell)
        if cell.get('cell_type') == 'code':
            code += count(text)
            joined.append('\n'.join(x for x in text.split('\n') if not x.lstrip().startswith(('%', '!'))))  # magics
        else:
            doc += count(text)
    kernel = kernel_of(nb)
    rec = {'lines': code + doc, 'code_lines': code, 'doc_lines': doc, 'kernel': kernel}
    reader = READERS.get(kernel) if kernel else None
    if reader and joined:
        rec.update({k: v for k, v in reader('\n\n'.join(joined).encode()).items() if k != 'lines'})
    return rec


READERS['Jupyter notebook'] = read
_ = scala  # the Scala reader is registered when this module is imported
