The test project's way of reading the rules from main (`Project.cfg()`) now puts the plan's id pattern back, like
every entry of the kit that reads them. The walk step in which the plan is checked runs the real command, which sets
the project's ids itself, where it had only passed because an earlier read of the rules had left them set.
