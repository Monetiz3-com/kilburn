# The team's own skills and conventions reach the prompt of the roles and paths they name

A pack on main (`.factory/packs/<pack>/skills/*.md` and `conventions/*.md`) is read through the pack reader and given to
a prompt under its own heading, "The project's own rules, approved by its owner", after the kit's skills, with one line
saying they add to what the kit asks and lift nothing. A skill's front matter names its roles and paths; one that names
no role is for the roles that write a spec or code. A convention names its paths and the code it was taken from
(`from: <file>::<name>`), and is marked "its example is gone" when that file or name is no longer on main. Each skill is
cut at 4,000 characters and the block at 12,000, and what was not read is said. A skill with a secret is left out by the
reader and named. A task's pull request still cannot touch `.factory/**`: tests prove it for the merge job.
