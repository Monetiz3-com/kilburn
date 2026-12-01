# Audit fixes: page file from a machine pass, no local "last sent" mark, template refuses other ways in

- The machine pass writes the page's own files (`index.html`, `page.json`) into `page_dir` when it is set; a test reads
  the file a pass wrote and finds nothing fetched from the network.
- The summary sender keeps its "last sent" mark on the page issue only. With no page issue it sends nothing and says so
  once; no local file decides anything.
- The template check refuses an open gateway, a function anyone may call, and a public address, each proved with a
  deliberately wrong template.
- One test states the whole first-items order through machine passes.
