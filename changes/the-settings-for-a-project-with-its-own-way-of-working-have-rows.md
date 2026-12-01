The settings that a project with an old way of working with coding agents needs are now rows of the settings page, with
their defaults and their checks, written once: the paths of the old instruction files (`agent_surfaces`) and the
owner's choice about them (`surface_choice`), the commands the guard refuses an agent (`agent_deny`), how a merge that
goes live by itself is handled (`deploy_handling`), whether the project's tools can reach a cloud (`destructive_reach`),
the sign-in folder of each side (`signin_dirs`), the checks the project's own protection requires
(`project_required_checks`), the stamp of the kit's own settings file (`kit_setup`), the size past which an old way is
not kept in place (`fresh_old_files`, `fresh_old_bytes`), the length of an old instruction file that may stay visible
(`keep_file_lines`) and the most requirements one old document may make (`plan_requirements_max`). A choice that is none
of the allowed words, a count that is not a whole number above zero and a sign-in folder named for a side that does not
exist are each refused in one line by every command that reads the settings. Nothing yet acts on a row: each is read by
the step that names it.
