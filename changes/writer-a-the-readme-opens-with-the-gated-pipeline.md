### Changed
- The README opens with what Kilburn is, in the owner's chosen words: a gated delivery pipeline for agent-written
  code. Then come the pipeline's picture, a table of what it does in each situation, the quick start, what enforces
  each stage, existing codebases, status and limits said once, security and where your code goes, the documents, the
  comparison and the roadmap. The challenges and answers stay on the positioning page.
- The new tagline is the header line of every page that carries it, and `docs/POSITIONING.md` holds the new short
  description; `tests/test_doc_positioning.py` pins it, and `tests/test_documents.py` reads the README's one diagram
  from its section "The pipeline".
