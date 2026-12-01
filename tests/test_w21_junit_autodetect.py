"""A change that adds an auto-detected JUnit extension (a file under META-INF/services/ named for a JUnit interface,
with junit-platform.properties turning auto-detection on) can make a wrong build pass. Both profiles that run JUnit,
Maven and Gradle, list those files among the ones a runner loads by itself, so such a change is refused early and
cheaply; an ordinary test file is not. Nothing here runs in a real account."""

import json
import unittest
from pathlib import Path

import _paths  # noqa: F401  (puts scripts/ on the import path)

from sfk import mergejob
from sfk.common import DEFAULTS, merge

PROFILES = Path(__file__).resolve().parent.parent / 'profiles'
NAMES = ('maven', 'gradle')
PLANTS = (
    'src/test/resources/junit-platform.properties',
    'junit-platform.properties',
    'core/src/test/resources/META-INF/services/org.junit.jupiter.api.extension.Extension',
    'src/test/resources/META-INF/services/org.junit.platform.launcher.TestExecutionListener',
    'src/test/resources/META-INF/services/org.testng.ITestNGListener',
)
ORDINARY = (
    'src/test/java/acceptance/T5/GreetTest.java',
    'src/test/resources/application.properties',
    'src/test/resources/META-INF/services/com.acme.Plugin',
    'src/main/resources/messages.properties',
)


def config(name):
    every = {n: json.loads((PROFILES / (n + '.json')).read_text()) for n in NAMES}
    return merge(DEFAULTS, dict(every[name]['settings'], gate_profile=name, _profiles=every))


class AChangeThatTurnsOnJunitAutoDetectionIsFlagged(unittest.TestCase):
    def changed(self, name, path):
        return mergejob.runner_settings_changed(Path('/nonexistent-work-folder'), 'HEAD', path, config(name))

    def test_each_profile_flags_the_properties_file_and_the_services_files_of_junit(self):
        for name in NAMES:
            for path in PLANTS:
                with self.subTest((name, path)):
                    self.assertTrue(self.changed(name, path))

    def test_an_ordinary_test_file_or_resource_or_another_services_file_is_not(self):
        for name in NAMES:
            for path in ORDINARY:
                with self.subTest((name, path)):
                    self.assertFalse(self.changed(name, path))


if __name__ == '__main__':
    unittest.main()
