# The cloud template check also refuses quick-create APIs, public launch templates and sourceless function permissions

The check refused an open rule on the machine but returned no problem for an API made by quick-create (it brings an
open default route and stage), a launch template that gives a public address or a key pair, or a function permission
that names no source. Each is now refused, with a deliberately wrong template for each. Removing any one of the three
rules fails the test of every other way in; the shipped template is still accepted. Test only.
