# One detection of generated and copied files, in the common code

The scan and the adoption record decide what is generated or copied in one place: `common.generated_or_copied(files)`
takes {path: identity} (a git blob id, or the digest `common.identities` gives files on disk) and says 'generated' for a
path under a folder such as node_modules, dist, build, generated, snapshots, vendor, target, coverage or .next (or ending
.snap, .min.js, .map) and 'copy' for a path whose identity an earlier path already has. The scan judges each path by its
place inside the scanned folder, so a project that lives under a folder called build is still read.
