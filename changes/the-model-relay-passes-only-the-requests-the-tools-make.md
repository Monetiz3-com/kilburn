The model relay no longer forwards any request with the held key. Each provider has a list of the method and path pairs
the model tools make (create a message, count tokens, the model list; for the other tool the responses call, the chat
call and the model list); anything else, such as a delete or a path to files or to an organisation's keys, is answered
403 and never sent on, and a provider the settings add with no list passes nothing. The query string is kept. A refused
request is noted in the relay's call log by method and path, never the body or the key. The list was derived from
reading, so the real-run page asks for it to be confirmed against a recorded run of each tool.
The relay forwards only a list of request headers beside the path list (content type, accept, the tool's own client and
version headers) and drops every other, so no override, forwarding or account header reaches the provider; the name
of a dropped header is noted once in the call log, never its value. A model by id takes exactly one more path part. A list of paths does not limit what the body of an allowed call names,
and the threat model says so.
