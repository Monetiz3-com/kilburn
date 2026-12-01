# The map no longer links main code to test code by a guess

- In a build with separate main and test folders, a file of the main folders is never linked to a file of the test
  folders by a guess (a Java `import p.*;`, a Scala wildcard, a class of the same package). An explicit import of a
  named test class is still followed. A test file that imports main code by wildcard still shows as an importer.
- A wildcard link is now marked "may" for `map reach`, like other links the map cannot tell.
- A top-level `private` Scala class is followed within its own package.
