The guard now refuses a shell pattern or brace list that could match the name of a credential, for the newer names (keys
and certificates, a service account's file, the sign-in folders of cloud, cluster, package and container tools) as for
the older: `cat [k].pem`, `cat k.p{e,x}m`, `cat s*.key` and `cat ke*` no longer pass, while a lone `*`, `src/*` and
`*.py` do. A pattern with a literal start and a free end, such as `ls build*`, is refused as well: name the file. The
page about the guard says that all of the temp folders are readable and that a listing after `cd /` with no argument is
not judged against the new folder.
