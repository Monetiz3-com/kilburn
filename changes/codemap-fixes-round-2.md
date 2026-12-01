### Changed
- The code reader's fixes after its second review: an area is named by a safe token whatever its folder is called (a folder with a
  space, a tab or a new line was a silent wrong answer or a crash), and nothing the map writes for a person holds a raw control
  character; `src/**` no longer matches a file called `src`; the plan check's questions to the map are read from one copy of its
  index while it is unchanged; and `matching` says how many of the lines are code. A shared table of task-path cases is held by the
  reader's test (and the core's matcher can be held to the same table).
