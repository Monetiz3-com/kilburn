# The modules a build declares are never gates of their own, whichever tool the root is

Set-up left a child folder out of the gates only when its tool was the same as an ancestor gate's. A root that holds both an
sbt build and a Maven parent pom was classed sbt, so every module the parent pom lists became a Maven gate of its own (53 gates
on one real project). A folder that a build above declares as a module (Maven's `<module>` lines, Gradle's `include`, sbt's
sub-projects, read from every build tool's files in the folder) is now part of that build, whatever its own files show; a build
in a folder no build above declares is still its own gate. A root of two tools is one gate, and the sentence that says the
files show two tools now says which tool's command it runs (sbt, then Maven, then Gradle) and how to choose the other.
