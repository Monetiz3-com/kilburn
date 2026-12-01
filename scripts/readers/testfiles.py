"""What one test file says about itself, from its name and its imports and nothing else: whether its name is a test's
(`XTest.java`, `TestX.cs`, `x_spec.rb`) and whether it imports a test framework. A reader's fact about one file; which
tests cover which files is the map's (`codemap.testmap`)."""

import os
import re

NAMED = re.compile(
    r'(?:Tests?|Spec)\.(?:java|kt|cs|swift|scala)$|^Test[A-Z]\w*\.(?:java|kt|cs)$|_spec\.rb$'
    r'|(?:Specs?|Suite|Tests?|IT)\.scala$'
)
SCALA_TESTS = re.compile(r'(?:^|/)src/(?:test|it)/scala/.+\.scala$')  # sbt's own places for tests
FRAMEWORKS = {  # what a test imports: the first part of the name
    'pytest', 'unittest', 'nose', 'nose2', 'jest', '@jest', 'vitest', 'mocha', 'chai', 'jasmine', 'ava', 'tap',
    '@playwright', 'cypress', 'supertest', '@testing-library', 'junit', 'org.junit', 'xunit', 'nunit', 'minitest',
    'rspec', 'phpunit', 'testing', 'XCTest', 'org.scalatest', 'org.scalatestplus', 'org.specs2', 'org.scalacheck',
    'munit', 'utest', 'scalatest', 'specs2', 'scalacheck',
}  # fmt: skip


def named(path):
    """A test name `evidence.test_kind` lacks that other languages use: `XTest.java`, `TestX.cs`, `x_spec.rb`."""
    return bool(NAMED.search(os.path.basename(path)))


TEST_FOLDER = re.compile(
    r'(?:^|/)src/(?:test|it|integrationTest|testFixtures)/'
)  # the test folders of sbt, Maven, Gradle


def in_test_folder(path):
    """Is a file in a build's own test folder (`src/test/...`)? The place says it, whatever the file imports."""
    return bool(TEST_FOLDER.search(path))


def by_place(path):
    """A Scala file in sbt's test places, `src/test/scala` or `src/it/scala`."""
    return bool(SCALA_TESTS.search(path))


def uses_framework(raw):
    """Does a file import a test framework (`raw` is its list of raw imports)? A Scala import names it by a package
    (`org.scalatest.funsuite.AnyFunSuite`), so any leading part of the name counts."""
    for r in raw:
        mod = r['mod']
        parts = mod.split('.')
        if (
            mod.split('/')[0] in FRAMEWORKS
            or mod in FRAMEWORKS
            or any('.'.join(parts[:k]) in FRAMEWORKS for k in range(1, len(parts) + 1))
        ):
            return True
    return False
