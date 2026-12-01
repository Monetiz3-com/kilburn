A monitor or classifier command that is one of the project's model tools now starts under the same guard as an agent, so
in real work it is refused outside the sandbox; a plain script is unaffected. The practice line has one name, and the
command guard also refuses `.env.*`, `.env.l*` and brace forms such as `.{e,x}nv`, using the credential-name rule
that already existed instead of a second list.
